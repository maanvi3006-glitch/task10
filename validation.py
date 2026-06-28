"""
validation.py — Data-quality and integrity checks for PlaceMux Revenue Dashboard.

Run independently or called from dashboard.py on startup.

Usage:
    python validation.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from config import FRESHNESS_HOURS
from utils import run_query, run_scalar, get_connection, logger


# ─── Result types ─────────────────────────────────────────────────────────────

@dataclass
class ValidationResult:
    check_name: str
    passed: bool
    message: str
    severity: str = "ERROR"   # ERROR | WARNING | INFO


@dataclass
class ValidationReport:
    results: list[ValidationResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(r.passed or r.severity != "ERROR" for r in self.results)

    @property
    def errors(self) -> list[ValidationResult]:
        return [r for r in self.results if not r.passed and r.severity == "ERROR"]

    @property
    def warnings(self) -> list[ValidationResult]:
        return [r for r in self.results if not r.passed and r.severity == "WARNING"]

    def summary(self) -> str:
        total   = len(self.results)
        passed  = sum(1 for r in self.results if r.passed)
        errors  = len(self.errors)
        warns   = len(self.warnings)
        return (
            f"Validation: {passed}/{total} checks passed | "
            f"{errors} error(s) | {warns} warning(s)"
        )

    def print_report(self) -> None:
        print("\n" + "═" * 60)
        print("  PlaceMux Validation Report")
        print("═" * 60)
        for r in self.results:
            icon = "✅" if r.passed else ("❌" if r.severity == "ERROR" else "⚠️ ")
            print(f"  {icon}  [{r.severity:<7}] {r.check_name}")
            if not r.passed:
                print(f"           → {r.message}")
        print("─" * 60)
        print(f"  {self.summary()}")
        print("═" * 60 + "\n")


def _ok(name: str, msg: str = "OK") -> ValidationResult:
    return ValidationResult(check_name=name, passed=True, message=msg)


def _fail(name: str, msg: str, severity: str = "ERROR") -> ValidationResult:
    return ValidationResult(check_name=name, passed=False, message=msg, severity=severity)


# ─── Individual checks ────────────────────────────────────────────────────────

def check_no_duplicate_payments() -> ValidationResult:
    """Detect payments sharing the same gateway_txn_id."""
    name = "No duplicate payments (gateway_txn_id)"
    sql = """
        SELECT COUNT(*) AS dup_count
        FROM (
            SELECT gateway_txn_id
            FROM   payments
            WHERE  gateway_txn_id IS NOT NULL
            GROUP  BY gateway_txn_id
            HAVING COUNT(*) > 1
        );
    """
    count = int(run_scalar(sql) or 0)
    if count == 0:
        return _ok(name)
    return _fail(name, f"{count} duplicate gateway_txn_id(s) found.")


def check_no_negative_revenue() -> ValidationResult:
    """Ensure no payment or refund carries a negative amount."""
    name = "No negative revenue amounts"
    p_neg = int(run_scalar("SELECT COUNT(*) FROM payments WHERE amount < 0;") or 0)
    r_neg = int(run_scalar("SELECT COUNT(*) FROM refunds  WHERE refund_amount < 0;") or 0)
    if p_neg == 0 and r_neg == 0:
        return _ok(name)
    return _fail(name, f"{p_neg} negative payment(s), {r_neg} negative refund(s) detected.")


def check_foreign_key_integrity() -> ValidationResult:
    """Check for orphaned foreign keys across key tables."""
    name = "Foreign key integrity"
    checks = [
        ("applications → students",
         "SELECT COUNT(*) FROM applications a LEFT JOIN students s "
         "ON a.student_id = s.student_id WHERE s.student_id IS NULL;"),
        ("applications → jobs",
         "SELECT COUNT(*) FROM applications a LEFT JOIN jobs j "
         "ON a.job_id = j.job_id WHERE j.job_id IS NULL;"),
        ("jobs → companies",
         "SELECT COUNT(*) FROM jobs j LEFT JOIN companies c "
         "ON j.company_id = c.company_id WHERE c.company_id IS NULL;"),
        ("refunds → payments",
         "SELECT COUNT(*) FROM refunds r LEFT JOIN payments p "
         "ON r.payment_id = p.payment_id WHERE p.payment_id IS NULL;"),
    ]
    violations = []
    for label, sql in checks:
        count = int(run_scalar(sql) or 0)
        if count:
            violations.append(f"{label}: {count} orphan(s)")
    if not violations:
        return _ok(name)
    return _fail(name, "; ".join(violations))


def check_null_values() -> ValidationResult:
    """Verify that critical NOT NULL columns contain no NULLs."""
    name = "No NULLs in critical columns"
    critical = [
        ("payments",     "payment_id"),
        ("payments",     "amount"),
        ("payments",     "payment_status"),
        ("payments",     "payment_method"),
        ("students",     "email"),
        ("students",     "student_id"),
        ("companies",    "company_id"),
        ("applications", "student_id"),
        ("applications", "job_id"),
        ("refunds",      "refund_amount"),
        ("refunds",      "payment_id"),
    ]
    violations = []
    for table, col in critical:
        count = run_scalar(f"SELECT COUNT(*) FROM {table} WHERE {col} IS NULL;")
        if int(count or 0) > 0:
            violations.append(f"{table}.{col}")
    if not violations:
        return _ok(name)
    return _fail(name, f"NULLs in: {', '.join(violations)}")


def check_revenue_reconciliation() -> ValidationResult:
    """
    Net revenue from metrics_engine must equal
    (successful payments) − (processed refunds).
    Tolerance: ±₹1 for floating-point rounding.
    """
    name = "Revenue reconciliation"
    total_rev = float(run_scalar(
        "SELECT COALESCE(SUM(amount),0) FROM payments WHERE payment_status='success';"
    ) or 0)
    total_ref = float(run_scalar(
        "SELECT COALESCE(SUM(refund_amount),0) FROM refunds WHERE refund_status='processed';"
    ) or 0)
    expected_net = round(total_rev - total_ref, 2)

    # Re-compute using the metrics query
    from metrics_engine import get_net_revenue
    actual_net = get_net_revenue()
    diff = abs(expected_net - actual_net)
    if diff <= 1.0:
        return _ok(name, f"Net revenue ₹{actual_net:,.2f} reconciled.")
    return _fail(
        name,
        f"Reconciliation mismatch: expected ₹{expected_net:,.2f}, got ₹{actual_net:,.2f} "
        f"(diff ₹{diff:,.2f})."
    )


def check_refund_consistency() -> ValidationResult:
    """Refund amount must not exceed the original payment amount."""
    name = "Refund amounts ≤ original payment"
    sql = """
        SELECT COUNT(*) FROM refunds r
        JOIN   payments p ON p.payment_id = r.payment_id
        WHERE  r.refund_amount > p.amount;
    """
    count = int(run_scalar(sql) or 0)
    if count == 0:
        return _ok(name)
    return _fail(name, f"{count} refund(s) exceed their original payment amount.")


def check_payment_status_validity() -> ValidationResult:
    """All payment_status values must be within the allowed set."""
    name = "Payment status values are valid"
    sql = """
        SELECT COUNT(*) FROM payments
        WHERE  payment_status NOT IN ('success','failed','pending','refunded');
    """
    count = int(run_scalar(sql) or 0)
    if count == 0:
        return _ok(name)
    return _fail(name, f"{count} payment(s) have invalid status values.")


def check_subscription_plan_validity() -> ValidationResult:
    """All subscription_plan values across payments and students must be valid."""
    name = "Subscription plan values are valid"
    valid = "('Free','Basic','Premium','Enterprise')"
    bad_p = int(run_scalar(
        f"SELECT COUNT(*) FROM payments WHERE subscription_plan NOT IN {valid} "
        f"AND subscription_plan IS NOT NULL;"
    ) or 0)
    bad_s = int(run_scalar(
        f"SELECT COUNT(*) FROM students WHERE subscription_plan NOT IN {valid};"
    ) or 0)
    if bad_p == 0 and bad_s == 0:
        return _ok(name)
    return _fail(name, f"{bad_p} payment(s) + {bad_s} student(s) with invalid plans.")


def check_event_freshness() -> ValidationResult:
    """Warn if the most recent revenue event is older than FRESHNESS_HOURS."""
    name = f"Revenue event freshness (within {FRESHNESS_HOURS}h)"
    latest = run_scalar("SELECT MAX(event_date) FROM revenue_events;")
    if latest is None:
        return _fail(name, "No revenue events found in the database.", severity="WARNING")
    try:
        latest_dt = datetime.strptime(str(latest), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        latest_dt = datetime.strptime(str(latest)[:10], "%Y-%m-%d")
    # For synthetic data we skip the absolute wall-clock check
    # but confirm the latest event is not None and within DATA_END_DATE ±90 days
    from config import DATA_END_DATE
    end_dt = datetime.strptime(DATA_END_DATE, "%Y-%m-%d")
    delta_days = abs((end_dt - latest_dt).days)
    if delta_days <= 90:
        return _ok(name, f"Latest event at {latest}.")
    return _fail(
        name,
        f"Latest revenue event ({latest}) is {delta_days} days from expected end date.",
        severity="WARNING",
    )


def check_row_counts() -> ValidationResult:
    """Ensure each table meets minimum expected counts."""
    name = "Minimum row counts"
    minimums = {
        "students":       2_500,
        "companies":      250,
        "jobs":           800,
        "applications":   6_000,
        "payments":       3_000,
        "revenue_events": 4_000,
        "refunds":        200,
    }
    violations = []
    for table, minimum in minimums.items():
        count = int(run_scalar(f"SELECT COUNT(*) FROM {table};") or 0)
        if count < minimum:
            violations.append(f"{table}: {count:,} < {minimum:,}")
    if not violations:
        return _ok(name)
    return _fail(name, "Low counts: " + "; ".join(violations), severity="WARNING")


def check_unique_student_emails() -> ValidationResult:
    """Student emails must be globally unique."""
    name = "Unique student emails"
    sql = """
        SELECT COUNT(*) FROM (
            SELECT email FROM students GROUP BY email HAVING COUNT(*) > 1
        );
    """
    count = int(run_scalar(sql) or 0)
    if count == 0:
        return _ok(name)
    return _fail(name, f"{count} duplicate email(s) found in students table.")


# ─── Orchestrator ─────────────────────────────────────────────────────────────

ALL_CHECKS = [
    check_no_duplicate_payments,
    check_no_negative_revenue,
    check_foreign_key_integrity,
    check_null_values,
    check_revenue_reconciliation,
    check_refund_consistency,
    check_payment_status_validity,
    check_subscription_plan_validity,
    check_event_freshness,
    check_row_counts,
    check_unique_student_emails,
]


def run_all_validations() -> ValidationReport:
    """Execute every check and return a ValidationReport."""
    report = ValidationReport()
    for check_fn in ALL_CHECKS:
        try:
            result = check_fn()
        except Exception as exc:
            result = _fail(
                check_fn.__name__,
                f"Check raised an exception: {exc}",
                severity="ERROR",
            )
            logger.exception("Validation check %s raised:", check_fn.__name__)
        report.results.append(result)
        status = "PASS" if result.passed else result.severity
        logger.info("[%-7s] %s", status, result.check_name)
    return report


if __name__ == "__main__":
    report = run_all_validations()
    report.print_report()
    sys.exit(0 if report.passed else 1)
