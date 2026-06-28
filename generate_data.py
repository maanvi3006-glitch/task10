"""
generate_data.py — Generate realistic synthetic data for PlaceMux using Faker.

Produces CSVs in data/ directory. Run after create_database.py.

Usage:
    python generate_data.py
"""

import json
import random
import uuid
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from faker import Faker

from config import (
    NUM_STUDENTS, NUM_COMPANIES, NUM_JOBS, NUM_APPLICATIONS,
    NUM_PAYMENTS, NUM_REVENUE_EVENTS, NUM_REFUNDS,
    PAYMENT_STATUSES, PAYMENT_STATUS_WEIGHTS,
    PAYMENT_METHODS, PAYMENT_METHOD_WEIGHTS,
    SUBSCRIPTION_PLANS, SUBSCRIPTION_PLAN_WEIGHTS,
    SUBSCRIPTION_PRICES, APPLICATION_STATUSES,
    REVENUE_EVENT_TYPES, DATA_START_DATE, DATA_END_DATE,
    CSV_FILES,
)
from utils import logger

fake = Faker("en_IN")
random.seed(42)
np.random.seed(42)
Faker.seed(42)

START_DATE = datetime.strptime(DATA_START_DATE, "%Y-%m-%d")
END_DATE   = datetime.strptime(DATA_END_DATE,   "%Y-%m-%d")
DATE_RANGE_DAYS = (END_DATE - START_DATE).days


# ─── Helpers ──────────────────────────────────────────────────────────────────

def rand_date(start: datetime = START_DATE, end: datetime = END_DATE) -> str:
    """Return a random ISO datetime string between start and end."""
    delta = random.randint(0, (end - start).days)
    dt = start + timedelta(days=delta, hours=random.randint(0, 23),
                           minutes=random.randint(0, 59))
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def weighted_choice(choices: list, weights: list) -> str:
    return random.choices(choices, weights=weights, k=1)[0]


INDIAN_CITIES = [
    "Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai",
    "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
    "Chandigarh", "Bhopal", "Indore", "Nagpur", "Surat",
    "Kochi", "Coimbatore", "Visakhapatnam", "Patna", "Vadodara",
]

INDIAN_STATES = [
    "Maharashtra", "Delhi", "Karnataka", "Telangana", "Tamil Nadu",
    "Gujarat", "Rajasthan", "Uttar Pradesh", "Punjab", "Madhya Pradesh",
    "West Bengal", "Kerala", "Andhra Pradesh", "Bihar", "Haryana",
]

DEGREES = ["B.Tech", "M.Tech", "BCA", "MCA", "B.Sc", "M.Sc", "MBA", "B.Com"]
BRANCHES = [
    "Computer Science", "Information Technology", "Electronics",
    "Mechanical", "Civil", "Data Science", "AI & ML", "Cybersecurity",
]
INDUSTRIES = [
    "Software", "Fintech", "Edtech", "Healthcare", "E-commerce",
    "Logistics", "Gaming", "SaaS", "Consulting", "Manufacturing",
]
SKILLS_POOL = [
    "Python", "Java", "SQL", "React", "Node.js", "Machine Learning",
    "Data Analysis", "Excel", "Tableau", "AWS", "Docker", "Git",
    "Django", "FastAPI", "PostgreSQL", "MongoDB", "Spark", "Kafka",
]
JOB_TITLES = [
    "Software Engineer", "Data Analyst", "Backend Developer",
    "Frontend Developer", "Full Stack Developer", "ML Engineer",
    "DevOps Engineer", "Product Manager", "Business Analyst",
    "Cloud Engineer", "Mobile Developer", "QA Engineer",
]
REFUND_REASONS = [
    "Duplicate payment", "Service not rendered", "Accidental charge",
    "Plan downgrade", "Technical error", "Customer request",
    "Fraud suspected", "Incorrect amount charged",
]


# ─── Generators ───────────────────────────────────────────────────────────────

def generate_students() -> pd.DataFrame:
    logger.info("Generating %d students …", NUM_STUDENTS)
    records = []
    emails_seen: set[str] = set()
    for i in range(NUM_STUDENTS):
        email = fake.unique.email()
        while email in emails_seen:
            email = fake.unique.email()
        emails_seen.add(email)

        skills = random.sample(SKILLS_POOL, k=random.randint(3, 7))
        records.append({
            "student_id":        i + 1,
            "full_name":         fake.name(),
            "email":             email,
            "phone":             fake.phone_number()[:15],
            "city":              random.choice(INDIAN_CITIES),
            "state":             random.choice(INDIAN_STATES),
            "degree":            random.choice(DEGREES),
            "branch":            random.choice(BRANCHES),
            "graduation_year":   random.randint(2020, 2026),
            "cgpa":              round(random.uniform(5.0, 10.0), 2),
            "skills":            json.dumps(skills),
            "subscription_plan": weighted_choice(SUBSCRIPTION_PLANS, SUBSCRIPTION_PLAN_WEIGHTS),
            "created_at":        rand_date(),
            "updated_at":        rand_date(),
        })
    return pd.DataFrame(records)


