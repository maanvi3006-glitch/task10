"""
utils.py — Shared utility functions for PlaceMux Revenue Dashboard.
"""

import sqlite3
import logging
from contextlib import contextmanager
from typing import Any, Generator

import pandas as pd

from config import DB_PATH

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("placemux")


# ─── Database helpers ─────────────────────────────────────────────────────────

@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with foreign-key enforcement enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """
    Execute *sql* against the database and return a DataFrame.

    Parameters
    ----------
    sql    : SELECT statement to execute.
    params : Optional positional bind parameters.

    Returns
    -------
    pd.DataFrame — possibly empty but never raises on empty result sets.
    """
    with get_connection() as conn:
        try:
            df = pd.read_sql_query(sql, conn, params=params)
            return df
        except Exception as exc:
            logger.error("Query failed: %s\nSQL: %s", exc, sql)
            raise


def run_scalar(sql: str, params: tuple = ()) -> Any:
    """Return the first column of the first row, or None."""
    with get_connection() as conn:
        cursor = conn.execute(sql, params)
        row = cursor.fetchone()
        return row[0] if row else None


def execute_ddl(sql: str, conn: sqlite3.Connection) -> None:
    """Execute a DDL statement (CREATE TABLE, CREATE INDEX, etc.)."""
    conn.execute(sql)


# ─── Formatting helpers ───────────────────────────────────────────────────────

def fmt_inr(value: float | None) -> str:
    """Format a number as Indian Rupees (e.g. ₹1,23,456.78)."""
    if value is None:
        return "₹0.00"
    # Use standard comma formatting then fix for Indian numbering
    try:
        value = float(value)
        if value >= 1_00_00_000:
            return f"₹{value / 1_00_00_000:.2f} Cr"
        if value >= 1_00_000:
            return f"₹{value / 1_00_000:.2f} L"
        return f"₹{value:,.2f}"
    except (TypeError, ValueError):
        return "₹0.00"


def fmt_pct(value: float | None, decimals: int = 1) -> str:
    """Format a float as a percentage string."""
    if value is None:
        return "0.0%"
    return f"{float(value):.{decimals}f}%"


def fmt_number(value: float | None) -> str:
    """Format a large integer with comma separators."""
    if value is None:
        return "0"
    return f"{int(value):,}"


# ─── DataFrame helpers ────────────────────────────────────────────────────────

def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Return numerator / denominator, or *default* on zero division."""
    try:
        if denominator == 0:
            return default
        return numerator / denominator
    except (TypeError, ZeroDivisionError):
        return default


def ensure_date_column(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """Cast *col* to datetime if it isn't already."""
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df
