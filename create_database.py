"""
create_database.py — Creates the normalized SQLite schema for PlaceMux.

Run once (or re-run with --reset to drop and recreate everything).

Usage:
    python create_database.py
    python create_database.py --reset
"""

import argparse
import sqlite3
import sys

from config import DB_PATH
from utils import logger


# ─── DDL statements ───────────────────────────────────────────────────────────

DDL_STATEMENTS: list[str] = [
    # ── students ──────────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS students (
        student_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name       TEXT    NOT NULL,
        email           TEXT    NOT NULL UNIQUE,
        phone           TEXT,
        city            TEXT,
        state           TEXT,
        degree          TEXT,
        branch          TEXT,
        graduation_year INTEGER,
        cgpa            REAL    CHECK (cgpa BETWEEN 0 AND 10),
        skills          TEXT,                          -- JSON array stored as text
        subscription_plan TEXT NOT NULL DEFAULT 'Free'
                        CHECK (subscription_plan IN ('Free','Basic','Premium','Enterprise')),
        created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
        updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_students_email ON students (email);",
    "CREATE INDEX IF NOT EXISTS idx_students_plan  ON students (subscription_plan);",

    # ── companies ─────────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS companies (
        company_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        company_name    TEXT    NOT NULL,
        industry        TEXT,
        city            TEXT,
        state           TEXT,
        website         TEXT,
        employee_count  INTEGER,
        subscription_plan TEXT NOT NULL DEFAULT 'Free'
                        CHECK (subscription_plan IN ('Free','Basic','Premium','Enterprise')),
        created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_companies_name  ON companies (company_name);",
    "CREATE INDEX IF NOT EXISTS idx_companies_plan  ON companies (subscription_plan);",

    # ── subscription_plans ────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS subscription_plans (
        plan_id         INTEGER PRIMARY KEY AUTOINCREMENT,
        plan_name       TEXT    NOT NULL UNIQUE
                        CHECK (plan_name IN ('Free','Basic','Premium','Enterprise')),
        monthly_price   REAL    NOT NULL CHECK (monthly_price >= 0),
        annual_price    REAL    NOT NULL CHECK (annual_price >= 0),
        features        TEXT,                          -- JSON
        max_applications INTEGER,
        created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
    );
    """,

    # ── jobs ──────────────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS jobs (
        job_id          INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id      INTEGER NOT NULL REFERENCES companies (company_id) ON DELETE CASCADE,
        title           TEXT    NOT NULL,
        location        TEXT,
        job_type        TEXT    CHECK (job_type IN ('Full-time','Part-time','Internship','Contract')),
        salary_min      REAL,
        salary_max      REAL,
        required_skills TEXT,
        posted_at       TEXT    NOT NULL DEFAULT (datetime('now')),
        closes_at       TEXT,
        is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_jobs_company   ON jobs (company_id);",
    "CREATE INDEX IF NOT EXISTS idx_jobs_posted_at ON jobs (posted_at);",

    # ── applications ──────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS applications (
        application_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id      INTEGER NOT NULL REFERENCES students    (student_id) ON DELETE CASCADE,
        job_id          INTEGER NOT NULL REFERENCES jobs        (job_id)     ON DELETE CASCADE,
        status          TEXT    NOT NULL DEFAULT 'applied'
                        CHECK (status IN ('applied','shortlisted','interviewed','offered','rejected','withdrawn')),
        applied_at      TEXT    NOT NULL DEFAULT (datetime('now')),
        updated_at      TEXT    NOT NULL DEFAULT (datetime('now')),
        cover_letter    TEXT,
        UNIQUE (student_id, job_id)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_apps_student   ON applications (student_id);",
    "CREATE INDEX IF NOT EXISTS idx_apps_job       ON applications (job_id);",
    "CREATE INDEX IF NOT EXISTS idx_apps_status    ON applications (status);",
    "CREATE INDEX IF NOT EXISTS idx_apps_applied   ON applications (applied_at);",

    # ── payments ──────────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS payments (
        payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id      INTEGER REFERENCES students (student_id) ON DELETE SET NULL,
        company_id      INTEGER REFERENCES companies(company_id) ON DELETE SET NULL,
        amount          REAL    NOT NULL CHECK (amount >= 0),
        currency        TEXT    NOT NULL DEFAULT 'INR',
        payment_method  TEXT    NOT NULL
                        CHECK (payment_method IN ('UPI','Credit Card','Debit Card','Net Banking','Wallet')),
        payment_status  TEXT    NOT NULL
                        CHECK (payment_status IN ('success','failed','pending','refunded')),
        gateway_txn_id  TEXT    UNIQUE,
        subscription_plan TEXT  CHECK (subscription_plan IN ('Free','Basic','Premium','Enterprise')),
        description     TEXT,
        paid_at         TEXT    NOT NULL DEFAULT (datetime('now')),
        created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_payments_student   ON payments (student_id);",
    "CREATE INDEX IF NOT EXISTS idx_payments_company   ON payments (company_id);",
    "CREATE INDEX IF NOT EXISTS idx_payments_status    ON payments (payment_status);",
    "CREATE INDEX IF NOT EXISTS idx_payments_method    ON payments (payment_method);",
    "CREATE INDEX IF NOT EXISTS idx_payments_paid_at   ON payments (paid_at);",
    "CREATE INDEX IF NOT EXISTS idx_payments_plan      ON payments (subscription_plan);",

    # ── revenue_events ────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS revenue_events (
        event_id        INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_id      INTEGER REFERENCES payments (payment_id) ON DELETE SET NULL,
        student_id      INTEGER REFERENCES students (student_id) ON DELETE SET NULL,
        company_id      INTEGER REFERENCES companies(company_id) ON DELETE SET NULL,
        event_type      TEXT    NOT NULL,
        amount          REAL    NOT NULL CHECK (amount >= 0),
        currency        TEXT    NOT NULL DEFAULT 'INR',
        event_date      TEXT    NOT NULL DEFAULT (datetime('now')),
        metadata        TEXT                                       -- JSON
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_revevents_payment ON revenue_events (payment_id);",
    "CREATE INDEX IF NOT EXISTS idx_revevents_date    ON revenue_events (event_date);",
    "CREATE INDEX IF NOT EXISTS idx_revevents_type    ON revenue_events (event_type);",

    # ── refunds ───────────────────────────────────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS refunds (
        refund_id       INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_id      INTEGER NOT NULL REFERENCES payments (payment_id) ON DELETE CASCADE,
        student_id      INTEGER REFERENCES students (student_id) ON DELETE SET NULL,
        refund_amount   REAL    NOT NULL CHECK (refund_amount > 0),
        reason          TEXT,
        refund_status   TEXT    NOT NULL DEFAULT 'processed'
                        CHECK (refund_status IN ('processed','pending','rejected')),
        refunded_at     TEXT    NOT NULL DEFAULT (datetime('now')),
        created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_refunds_payment ON refunds (payment_id);",
    "CREATE INDEX IF NOT EXISTS idx_refunds_student ON refunds (student_id);",
    "CREATE INDEX IF NOT EXISTS idx_refunds_date    ON refunds (refunded_at);",
]


# ─── Seed subscription_plans ──────────────────────────────────────────────────

SEED_PLANS_SQL = """
INSERT OR IGNORE INTO subscription_plans
    (plan_name, monthly_price, annual_price, features, max_applications)
