"""
config.py — Centralized configuration for PlaceMux Revenue Dashboard.
All paths, constants, and settings live here.
"""

import os
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = BASE_DIR / "data"
DOCS_DIR: Path = BASE_DIR / "docs"
DB_PATH: str = str(BASE_DIR / "placemux.db")

# ─── Dataset sizes ────────────────────────────────────────────────────────────
NUM_STUDENTS: int = 3_000
NUM_COMPANIES: int = 300
NUM_JOBS: int = 1_000
NUM_APPLICATIONS: int = 8_000
NUM_PAYMENTS: int = 4_000
NUM_REVENUE_EVENTS: int = 6_000
NUM_REFUNDS: int = 300

# ─── Enumerations ─────────────────────────────────────────────────────────────
PAYMENT_STATUSES: list[str] = ["success", "failed", "pending", "refunded"]
PAYMENT_STATUS_WEIGHTS: list[float] = [0.70, 0.15, 0.10, 0.05]

PAYMENT_METHODS: list[str] = ["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"]
PAYMENT_METHOD_WEIGHTS: list[float] = [0.35, 0.25, 0.20, 0.12, 0.08]

SUBSCRIPTION_PLANS: list[str] = ["Free", "Basic", "Premium", "Enterprise"]
SUBSCRIPTION_PLAN_WEIGHTS: list[float] = [0.40, 0.30, 0.20, 0.10]

SUBSCRIPTION_PRICES: dict[str, float] = {
    "Free": 0.0,
    "Basic": 499.0,
    "Premium": 1499.0,
    "Enterprise": 4999.0,
}

APPLICATION_STATUSES: list[str] = ["applied", "shortlisted", "interviewed", "offered", "rejected", "withdrawn"]

REVENUE_EVENT_TYPES: list[str] = [
    "subscription_payment",
    "job_application_fee",
    "resume_boost",
    "premium_visibility",
    "placement_fee",
]

# ─── Date range for synthetic data ────────────────────────────────────────────
DATA_START_DATE: str = "2024-01-01"
DATA_END_DATE: str = "2024-12-31"

# ─── Dashboard UI ─────────────────────────────────────────────────────────────
DASHBOARD_TITLE: str = "PlaceMux — Revenue Command Center"
DASHBOARD_PAGE_ICON: str = "💰"
THEME_PRIMARY_COLOR: str = "#4F46E5"   # indigo-600
THEME_SUCCESS_COLOR: str = "#10B981"   # emerald-500
THEME_DANGER_COLOR: str = "#EF4444"    # red-500
THEME_WARNING_COLOR: str = "#F59E0B"   # amber-500
THEME_NEUTRAL_COLOR: str = "#6B7280"   # gray-500

# ─── Validation thresholds ────────────────────────────────────────────────────
MAX_ALLOWED_DUPLICATE_RATIO: float = 0.0   # zero tolerance
MAX_NULL_RATIO: float = 0.0                # zero tolerance for key fields
FRESHNESS_HOURS: int = 48                  # events older than this trigger a warning

# ─── CSV export filenames ─────────────────────────────────────────────────────
CSV_FILES: dict[str, str] = {
    "students": str(DATA_DIR / "students.csv"),
    "companies": str(DATA_DIR / "companies.csv"),
    "jobs": str(DATA_DIR / "jobs.csv"),
    "applications": str(DATA_DIR / "applications.csv"),
    "payments": str(DATA_DIR / "payments.csv"),
    "subscriptions": str(DATA_DIR / "subscriptions.csv"),
    "refunds": str(DATA_DIR / "refunds.csv"),
    "revenue_events": str(DATA_DIR / "revenue_events.csv"),
}
