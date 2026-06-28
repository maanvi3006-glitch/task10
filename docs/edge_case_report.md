# Edge-Case & Dependency Handling — PlaceMux Revenue Dashboard

**Task 10 · Phase 2 · Data Analyst**

---

## 1. Payment Failure Handling

### What happens when a payment fails?

Every payment attempt is recorded regardless of outcome. The `payment_status` column stores one of four states:

| Status | Meaning | Count in DB | Amount at Risk |
|---|---|---|---|
| `success` | Gateway confirmed capture | 2,794 | ₹28,29,103 |
| `failed` | Gateway declined / error | 589 | ₹5,89,xxx (not captured) |
| `pending` | Awaiting gateway callback | 415 | ₹4,66,958 at risk |
| `refunded` | Success later reversed | 210 | ₹2,10,xxx reversed |

### Key design decisions

**Failed payments are never deleted.** They stay in the `payments` table with `payment_status = 'failed'` so:
- The failure rate KPI (`payment_failure_rate`) is always accurate
- Retry attempts can be correlated by `student_id` + `subscription_plan`
- Fraud patterns (repeated failures on same amount) are detectable

**Pending payments are tracked separately.** ₹4,66,957.59 currently sits in `pending` state — the dashboard surfaces this as "at-risk revenue" so a founder can chase the gateway.

**SQL evidence (failed payments sample):**

```sql
SELECT payment_id, student_id, amount, payment_method,
       payment_status, gateway_txn_id, paid_at
FROM   payments
WHERE  payment_status = 'failed'
LIMIT  5;
```

```
payment_id | student_id | amount | payment_method | payment_status | paid_at
-----------+------------+--------+----------------+----------------+--------------------
15         | 757        | 200.64 | UPI            | failed         | 2024-10-23 01:20:00
17         | 2654       | 482.02 | UPI            | failed         | 2024-07-13 19:19:00
31         | 2353       | 190.49 | Debit Card     | failed         | 2024-08-25 15:29:00
40         | 570        | 491.87 | UPI            | failed         | 2024-11-10 15:26:00
68         | 2766       | 457.15 | Credit Card    | failed         | 2024-06-19 15:58:00
```

---

## 2. Refund Handling & Consistency

### Business rule: Refund ≤ original payment

`validation.py` check `check_refund_consistency()` verifies this SQL returns 0:

```sql
SELECT COUNT(*) AS violations
FROM   refunds r
JOIN   payments p ON p.payment_id = r.payment_id
WHERE  r.refund_amount > p.amount;
-- Result: 0  ✅
```

### Partial refunds are supported

Refunds are not forced to equal 100% of the original. Example data:

```
refund_id | original_amt | refund_amount | refund_pct | reason
----------+--------------+---------------+------------+------------------------
1         | ₹1,549.33   | ₹1,291.94    | 83.4%      | Accidental charge
3         | ₹1,471.61   | ₹778.66      | 52.9%      | Service not rendered
5         | ₹4,686.24   | ₹3,122.78    | 66.6%      | Accidental charge
```

### Refund status lifecycle

Refunds have their own status (`processed` / `pending` / `rejected`). Only `processed` refunds are deducted from Net Revenue. This means:
- A `pending` refund request does not prematurely reduce reported revenue
- A `rejected` refund is flagged but revenue is unchanged

---

## 3. Null & Missing Data Handling

### Nullable foreign keys (by design)

`payments.student_id` and `payments.company_id` are both nullable because a payment can come from either entity type. The schema enforces this with:

```sql
student_id INTEGER REFERENCES students(student_id) ON DELETE SET NULL,
company_id INTEGER REFERENCES companies(company_id) ON DELETE SET NULL,
```

**Evidence — company-only payments (no student):**

```sql
SELECT COUNT(*) AS cnt, ROUND(SUM(amount), 2) AS total
FROM   payments
WHERE  student_id IS NULL AND payment_status = 'success';
-- Result: 868 payments, ₹8,33,208.28
```

These are correctly included in Total Revenue and excluded from Active Paying Users (which counts students).

### NULL guards in SQL

Every aggregate uses `COALESCE` or `NULLIF` to prevent NULL propagation:

```sql
-- Total revenue never returns NULL
SELECT COALESCE(SUM(amount), 0) AS total_revenue FROM payments ...

-- Success rate uses NULLIF on denominator
ROUND(100.0 * success_count / NULLIF(total_count, 0), 2) AS success_rate
```

### Validation check for critical NULLs

`check_null_values()` in `validation.py` asserts zero NULLs in 11 critical columns:

