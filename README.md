# PlaceMux — Revenue Command Center

**Phase 2 · Task 10 · Monetization Integration & Revenue Dashboard**

A production-ready Python analytics project that gives startup founders a live view of monetization performance. Every metric originates from SQL queries against a local SQLite database — no hardcoded values, no dummy KPI counters.

---

## Project Overview

PlaceMux is a job-placement platform connecting students with companies. This dashboard tracks:

- Payment health (success / failure / pending / refunded)
- Revenue trends (daily, monthly, MoM growth)
- Subscription plan performance
- Customer lifetime value and conversion funnels
- Refund patterns and data-quality alerts

---

## Folder Structure

```
placemux_revenue_dashboard/
│
├── create_database.py    # DDL — creates all tables and indexes
├── generate_data.py      # Faker-based synthetic data → CSVs
├── load_data.py          # Loads CSVs into SQLite
├── queries.py            # All SQL query definitions (parameterized)
├── metrics_engine.py     # KPI computation layer (calls queries.py)
├── validation.py         # Data-quality and integrity checks
├── dashboard.py          # Streamlit Revenue Command Center
├── config.py             # Centralized settings and constants
├── utils.py              # Shared helpers (DB, formatting)
├── requirements.txt
├── README.md
├── SCHEMA.md
├── placemux.db           # Generated SQLite database (gitignored)
│
├── data/
│   ├── students.csv
│   ├── companies.csv
│   ├── jobs.csv
│   ├── applications.csv
│   ├── payments.csv
│   ├── subscriptions.csv
│   ├── refunds.csv
│   └── revenue_events.csv
│
└── docs/
```

---

## Installation

### 1 · Clone / download the project

```bash
git clone <your-repo-url>
cd placemux_revenue_dashboard
```

### 2 · Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

### 3 · Install dependencies

```bash
pip install -r requirements.txt
```

### 4 · Bootstrap the project (one-time setup)

```bash
# Step 1 — Create the SQLite schema
python create_database.py

# Step 2 — Generate synthetic data (CSVs in data/)
python generate_data.py

# Step 3 — Load CSVs into SQLite
python load_data.py --verify

# Step 4 (optional) — Run data-quality checks
python validation.py
```

### 5 · Launch the dashboard

```bash
streamlit run dashboard.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## Database Schema

See [SCHEMA.md](SCHEMA.md) for full column definitions, constraints, and index documentation.

---

## Dashboard Features

| Feature | Description |
|---|---|
| KPI Cards | Total / Net / Gross Revenue, MRR, Success Rate, ATv, Active Payers, CLV, Conversion Rate |
| Daily Revenue Trend | Line + bar combo with transaction volume overlay |
| Monthly Revenue Trend | Bar chart with MoM comparison |
| Payment Method Donut | Revenue share by UPI / Card / Net Banking / Wallet |
| Subscription Plan Bar | Revenue per plan tier |
| Payment Status Distribution | Success / Failed / Pending / Refunded counts |
| Revenue Funnel | Registered → Applied → Paid |
| Top Companies | Horizontal bar chart of top 10 revenue-generating companies |
| Revenue by Event Type | Subscription vs one-off fees |
| Refund Trend | Monthly refund amount and count |
| Revenue Heatmap | Day-of-week × hour-of-day heat map |
| Top Customers | Ranked table with plan and total spend |
| Top Revenue Days | Ranked table of best-performing days |
| Filters | Date range, Plan, Payment Method, Company |
| Validation Panel | One-click data-quality report with 11 checks |

---

## SQL Query Explanations

All queries live in `queries.py`. Key patterns:

**Parameterized date filters** — every query accepts `start_date` / `end_date` bind parameters, never string interpolation.

**Window functions** — `q_revenue_growth` uses `LAG()` over monthly revenue to compute MoM growth without Python arithmetic.

**CTEs** — `q_net_revenue` and `q_conversion_rate` use subqueries to keep the logic self-contained and auditable.

**Aggregation with NULLIF** — all percentage calculations use `NULLIF(denominator, 0)` to prevent division-by-zero errors.

---

## Validation Rules

`validation.py` runs 11 checks automatically:

| # | Check | Severity |
|---|---|---|
| 1 | No duplicate `gateway_txn_id` values | ERROR |
| 2 | No negative payment or refund amounts | ERROR |
| 3 | Foreign key integrity (4 relationships) | ERROR |
| 4 | No NULLs in critical columns | ERROR |
| 5 | Revenue reconciliation (net = total − refunds, ±₹1) | ERROR |
| 6 | Refund amounts ≤ original payment | ERROR |
| 7 | Valid `payment_status` enum values | ERROR |
| 8 | Valid `subscription_plan` enum values | ERROR |
| 9 | Revenue event freshness | WARNING |
| 10 | Minimum row counts per table | WARNING |
| 11 | Unique student email addresses | ERROR |

---

## Deployment on Streamlit Cloud

1. Push the repo to GitHub (add `placemux.db` and `data/` to `.gitignore` OR commit seed data).
2. Create a `requirements.txt` at the root (already included).
3. Add a `packages.txt` if system deps are needed (none required here).
4. On [share.streamlit.io](https://share.streamlit.io) → **New app** → select repo / branch / `dashboard.py`.
5. Add a startup script via `postinstall` in `.streamlit/config.toml` or a `setup.sh`:

```bash
#!/bin/bash
python create_database.py
python generate_data.py
python load_data.py
```

6. In Streamlit Cloud → **Advanced settings** → set `PYTHONPATH` if needed.

> **Note:** Streamlit Cloud has an ephemeral filesystem. The SQLite database regenerates on each cold start. For a persistent backend, replace `DB_PATH` in `config.py` with a remote PostgreSQL URL and update `utils.py` to use `psycopg2`.

---

## Resetting the Database

```bash
python create_database.py --reset   # drops all tables
python generate_data.py             # regenerates CSVs
python load_data.py --truncate      # reloads all data
```

---

## Tech Stack

| Layer | Tool |
|---|---|
| Language | Python 3.11+ |
| Database | SQLite 3 |
| Data generation | Faker 25, NumPy |
| Data manipulation | Pandas 2 |
| Visualizations | Plotly 5 |
| Dashboard | Streamlit 1.35 |

---

*PlaceMux · Altrodav Technologies Pvt. Ltd. · Phase 2 Task 10*