def generate_companies() -> pd.DataFrame:
    logger.info("Generating %d companies …", NUM_COMPANIES)
    records = []
    for i in range(NUM_COMPANIES):
        records.append({
            "company_id":        i + 1,
            "company_name":      fake.company(),
            "industry":          random.choice(INDUSTRIES),
            "city":              random.choice(INDIAN_CITIES),
            "state":             random.choice(INDIAN_STATES),
            "website":           fake.url(),
            "employee_count":    random.choice([10, 50, 100, 500, 1000, 5000, 10000]),
            "subscription_plan": weighted_choice(SUBSCRIPTION_PLANS, SUBSCRIPTION_PLAN_WEIGHTS),
            "created_at":        rand_date(),
        })
    return pd.DataFrame(records)


def generate_jobs(companies: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating %d jobs …", NUM_JOBS)
    company_ids = companies["company_id"].tolist()
    records = []
    for i in range(NUM_JOBS):
        posted = rand_date()
        posted_dt = datetime.strptime(posted, "%Y-%m-%d %H:%M:%S")
        closes_dt = posted_dt + timedelta(days=random.randint(14, 90))
        records.append({
            "job_id":          i + 1,
            "company_id":      random.choice(company_ids),
            "title":           random.choice(JOB_TITLES),
            "location":        random.choice(INDIAN_CITIES),
            "job_type":        random.choice(["Full-time", "Internship", "Contract", "Part-time"]),
            "salary_min":      random.choice([300000, 400000, 500000, 600000, 800000]),
            "salary_max":      random.choice([800000, 1000000, 1200000, 1500000, 2000000]),
            "required_skills": json.dumps(random.sample(SKILLS_POOL, k=random.randint(2, 5))),
            "posted_at":       posted,
            "closes_at":       closes_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "is_active":       random.choices([1, 0], weights=[0.8, 0.2])[0],
        })
    return pd.DataFrame(records)


def generate_applications(students: pd.DataFrame, jobs: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating %d applications …", NUM_APPLICATIONS)
    student_ids = students["student_id"].tolist()
    job_ids     = jobs["job_id"].tolist()
    seen: set[tuple] = set()
    records = []
    attempts = 0
    while len(records) < NUM_APPLICATIONS and attempts < NUM_APPLICATIONS * 5:
        attempts += 1
        s = random.choice(student_ids)
        j = random.choice(job_ids)
        if (s, j) in seen:
            continue
        seen.add((s, j))
        records.append({
            "application_id": len(records) + 1,
            "student_id":     s,
            "job_id":         j,
            "status":         random.choice(APPLICATION_STATUSES),
            "applied_at":     rand_date(),
            "updated_at":     rand_date(),
            "cover_letter":   fake.paragraph(nb_sentences=3),
        })
    return pd.DataFrame(records)


def generate_payments(students: pd.DataFrame, companies: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating %d payments …", NUM_PAYMENTS)
    student_ids  = students["student_id"].tolist()
    company_ids  = companies["company_id"].tolist()
    records = []

    for i in range(NUM_PAYMENTS):
        plan   = weighted_choice(SUBSCRIPTION_PLANS, SUBSCRIPTION_PLAN_WEIGHTS)
        # Vary amounts realistically around plan price
        base   = SUBSCRIPTION_PRICES[plan]
        if base == 0:
            base = random.choice([99.0, 199.0, 299.0])   # one-off fees on free plan
        amount = round(base * random.uniform(0.9, 1.1), 2)
        status = weighted_choice(PAYMENT_STATUSES, PAYMENT_STATUS_WEIGHTS)

        # Assign to student or company (70 / 30 split)
        if random.random() < 0.70:
            student_id = random.choice(student_ids)
            company_id = None
        else:
            student_id = None
            company_id = random.choice(company_ids)

        records.append({
            "payment_id":        i + 1,
            "student_id":        student_id,
            "company_id":        company_id,
            "amount":            amount,
            "currency":          "INR",
            "payment_method":    weighted_choice(PAYMENT_METHODS, PAYMENT_METHOD_WEIGHTS),
            "payment_status":    status,
            "gateway_txn_id":    str(uuid.uuid4()),
            "subscription_plan": plan,
            "description":       f"{plan} plan payment",
            "paid_at":           rand_date(),
            "created_at":        rand_date(),
        })
    return pd.DataFrame(records)


def generate_revenue_events(payments: pd.DataFrame, students: pd.DataFrame,
                             companies: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating %d revenue events …", NUM_REVENUE_EVENTS)
    successful = payments[payments["payment_status"] == "success"]
    student_ids = students["student_id"].tolist()
    company_ids = companies["company_id"].tolist()
    records = []

    # Derive events from successful payments first
    for _, row in successful.iterrows():
        if len(records) >= NUM_REVENUE_EVENTS:
            break
        sid = row["student_id"]
        cid = row["company_id"]
        records.append({
            "event_id":   len(records) + 1,
            "payment_id": int(row["payment_id"]),
            "student_id": int(sid) if pd.notna(sid) else None,
            "company_id": int(cid) if pd.notna(cid) else None,
            "event_type": "subscription_payment",
            "amount":     float(row["amount"]),
            "currency":   "INR",
            "event_date": row["paid_at"],
            "metadata":   json.dumps({"plan": row["subscription_plan"]}),
        })

    # Fill remaining with other event types
    while len(records) < NUM_REVENUE_EVENTS:
        etype  = random.choice(REVENUE_EVENT_TYPES[1:])  # skip subscription_payment
        amount = round(random.uniform(49, 999), 2)
        records.append({
            "event_id":   len(records) + 1,
            "payment_id": None,
            "student_id": random.choice(student_ids),
            "company_id": None,
            "event_type": etype,
            "amount":     amount,
            "currency":   "INR",
            "event_date": rand_date(),
            "metadata":   json.dumps({"source": etype}),
        })

    return pd.DataFrame(records[:NUM_REVENUE_EVENTS])


def generate_refunds(payments: pd.DataFrame) -> pd.DataFrame:
    logger.info("Generating %d refunds …", NUM_REFUNDS)
    # Only refund payments that were marked 'refunded' or some 'success' ones
    eligible = payments[payments["payment_status"].isin(["refunded", "success"])].copy()
    sample   = eligible.sample(n=min(NUM_REFUNDS, len(eligible)), random_state=42)
    records  = []

    for _, row in sample.iterrows():
        refund_amt = round(float(row["amount"]) * random.uniform(0.5, 1.0), 2)
        records.append({
            "refund_id":     len(records) + 1,
            "payment_id":    int(row["payment_id"]),
            "student_id":    int(row["student_id"]) if pd.notna(row["student_id"]) else None,
            "refund_amount": refund_amt,
            "reason":        random.choice(REFUND_REASONS),
            "refund_status": weighted_choice(
                ["processed", "pending", "rejected"], [0.75, 0.15, 0.10]
            ),
            "refunded_at":   rand_date(),
            "created_at":    rand_date(),
        })
    return pd.DataFrame(records)


# ─── Subscriptions view ───────────────────────────────────────────────────────

def generate_subscriptions(payments: pd.DataFrame) -> pd.DataFrame:
    """Derive a subscriptions table from successful plan payments."""
    logger.info("Deriving subscriptions table …")
    sub = (
        payments[payments["payment_status"] == "success"]
        .dropna(subset=["student_id"])
        [["student_id", "subscription_plan", "paid_at", "amount"]]
        .copy()
    )
    sub = sub.rename(columns={"paid_at": "subscribed_at", "amount": "amount_paid"})
    sub["subscription_id"] = range(1, len(sub) + 1)
    sub["status"] = "active"
    # Expire ~20 % to simulate churn
    churn_idx = sub.sample(frac=0.20, random_state=42).index
    sub.loc[churn_idx, "status"] = "cancelled"
    return sub[["subscription_id", "student_id", "subscription_plan",
                "amount_paid", "subscribed_at", "status"]]


# ─── Orchestrator ─────────────────────────────────────────────────────────────

def generate_all() -> None:
    from pathlib import Path
    Path(CSV_FILES["students"]).parent.mkdir(parents=True, exist_ok=True)

    students  = generate_students()
    companies = generate_companies()
    jobs      = generate_jobs(companies)
    apps      = generate_applications(students, jobs)
    payments  = generate_payments(students, companies)
    rev_events = generate_revenue_events(payments, students, companies)
    refunds   = generate_refunds(payments)
    subs      = generate_subscriptions(payments)

    datasets = {
        "students":       students,
        "companies":      companies,
        "jobs":           jobs,
        "applications":   apps,
        "payments":       payments,
        "revenue_events": rev_events,
        "refunds":        refunds,
        "subscriptions":  subs,
    }

    for name, df in datasets.items():
        path = CSV_FILES[name]
        df.to_csv(path, index=False)
        logger.info("Saved %s → %s  (%d rows)", name, path, len(df))

    logger.info("Data generation complete.")


if __name__ == "__main__":
    generate_all()
