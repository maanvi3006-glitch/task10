"""
load_data.py — Load generated CSVs into the PlaceMux SQLite database.

Handles type coercion, NULL handling, and upsert-safe inserts.

Usage:
    python load_data.py
    python load_data.py --truncate   # clears tables before loading
"""

import argparse
import sqlite3

import pandas as pd

from config import DB_PATH, CSV_FILES
from utils import get_connection, logger


# ─── Load order matters (respect FK dependencies) ─────────────────────────────

LOAD_ORDER = [
    "students",
    "companies",
    "jobs",
    "applications",
    "payments",
    "revenue_events",
    "refunds",
    "subscriptions",
]

# Map CSV name → SQLite table name
TABLE_MAP: dict[str, str] = {
    "students":       "students",
    "companies":      "companies",
    "jobs":           "jobs",
    "applications":   "applications",
    "payments":       "payments",
    "revenue_events": "revenue_events",
    "refunds":        "refunds",
    "subscriptions":  "subscriptions",
}

# Columns that should be coerced to nullable int
NULLABLE_INT_COLS: dict[str, list[str]] = {
    "payments":       ["student_id", "company_id"],
    "revenue_events": ["payment_id", "student_id", "company_id"],
    "refunds":        ["student_id"],
    "subscriptions":  ["student_id"],
}


def _create_subscriptions_table_if_missing(conn: sqlite3.Connection) -> None:
    """Create subscriptions table if it wasn't created by create_database.py."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS subscriptions (
            subscription_id   INTEGER PRIMARY KEY,
            student_id        INTEGER REFERENCES students (student_id) ON DELETE SET NULL,
            subscription_plan TEXT    NOT NULL
                              CHECK (subscription_plan IN ('Free','Basic','Premium','Enterprise')),
            amount_paid       REAL    NOT NULL DEFAULT 0,
            subscribed_at     TEXT    NOT NULL DEFAULT (datetime('now')),
            status            TEXT    NOT NULL DEFAULT 'active'
                              CHECK (status IN ('active','cancelled','expired'))
        );
    """)
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_subs_student ON subscriptions (student_id);"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_subs_plan    ON subscriptions (subscription_plan);"
    )
    conn.commit()


def _coerce_nullables(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """Convert float NaN in nullable-int columns to None so SQLite stores NULL."""
    for col in NULLABLE_INT_COLS.get(table, []):
        if col in df.columns:
            df[col] = df[col].where(df[col].notna(), other=None)
            # Downcast float → Int64 (nullable) where possible
            try:
                df[col] = df[col].astype("Int64")
            except (TypeError, ValueError):
                pass
    return df


def load_table(table: str, truncate: bool, conn: sqlite3.Connection) -> int:
    """
    Load a single CSV into its SQLite table.

    Parameters
    ----------
    table    : logical name (key in LOAD_ORDER).
    truncate : if True, DELETE all rows before inserting.
    conn     : open SQLite connection.

    Returns
    -------
    Number of rows inserted.
    """
    csv_path = CSV_FILES.get(table)
    if not csv_path:
        logger.warning("No CSV path configured for '%s' — skipping.", table)
        return 0

    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        logger.error("CSV not found: %s — run generate_data.py first.", csv_path)
        return 0

    sql_table = TABLE_MAP[table]

    if truncate:
        conn.execute(f"DELETE FROM {sql_table};")
        logger.info("Truncated table: %s", sql_table)

    df = _coerce_nullables(df, table)

    # Strip timezone info from datetime columns if present
    for col in df.select_dtypes(include=["datetime64[ns, UTC]", "datetimetz"]).columns:
        df[col] = df[col].dt.tz_localize(None)

    df.to_sql(
        sql_table,
        conn,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=500,
    )

    logger.info("Loaded %-20s → %s  (%d rows)", table, sql_table, len(df))
    return len(df)


def load_all(truncate: bool = False) -> None:
    """Load all CSVs into SQLite in dependency order."""
    with get_connection() as conn:
        _create_subscriptions_table_if_missing(conn)

        total = 0
        for table in LOAD_ORDER:
            total += load_table(table, truncate=truncate, conn=conn)
        conn.commit()

    logger.info("Load complete — %d total rows inserted.", total)


def verify_counts() -> None:
    """Print row counts for every loaded table."""
    with get_connection() as conn:
        tables = [row[0] for row in
                  conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")]
        print("\n─── Table row counts ───────────────────────────────")
        for tbl in tables:
            count = conn.execute(f"SELECT COUNT(*) FROM {tbl};").fetchone()[0]
            print(f"  {tbl:<25} {count:>8,}")
        print("────────────────────────────────────────────────────\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load PlaceMux CSVs into SQLite.")
    parser.add_argument("--truncate", action="store_true",
                        help="Delete all rows before loading (safe re-load).")
    parser.add_argument("--verify",   action="store_true",
                        help="Print row counts after loading.")
    args = parser.parse_args()

    load_all(truncate=args.truncate)

    if args.verify:
        verify_counts()
