"""
metrics_engine.py — Compute every KPI by executing SQL against SQLite.

No values are hardcoded. Every function queries the database dynamically.
"""

from typing import Optional

import pandas as pd

from queries import (
    q_total_revenue, q_gross_revenue, q_net_revenue, q_refund_amount,
    q_payment_counts, q_success_rate, q_avg_transaction_value,
    q_active_paying_users, q_mrr, q_revenue_growth, q_clv,
    q_daily_revenue, q_monthly_revenue,
    q_revenue_by_method, q_revenue_by_plan, q_revenue_by_company,
    q_revenue_by_event_type, q_top_customers, q_top_revenue_days,
    q_refund_trend, q_payment_status_distribution,
    q_conversion_rate, q_revenue_heatmap, q_revenue_funnel,
    q_all_companies,
)
from utils import run_query, run_scalar, logger


# ─── Scalar KPIs ──────────────────────────────────────────────────────────────

def get_total_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> float:
    """Total revenue from successful payments."""
    sql, params = q_total_revenue(start_date, end_date, payment_method, plan)
    return float(run_scalar(sql, params) or 0.0)


def get_gross_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Gross revenue across all payment statuses."""
    sql, params = q_gross_revenue(start_date, end_date)
    return float(run_scalar(sql, params) or 0.0)


def get_refund_amount(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Total processed refund amount."""
    sql, params = q_refund_amount(start_date, end_date)
    return float(run_scalar(sql, params) or 0.0)


def get_net_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Net revenue after deducting refunds."""
    sql, params = q_net_revenue(start_date, end_date)
    return float(run_scalar(sql, params) or 0.0)


def get_success_rate(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Payment success rate (%)."""
    sql, params = q_success_rate(start_date, end_date)
    return float(run_scalar(sql, params) or 0.0)


def get_failure_rate(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Payment failure rate (%) = 100 - success_rate."""
    return round(100.0 - get_success_rate(start_date, end_date), 2)


def get_avg_transaction_value(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Average successful payment amount."""
    sql, params = q_avg_transaction_value(start_date, end_date)
    return float(run_scalar(sql, params) or 0.0)


def get_active_paying_users(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    """Count of distinct paying students."""
    sql, params = q_active_paying_users(start_date, end_date)
    return int(run_scalar(sql, params) or 0)


def get_mrr(reference_month: Optional[str] = None) -> float:
    """Monthly Recurring Revenue."""
    sql, params = q_mrr(reference_month)
    return float(run_scalar(sql, params) or 0.0)


def get_revenue_growth(current_month: Optional[str] = None) -> float:
    """Month-over-month revenue growth %."""
    sql, params = q_revenue_growth(current_month)
    val = run_scalar(sql, params)
    return float(val) if val is not None else 0.0


def get_clv() -> float:
    """Customer Lifetime Value."""
    sql, params = q_clv()
    return float(run_scalar(sql, params) or 0.0)


# ─── Count KPIs ───────────────────────────────────────────────────────────────

def get_payment_counts(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> dict[str, int]:
    """Return dict of {status: count} for all payment statuses."""
    sql, params = q_payment_counts(start_date, end_date)
    df = run_query(sql, params)
    result = {
        "success": 0,
        "failed":  0,
        "pending": 0,
        "refunded": 0,
    }
    if not df.empty:
        for _, row in df.iterrows():
            result[row["payment_status"]] = int(row["count"])
    return result


def get_conversion_rate(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> dict:
    """Application-to-paid conversion rate."""
    sql, params = q_conversion_rate(start_date, end_date)
    df = run_query(sql, params)
    if df.empty:
        return {"total_applicants": 0, "paying_students": 0, "conversion_rate_pct": 0.0}
    row = df.iloc[0]
    return {
        "total_applicants":    int(row.get("total_applicants", 0) or 0),
        "paying_students":     int(row.get("paying_students", 0) or 0),
        "conversion_rate_pct": float(row.get("conversion_rate_pct", 0) or 0),
    }


# ─── Trend DataFrames ─────────────────────────────────────────────────────────

def get_daily_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
    company_id: Optional[int] = None,
) -> pd.DataFrame:
    """Daily revenue trend as a DataFrame."""
    sql, params = q_daily_revenue(start_date, end_date, payment_method, plan, company_id)
    return run_query(sql, params)


def get_monthly_revenue(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> pd.DataFrame:
    """Monthly revenue trend as a DataFrame."""
    sql, params = q_monthly_revenue(start_date, end_date, payment_method, plan)
    return run_query(sql, params)


# ─── Breakdown DataFrames ─────────────────────────────────────────────────────

def get_revenue_by_method(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_revenue_by_method(start_date, end_date)
    return run_query(sql, params)


def get_revenue_by_plan(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_revenue_by_plan(start_date, end_date)
    return run_query(sql, params)


def get_revenue_by_company(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> pd.DataFrame:
    sql, params = q_revenue_by_company(start_date, end_date, limit)
    return run_query(sql, params)


def get_revenue_by_event_type(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_revenue_by_event_type(start_date, end_date)
    return run_query(sql, params)


def get_top_customers(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> pd.DataFrame:
    sql, params = q_top_customers(start_date, end_date, limit)
    return run_query(sql, params)


def get_top_revenue_days(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 10,
) -> pd.DataFrame:
    sql, params = q_top_revenue_days(start_date, end_date, limit)
    return run_query(sql, params)


def get_refund_trend(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_refund_trend(start_date, end_date)
    return run_query(sql, params)


def get_payment_status_distribution(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    payment_method: Optional[str] = None,
    plan: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_payment_status_distribution(
        start_date, end_date, payment_method, plan
    )
    return run_query(sql, params)


def get_revenue_heatmap(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_revenue_heatmap(start_date, end_date)
    return run_query(sql, params)


def get_revenue_funnel(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    sql, params = q_revenue_funnel(start_date, end_date)
    return run_query(sql, params)


def get_all_companies() -> pd.DataFrame:
    sql, params = q_all_companies()
    return run_query(sql, params)


# ─── Consolidated snapshot (used by validation) ───────────────────────────────

def get_kpi_snapshot(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> dict:
    """Return all scalar KPIs in one dict for quick checks."""
    counts = get_payment_counts(start_date, end_date)
    conv   = get_conversion_rate(start_date, end_date)
    return {
        "total_revenue":        get_total_revenue(start_date, end_date),
        "gross_revenue":        get_gross_revenue(start_date, end_date),
        "net_revenue":          get_net_revenue(start_date, end_date),
        "refund_amount":        get_refund_amount(start_date, end_date),
        "success_rate":         get_success_rate(start_date, end_date),
        "failure_rate":         get_failure_rate(start_date, end_date),
        "avg_transaction_value": get_avg_transaction_value(start_date, end_date),
        "active_paying_users":  get_active_paying_users(start_date, end_date),
        "mrr":                  get_mrr(),
        "revenue_growth_pct":   get_revenue_growth(),
        "clv":                  get_clv(),
        "successful_payments":  counts["success"],
        "failed_payments":      counts["failed"],
        "pending_payments":     counts["pending"],
        "refunded_payments":    counts["refunded"],
        "conversion_rate_pct":  conv["conversion_rate_pct"],
    }
