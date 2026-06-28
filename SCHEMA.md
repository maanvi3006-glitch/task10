# PlaceMux Database Schema

**File:** `placemux.db` (SQLite 3)  
**Encoding:** WAL journal mode, foreign keys enforced

---

## Entity-Relationship Overview

```
students ──────────────────────────────────────────────────────┐
  │  1:N applications ──> jobs ──> companies                   │
  │  1:N payments                                              │
  │  1:N subscriptions                                         │
  │  1:N revenue_events                                        │
  └─────────────────────────────────────────────────────────── ┘

companies ──> jobs ──> applications
companies ──> payments
payments  ──> refunds
payments  ──> revenue_events
```

---

## Tables

### `students`

Registered users of the PlaceMux platform.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `student_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `full_name` | TEXT | NOT NULL | Student's display name |
| `email` | TEXT | NOT NULL, UNIQUE | Login identifier |
| `phone` | TEXT | | Mobile number (≤15 chars) |
| `city` | TEXT | | Current city |
| `state` | TEXT | | Current state |
| `degree` | TEXT | | Highest degree (B.Tech, MCA …) |
| `branch` | TEXT | | Academic specialisation |
| `graduation_year` | INTEGER | | Expected / actual grad year |
| `cgpa` | REAL | CHECK 0–10 | Academic score |
| `skills` | TEXT | | JSON array of skill strings |
| `subscription_plan` | TEXT | NOT NULL, CHECK enum | Free / Basic / Premium / Enterprise |
| `created_at` | TEXT | NOT NULL, DEFAULT now | ISO datetime |
| `updated_at` | TEXT | NOT NULL, DEFAULT now | ISO datetime |

**Indexes:** `idx_students_email`, `idx_students_plan`

---

### `companies`

Employer accounts that post jobs and pay placement fees.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `company_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `company_name` | TEXT | NOT NULL | Registered company name |
| `industry` | TEXT | | Sector (Software, Fintech …) |
| `city` | TEXT | | HQ city |
| `state` | TEXT | | HQ state |
| `website` | TEXT | | Company URL |
| `employee_count` | INTEGER | | Headcount band |
| `subscription_plan` | TEXT | NOT NULL, CHECK enum | Platform subscription tier |
| `created_at` | TEXT | NOT NULL, DEFAULT now | ISO datetime |

**Indexes:** `idx_companies_name`, `idx_companies_plan`

---

### `subscription_plans`

Master table for plan definitions (seeded on schema creation).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `plan_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `plan_name` | TEXT | NOT NULL, UNIQUE, CHECK enum | Free / Basic / Premium / Enterprise |
| `monthly_price` | REAL | NOT NULL, ≥ 0 | Monthly price in INR |
| `annual_price` | REAL | NOT NULL, ≥ 0 | Annual price in INR |
| `features` | TEXT | | JSON array of feature strings |
| `max_applications` | INTEGER | | Monthly application cap (−1 = unlimited) |
| `created_at` | TEXT | NOT NULL, DEFAULT now | ISO datetime |

**Seed data:**

| Plan | Monthly (₹) | Annual (₹) | Max Applications |
|---|---|---|---|
| Free | 0 | 0 | 5 |
| Basic | 499 | 4,990 | 50 |
| Premium | 1,499 | 14,990 | Unlimited |
| Enterprise | 4,999 | 49,990 | Unlimited |

---

### `jobs`

Job postings created by companies.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `job_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `company_id` | INTEGER | NOT NULL, FK → companies | Owning company |
| `title` | TEXT | NOT NULL | Job title |
| `location` | TEXT | | Work city |
| `job_type` | TEXT | CHECK enum | Full-time / Part-time / Internship / Contract |
| `salary_min` | REAL | | Minimum CTC (₹/year) |
| `salary_max` | REAL | | Maximum CTC (₹/year) |
| `required_skills` | TEXT | | JSON array |
| `posted_at` | TEXT | NOT NULL, DEFAULT now | Posting datetime |
| `closes_at` | TEXT | | Application deadline |
| `is_active` | INTEGER | NOT NULL, DEFAULT 1, CHECK 0/1 | Boolean active flag |

**Indexes:** `idx_jobs_company`, `idx_jobs_posted_at`

---

### `applications`