VALUES
    ('Free',       0,     0,     '["Basic search","5 applications/month"]',        5),
    ('Basic',      499,   4990,  '["50 applications/month","Email alerts"]',        50),
    ('Premium',    1499,  14990, '["Unlimited applications","Priority support","Resume boost"]', -1),
    ('Enterprise', 4999,  49990, '["All Premium","Dedicated account manager","Analytics"]', -1);
"""


# ─── Main ─────────────────────────────────────────────────────────────────────

def create_schema(reset: bool = False) -> None:
    """Create (or reset) the PlaceMux database schema."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")

    if reset:
        logger.warning("--reset flag set: dropping all tables …")
        tables = [
            "refunds", "revenue_events", "payments",
            "applications", "jobs", "subscription_plans",
            "companies", "students",
        ]
        for tbl in tables:
            conn.execute(f"DROP TABLE IF EXISTS {tbl};")
        conn.commit()
        logger.info("All tables dropped.")

    logger.info("Creating schema …")
    for stmt in DDL_STATEMENTS:
        conn.execute(stmt)

    conn.execute(SEED_PLANS_SQL)
    conn.commit()
    conn.close()
    logger.info("Schema created successfully at: %s", DB_PATH)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create PlaceMux SQLite schema.")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate all tables.")
    args = parser.parse_args()
    create_schema(reset=args.reset)