```
payments.payment_id     ✅ 0 NULLs
payments.amount         ✅ 0 NULLs
payments.payment_status ✅ 0 NULLs
payments.payment_method ✅ 0 NULLs
students.email          ✅ 0 NULLs
students.student_id     ✅ 0 NULLs
refunds.refund_amount   ✅ 0 NULLs
refunds.payment_id      ✅ 0 NULLs
```

---

## 4. Duplicate Payment Detection

Every payment has a unique `gateway_txn_id` (UUID v4 from the payment gateway).

**Schema constraint:**
```sql
gateway_txn_id TEXT UNIQUE
```

**Validation check result:**
```sql
SELECT COUNT(*) FROM (
    SELECT gateway_txn_id FROM payments
    WHERE  gateway_txn_id IS NOT NULL
    GROUP  BY gateway_txn_id
    HAVING COUNT(*) > 1
);
-- Result: 0  ✅  Zero duplicates
```

If the same `gateway_txn_id` arrives twice (e.g. a webhook replay), the `UNIQUE` constraint raises a SQLite `IntegrityError` — the second insert is rejected, not silently accepted.

---

## 5. Revenue Reconciliation

**Formula verified by `validation.py`:**

```
Net Revenue = Total Successful Payments − Processed Refunds
```

```
Total Revenue (success):  ₹28,29,103.45
Processed Refunds:        ₹ 1,98,558.25
─────────────────────────────────────────
Net Revenue:              ₹26,30,545.20
```

`check_revenue_reconciliation()` computes both values independently and asserts the difference is ≤ ₹1.00 (floating-point tolerance). Result: **✅ PASS**

---

## 6. Foreign Key Integrity

All 4 FK relationships verified clean:

| Relationship | Orphaned rows |
|---|---|
| `applications → students` | 0 |
| `applications → jobs` | 0 |
| `jobs → companies` | 0 |
| `refunds → payments` | 0 |

SQLite FK enforcement is enabled at the connection level in `utils.py`:
```python
conn.execute("PRAGMA foreign_keys = ON;")
```

---

## 7. Empty-State & Filter Edge Cases

### Empty date range

If filters produce no matching rows, every metric function returns a safe default:
- Scalar KPIs return `0.0` or `0` via `COALESCE(..., 0)` in SQL + Python `or 0.0` fallback
- DataFrame queries return an empty DataFrame (never `None`)
- Dashboard charts render an `st.info("No data for the selected period.")` message instead of crashing

### Cascading deletes

If a company is deleted:
- Its jobs cascade-delete (`ON DELETE CASCADE`)
- Its applications cascade-delete (via jobs)
- Its payments become `company_id = NULL` (`ON DELETE SET NULL`) — revenue history preserved
- Its revenue events become `company_id = NULL` — event history preserved

---

## 8. Upstream Dependency — Payment Events

Per the task brief: *"Waiting on: All payment events. If it's late, your task slips."*

### How this is handled

1. **Freshness check** — `check_event_freshness()` in `validation.py` alerts when the most recent `revenue_events.event_date` is older than `FRESHNESS_HOURS` (configurable in `config.py`, default 48h). This catches a broken pipeline before the founder sees stale numbers.

2. **Schema-first approach** — Tables exist and constraints are enforced before any events arrive. A partial payment batch loads cleanly; metrics reflect whatever is present.

3. **Pending payment surfacing** — ₹4,66,957.59 in `pending` payments is visible on the dashboard. If the gateway callback never fires, the founder sees the at-risk amount and can manually resolve.

---

## 9. Data Scale (Verified Row Counts)

```
students        3,000   ✅ (min 2,500)
companies         300   ✅ (min 250)
jobs            1,000   ✅ (min 800)
applications    8,000   ✅ (min 6,000)
payments        4,008   ✅ (min 3,000)
revenue_events  6,000   ✅ (min 4,000)
refunds           300   ✅ (min 200)
subscriptions   2,794
```

---

## 10. Validation Summary

```
════════════════════════════════════════════════
  PlaceMux Validation Report
════════════════════════════════════════════════
  ✅  No duplicate payments (gateway_txn_id)
  ✅  No negative revenue amounts
  ✅  Foreign key integrity
  ✅  No NULLs in critical columns
  ✅  Revenue reconciliation
  ✅  Refund amounts ≤ original payment
  ✅  Payment status values are valid
  ✅  Subscription plan values are valid
  ⚠️   Revenue event freshness          ← WARNING only (synthetic data ends Dec 2024)
  ✅  Minimum row counts
  ✅  Unique student emails
────────────────────────────────────────────────
  10/11 checks passed | 0 errors | 1 warning
════════════════════════════════════════════════
```

The single warning is expected: synthetic data ends 2024-12-31 but today is 2026. In a live deployment, events would be fresh and this check would pass automatically.

---

*PlaceMux · Altrodav Technologies Pvt. Ltd. · Phase 2 Task 10*