Student applications to jobs. Each (student, job) pair is unique.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `application_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `student_id` | INTEGER | NOT NULL, FK → students | Applicant |
| `job_id` | INTEGER | NOT NULL, FK → jobs | Target job |
| `status` | TEXT | NOT NULL, CHECK enum | applied / shortlisted / interviewed / offered / rejected / withdrawn |
| `applied_at` | TEXT | NOT NULL, DEFAULT now | Submission datetime |
| `updated_at` | TEXT | NOT NULL, DEFAULT now | Last status change |
| `cover_letter` | TEXT | | Free-text cover letter |

**Unique constraint:** `(student_id, job_id)` — one application per student per job.

**Indexes:** `idx_apps_student`, `idx_apps_job`, `idx_apps_status`, `idx_apps_applied`

---

### `payments`

All payment attempts (successful, failed, pending, refunded).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `payment_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `student_id` | INTEGER | FK → students, nullable | Paying student (null for company payments) |
| `company_id` | INTEGER | FK → companies, nullable | Paying company (null for student payments) |
| `amount` | REAL | NOT NULL, ≥ 0 | Charged amount in INR |
| `currency` | TEXT | NOT NULL, DEFAULT 'INR' | ISO currency code |
| `payment_method` | TEXT | NOT NULL, CHECK enum | UPI / Credit Card / Debit Card / Net Banking / Wallet |
| `payment_status` | TEXT | NOT NULL, CHECK enum | success / failed / pending / refunded |
| `gateway_txn_id` | TEXT | UNIQUE | External gateway transaction ID |
| `subscription_plan` | TEXT | CHECK enum, nullable | Plan associated with this payment |
| `description` | TEXT | | Human-readable memo |
| `paid_at` | TEXT | NOT NULL, DEFAULT now | Payment datetime |
| `created_at` | TEXT | NOT NULL, DEFAULT now | Record creation datetime |

**Indexes:** `idx_payments_student`, `idx_payments_company`, `idx_payments_status`, `idx_payments_method`, `idx_payments_paid_at`, `idx_payments_plan`

---

### `revenue_events`

Granular event log; one row per monetisation event (subscription renewal, fee, boost, etc.).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `payment_id` | INTEGER | FK → payments, nullable | Source payment (if applicable) |
| `student_id` | INTEGER | FK → students, nullable | Linked student |
| `company_id` | INTEGER | FK → companies, nullable | Linked company |
| `event_type` | TEXT | NOT NULL | subscription_payment / job_application_fee / resume_boost / premium_visibility / placement_fee |
| `amount` | REAL | NOT NULL, ≥ 0 | Event value in INR |
| `currency` | TEXT | NOT NULL, DEFAULT 'INR' | ISO currency code |
| `event_date` | TEXT | NOT NULL, DEFAULT now | Event datetime |
| `metadata` | TEXT | | JSON blob (plan name, source, etc.) |

**Indexes:** `idx_revevents_payment`, `idx_revevents_date`, `idx_revevents_type`

---

### `refunds`

Refund records linked to original payments.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `refund_id` | INTEGER | PK, AUTOINCREMENT | Surrogate key |
| `payment_id` | INTEGER | NOT NULL, FK → payments | Source payment being refunded |
| `student_id` | INTEGER | FK → students, nullable | Refund beneficiary |
| `refund_amount` | REAL | NOT NULL, > 0 | Amount returned in INR |
| `reason` | TEXT | | Reason for refund |
| `refund_status` | TEXT | NOT NULL, DEFAULT 'processed', CHECK enum | processed / pending / rejected |
| `refunded_at` | TEXT | NOT NULL, DEFAULT now | Refund completion datetime |
| `created_at` | TEXT | NOT NULL, DEFAULT now | Record creation datetime |

**Business rule:** `refund_amount` must not exceed the linked `payments.amount` (enforced in `validation.py`).

**Indexes:** `idx_refunds_payment`, `idx_refunds_student`, `idx_refunds_date`

---

### `subscriptions`

Derived table of active/cancelled subscription records (populated from successful payments).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `subscription_id` | INTEGER | PK | Surrogate key |
| `student_id` | INTEGER | FK → students, nullable | Subscriber |
| `subscription_plan` | TEXT | NOT NULL, CHECK enum | Plan name |
| `amount_paid` | REAL | NOT NULL, DEFAULT 0 | Amount collected |
| `subscribed_at` | TEXT | NOT NULL, DEFAULT now | Subscription start datetime |
| `status` | TEXT | NOT NULL, DEFAULT 'active', CHECK enum | active / cancelled / expired |

**Indexes:** `idx_subs_student`, `idx_subs_plan`

---

## Constraints Summary

| Type | Count | Description |
|---|---|---|
| Primary Keys | 8 | One per table, all AUTOINCREMENT |
| Foreign Keys | 10 | Enforced via `PRAGMA foreign_keys = ON` |
| UNIQUE | 3 | `students.email`, `payments.gateway_txn_id`, `subscription_plans.plan_name` |
| CHECK | 14 | Enums and numeric bounds |
| NOT NULL | 30+ | All business-critical columns |
| Indexes | 18 | Covering all FK columns and high-cardinality filter columns |

---

## PRAGMA Settings

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;    -- applied at creation time
```

---

*PlaceMux · Altrodav Technologies Pvt. Ltd. · Phase 2 Task 10*
