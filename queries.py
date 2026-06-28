"""
queries.py — Central library of all SQL queries for PlaceMux Revenue Dashboard.

Every query is a function that accepts optional filter parameters and
returns a string (SQL) plus a params tuple.

No values are hardcoded; all filters are applied via bind parameters.
"""

from typing import Optional


# ─── Helper ───────────────────────────────────────────────────────────────────

def _date_filter(
    alias: str = "p",
    date_col: str = "paid_at",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, list]:
    """Return a WHERE clause fragment and matching params for a date range."""
    clauses, params = [], []
    if start_date:
        clauses.append(f"{alias}.{date_col} >= ?")
        params.append(start_date)
    if end_date:
        clauses.append(f"{alias}.{date_col} <= ?")
        params.append(end_date + " 23:59:59")
    return (" AND ".join(clauses), params)


def _build_where(conditions: list[str]) -> str:
    """Build a WHERE clause from a list of non-empty condition strings."""
    valid = [c for c in conditions if c]
    return ("WHERE " + " AND ".join(valid)) if valid else ""


# ═══════════════════════════════════════════════════════════════════════════════
#  KPI QUERIES
# ═══════════════════════════════════════════════════════════════════════════════

def q_total_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> tuple[str, tuple]:
    """Sum of all successful payment amounts."""
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    if payment_method: conds.append("p.payment_method = ?"); params.append(payment_method)
    if plan:           conds.append("p.subscription_plan = ?"); params.append(plan)
    sql = f"""
        SELECT COALESCE(SUM(p.amount), 0) AS total_revenue
        FROM   payments p
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_gross_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Sum of ALL payment amounts regardless of status."""
    conds, params = [], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT COALESCE(SUM(p.amount), 0) AS gross_revenue
        FROM   payments p
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_refund_amount(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Total amount refunded (processed refunds only)."""
    conds, params = ["r.refund_status = 'processed'"], []
    dc, dp = _date_filter("r", "refunded_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT COALESCE(SUM(r.refund_amount), 0) AS refund_amount
        FROM   refunds r
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_net_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Net revenue = total_revenue − refund_amount."""
    sql = """
        SELECT
            COALESCE(
                (SELECT SUM(amount)        FROM payments WHERE payment_status = 'success'
                    AND (? IS NULL OR paid_at >= ?) AND (? IS NULL OR paid_at <= ?))
              - (SELECT SUM(refund_amount) FROM refunds  WHERE refund_status  = 'processed'
                    AND (? IS NULL OR refunded_at >= ?) AND (? IS NULL OR refunded_at <= ?)),
            0
            ) AS net_revenue;
    """
    sd = start_date or None
    ed = (end_date + " 23:59:59") if end_date else None
    return sql, (sd, sd, ed, ed, sd, sd, ed, ed)


def q_payment_counts(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Count of payments grouped by status."""
    conds, params = [], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            p.payment_status,
            COUNT(*)        AS count,
            SUM(p.amount)   AS total_amount
        FROM payments p
        {_build_where(conds)}
        GROUP BY p.payment_status
        ORDER BY count DESC;
    """
    return sql, tuple(params)


def q_success_rate(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Payment success rate as a percentage."""
    conds, params = [], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            ROUND(
                100.0 * SUM(CASE WHEN p.payment_status = 'success' THEN 1 ELSE 0 END)
                / NULLIF(COUNT(*), 0),
            2) AS success_rate
        FROM payments p
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_avg_transaction_value(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Average amount per successful payment."""
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT ROUND(AVG(p.amount), 2) AS avg_transaction_value
        FROM   payments p
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_active_paying_users(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Distinct students with at least one successful payment."""
    conds, params = ["p.payment_status = 'success'", "p.student_id IS NOT NULL"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT COUNT(DISTINCT p.student_id) AS active_paying_users
        FROM   payments p
        {_build_where(conds)};
    """
    return sql, tuple(params)


def q_mrr(reference_month: Optional[str] = None) -> tuple[str, tuple]:
    """
    Monthly Recurring Revenue for a given month (YYYY-MM).
    Defaults to the most recent month in the data.
    """
    if reference_month:
        sql = """
            SELECT ROUND(SUM(amount), 2) AS mrr
            FROM   payments
            WHERE  payment_status = 'success'
              AND  strftime('%Y-%m', paid_at) = ?;
        """
        return sql, (reference_month,)
    sql = """
        SELECT ROUND(SUM(amount), 2) AS mrr
        FROM   payments
        WHERE  payment_status = 'success'
          AND  strftime('%Y-%m', paid_at) = (
               SELECT strftime('%Y-%m', MAX(paid_at)) FROM payments
               WHERE  payment_status = 'success');
    """
    return sql, ()


def q_revenue_growth(current_month: Optional[str] = None) -> tuple[str, tuple]:
    """Month-over-month revenue growth %."""
    if current_month:
        sql = """
            WITH monthly AS (
                SELECT strftime('%Y-%m', paid_at) AS month,
                       SUM(amount) AS rev
                FROM   payments
                WHERE  payment_status = 'success'
                GROUP  BY 1
            ),
            ordered AS (
                SELECT month, rev,
                       LAG(rev) OVER (ORDER BY month) AS prev_rev
                FROM   monthly
            )
            SELECT ROUND(100.0 * (rev - prev_rev) / NULLIF(prev_rev, 0), 2) AS growth_pct
            FROM   ordered
            WHERE  month = ?;
        """
        return sql, (current_month,)

    sql = """
        WITH monthly AS (
            SELECT strftime('%Y-%m', paid_at) AS month,
                   SUM(amount) AS rev
            FROM   payments
            WHERE  payment_status = 'success'
            GROUP  BY 1
        ),
        ordered AS (
            SELECT month, rev,
                   LAG(rev) OVER (ORDER BY month) AS prev_rev
            FROM   monthly
        )
        SELECT ROUND(100.0 * (rev - prev_rev) / NULLIF(prev_rev, 0), 2) AS growth_pct
        FROM   ordered
        ORDER  BY month DESC
        LIMIT  1;
    """
    return sql, ()


def q_clv() -> tuple[str, tuple]:
    """Customer Lifetime Value = avg total spend per student."""
    sql = """
        SELECT ROUND(AVG(student_total), 2) AS clv
        FROM (
            SELECT student_id, SUM(amount) AS student_total
            FROM   payments
            WHERE  payment_status = 'success'
              AND  student_id IS NOT NULL
            GROUP  BY student_id
        );
    """
    return sql, ()


# ═══════════════════════════════════════════════════════════════════════════════
#  TREND QUERIES
# ═══════════════════════════════════════════════════════════════════════════════

def q_daily_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
    company_id: Optional[int] = None,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    if payment_method: conds.append("p.payment_method = ?"); params.append(payment_method)
    if plan:           conds.append("p.subscription_plan = ?"); params.append(plan)
    if company_id:     conds.append("p.company_id = ?"); params.append(company_id)
    sql = f"""
        SELECT
            DATE(p.paid_at)  AS day,
            ROUND(SUM(p.amount), 2) AS revenue,
            COUNT(*)         AS transactions
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY 1;
    """
    return sql, tuple(params)


def q_monthly_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    if payment_method: conds.append("p.payment_method = ?"); params.append(payment_method)
    if plan:           conds.append("p.subscription_plan = ?"); params.append(plan)
    sql = f"""
        SELECT
            strftime('%Y-%m', p.paid_at) AS month,
            ROUND(SUM(p.amount), 2)      AS revenue,
            COUNT(*)                     AS transactions,
            COUNT(DISTINCT p.student_id) AS unique_payers
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY 1;
    """
    return sql, tuple(params)


# ═══════════════════════════════════════════════════════════════════════════════
#  BREAKDOWN QUERIES
# ═══════════════════════════════════════════════════════════════════════════════

def q_revenue_by_method(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            p.payment_method,
            ROUND(SUM(p.amount), 2) AS revenue,
            COUNT(*)                AS transactions,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_total
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY revenue DESC;
    """
    return sql, tuple(params)


def q_revenue_by_plan(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            p.subscription_plan,
            ROUND(SUM(p.amount), 2) AS revenue,
            COUNT(*)                AS transactions,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_total
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY revenue DESC;
    """
    return sql, tuple(params)


def q_revenue_by_company(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'", "p.company_id IS NOT NULL"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    params.append(limit)
    sql = f"""
        SELECT
            c.company_name,
            ROUND(SUM(p.amount), 2) AS revenue,
            COUNT(*)                AS transactions
        FROM payments p
        JOIN companies c ON c.company_id = p.company_id
        {_build_where(conds)}
        GROUP BY c.company_id
        ORDER BY revenue DESC
        LIMIT ?;
    """
    return sql, tuple(params)


def q_revenue_by_event_type(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = [], []
    dc, dp = _date_filter("re", "event_date", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            re.event_type,
            ROUND(SUM(re.amount), 2) AS revenue,
            COUNT(*)                 AS events
        FROM revenue_events re
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY revenue DESC;
    """
    return sql, tuple(params)


def q_top_customers(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'", "p.student_id IS NOT NULL"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    params.append(limit)
    sql = f"""
        SELECT
            s.full_name,
            s.email,
            s.subscription_plan,
            ROUND(SUM(p.amount), 2)  AS total_spent,
            COUNT(p.payment_id)      AS num_payments
        FROM payments p
        JOIN students s ON s.student_id = p.student_id
        {_build_where(conds)}
        GROUP BY p.student_id
        ORDER BY total_spent DESC
        LIMIT ?;
    """
    return sql, tuple(params)


def q_top_revenue_days(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> tuple[str, tuple]:
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    params.append(limit)
    sql = f"""
        SELECT
            DATE(p.paid_at)         AS day,
            ROUND(SUM(p.amount), 2) AS revenue,
            COUNT(*)                AS transactions
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY revenue DESC
        LIMIT ?;
    """
    return sql, tuple(params)


def q_refund_trend(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = ["r.refund_status = 'processed'"], []
    dc, dp = _date_filter("r", "refunded_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            strftime('%Y-%m', r.refunded_at)  AS month,
            ROUND(SUM(r.refund_amount), 2)    AS refund_amount,
            COUNT(*)                          AS refund_count
        FROM refunds r
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY 1;
    """
    return sql, tuple(params)


def q_payment_status_distribution(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> tuple[str, tuple]:
    conds, params = [], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    if payment_method: conds.append("p.payment_method = ?"); params.append(payment_method)
    if plan:           conds.append("p.subscription_plan = ?"); params.append(plan)
    sql = f"""
        SELECT
            p.payment_status,
            COUNT(*)                AS count,
            ROUND(SUM(p.amount), 2) AS total_amount
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1
        ORDER BY count DESC;
    """
    return sql, tuple(params)


def q_conversion_rate(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Applications that converted to a paid payment (by student).

    Uses bare column names inside subqueries to avoid alias scoping issues
    that cause 'no such column: p.payment_status' in SQLite.
    """
    conds_a, params_a = [], []
    conds_p, params_p = ["payment_status = 'success'"], []

    # Date filter for applications
    if start_date:
        conds_a.append("applied_at >= ?"); params_a.append(start_date)
    if end_date:
        conds_a.append("applied_at <= ?"); params_a.append(end_date + " 23:59:59")

    # Date filter for payments
    if start_date:
        conds_p.append("paid_at >= ?"); params_p.append(start_date)
    if end_date:
        conds_p.append("paid_at <= ?"); params_p.append(end_date + " 23:59:59")

    where_a = _build_where(conds_a)
    where_p = _build_where(conds_p)

    sql = f"""
        SELECT
            (SELECT COUNT(DISTINCT student_id) FROM applications {where_a}) AS total_applicants,
            (SELECT COUNT(DISTINCT student_id) FROM payments     {where_p}) AS paying_students,
            ROUND(
                100.0
                * (SELECT COUNT(DISTINCT student_id) FROM payments {where_p})
                / NULLIF((SELECT COUNT(DISTINCT student_id) FROM applications {where_a}), 0),
            2) AS conversion_rate_pct;
    """
    # params order: where_a x1, where_p x2, where_a x1
    return sql, tuple(params_a + params_p + params_p + params_a)


def q_revenue_heatmap(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Revenue aggregated by day-of-week and hour-of-day."""
    conds, params = ["p.payment_status = 'success'"], []
    dc, dp = _date_filter("p", "paid_at", start_date, end_date)
    if dc: conds.append(dc); params += dp
    sql = f"""
        SELECT
            CAST(strftime('%w', p.paid_at) AS INTEGER) AS day_of_week,
            CAST(strftime('%H', p.paid_at) AS INTEGER) AS hour_of_day,
            ROUND(SUM(p.amount), 2)                    AS revenue
        FROM payments p
        {_build_where(conds)}
        GROUP BY 1, 2
        ORDER BY 1, 2;
    """
    return sql, tuple(params)


def q_revenue_funnel(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, tuple]:
    """Funnel from registered → applied → paid. Uses bare column names (no alias) for UNION subqueries."""
    conds_a, params_a = [], []
    conds_p, params_p = ["payment_status = 'success'"], []
    if start_date:
        conds_a.append("applied_at >= ?"); params_a.append(start_date)
        conds_p.append("paid_at >= ?");    params_p.append(start_date)
    if end_date:
        conds_a.append("applied_at <= ?"); params_a.append(end_date + " 23:59:59")
        conds_p.append("paid_at <= ?");    params_p.append(end_date + " 23:59:59")

    where_a = _build_where(conds_a)
    where_p = _build_where(conds_p)

    sql = f"""
        SELECT 'Registered' AS stage, COUNT(*) AS count FROM students
        UNION ALL
        SELECT 'Applied'    AS stage, COUNT(DISTINCT student_id) FROM applications {where_a}
        UNION ALL
        SELECT 'Paid'       AS stage, COUNT(DISTINCT student_id) FROM payments {where_p};
    """
    return sql, tuple(params_a + params_p)


def q_all_companies() -> tuple[str, tuple]:
    """List all companies for filter dropdown."""
    sql = "SELECT company_id, company_name FROM companies ORDER BY company_name;"
    return sql, ()
