"""
Synthetic transaction data generator — Personal Finance Dashboard (MVP 1)

Generates 6 months of realistic fake transaction data matching the
DynamoDB Transactions schema, and writes one JSON batch file per month
to ./data/ (batch-style, mirroring how the ingest Lambda will receive data).

Each transaction has: id, title, amount, date, merchant, category,
elasticity, isAnomaly, isRecurring, rawBatchS3Key (left empty here —
filled in later when the batch is actually uploaded to S3).

Run: python generate_synthetic_data.py
"""

import json
import random
from datetime import date
from pathlib import Path

random.seed(42)  # reproducible output — remove this line for fresh randomness each run

# ---------------------------------------------------------------------------
# 1. Static config — the "rules" of the fake financial life being generated
# ---------------------------------------------------------------------------

# category -> elasticity ("inelastic" = must-have, "elastic" = discretionary)
CATEGORIES = {
    "Rent": "inelastic",
    "Utilities": "inelastic",
    "Groceries": "inelastic",
    "Gas": "inelastic",
    "Dining": "elastic",
    "Entertainment": "elastic",
    "Shopping": "elastic",
    "Subscriptions": "elastic",
    "Travel": "elastic",
}

# recurring monthly charges: name, category, starting price, day of month billed
RECURRING_SUBSCRIPTIONS = [
    {"name": "StreamPlus", "category": "Subscriptions", "start_price": 9.99, "day": 3},
    {"name": "CloudBackup Pro", "category": "Subscriptions", "start_price": 4.99, "day": 15},
    {"name": "MusicWave", "category": "Subscriptions", "start_price": 5.99, "day": 20},
]

# fixed monthly bills (same amount every month, always inelastic)
FIXED_BILLS = [
    {"name": "Shard Apartments", "category": "Rent", "amount": 1400.00, "day": 1},
    {"name": "City Power & Water", "category": "Utilities", "amount": 95.00, "day": 5},
]

MERCHANTS_BY_CATEGORY = {
    "Groceries": ["Kroger", "Trader Joe's", "Aldi", "Whole Foods"],
    "Gas": ["Shell", "BP", "Marathon"],
    "Dining": ["Chipotle", "Local Diner", "Sushi House", "Pizza Place", "Coffee Corner"],
    "Entertainment": ["AMC Theaters", "Bowling Alley", "Arcade Bar"],
    "Shopping": ["Target", "Amazon", "Best Buy", "Nike"],
    "Travel": ["Delta Airlines", "Marriott", "Uber"],
}

# (min, max) typical single-transaction amount per category
AMOUNT_RANGES = {
    "Groceries": (25, 90),
    "Gas": (30, 70),
    "Dining": (10, 60),
    "Entertainment": (15, 80),
    "Shopping": (20, 200),
    "Travel": (100, 600),
}

# how many one-off transactions to generate per category, per month (base range)
TRANSACTION_COUNTS = {
    "Groceries": (6, 10),
    "Gas": (3, 5),
    "Dining": (8, 14),
    "Entertainment": (1, 3),
    "Shopping": (2, 5),
    "Travel": (0, 1),
}

MONTHS_TO_GENERATE = 6
TODAY = date(2026, 7, 21)


def month_add(base_year: int, base_month: int, offset: int) -> tuple[int, int]:
    """Shift (year, month) by `offset` months (can be negative)."""
    total = base_month - 1 + offset
    year = base_year + total // 12
    month = total % 12 + 1
    return year, month


def random_day(year: int, month: int) -> int:
    days_in_month = 28 if month == 2 else 30 if month in (4, 6, 9, 11) else 31
    return random.randint(1, days_in_month)


# ---------------------------------------------------------------------------
# 2. Per-month generation
# ---------------------------------------------------------------------------

def generate_month(year: int, month: int, next_id: int, month_index: int) -> tuple[list[dict], int]:
    """Generate all transactions for one month. Returns (transactions, next_id)."""
    transactions = []

    # --- fixed bills (rent, utilities) ---
    for bill in FIXED_BILLS:
        transactions.append({
            "id": next_id,
            "title": bill["name"],
            "amount": bill["amount"],
            "date": date(year, month, min(bill["day"], 28)).isoformat(),
            "merchant": bill["name"],
            "category": bill["category"],
            "elasticity": CATEGORIES[bill["category"]],
            "isAnomaly": False,
            "isRecurring": True,
            "rawBatchS3Key": "",
        })
        next_id += 1

    # --- recurring subscriptions, with price creep every 3 months ---
    for sub in RECURRING_SUBSCRIPTIONS:
        creep_steps = month_index // 3  # bumps price every 3 months
        price = round(sub["start_price"] + creep_steps * 2.00, 2)
        transactions.append({
            "id": next_id,
            "title": sub["name"],
            "amount": price,
            "date": date(year, month, min(sub["day"], 28)).isoformat(),
            "merchant": sub["name"],
            "category": sub["category"],
            "elasticity": CATEGORIES[sub["category"]],
            "isAnomaly": False,
            "isRecurring": True,
            "rawBatchS3Key": "",
        })
        next_id += 1

    # --- one-off elastic/inelastic transactions ---
    for category, (low, high) in AMOUNT_RANGES.items():
        count_low, count_high = TRANSACTION_COUNTS[category]
        count = random.randint(count_low, count_high)

        # Dining trend injection: ramps up over the last 3 months to give
        # the Week 3 trend detector (3 consecutive rising months) real signal
        if category == "Dining" and month_index >= MONTHS_TO_GENERATE - 3:
            trend_step = month_index - (MONTHS_TO_GENERATE - 3) + 1
            count += trend_step * 2  # more dining trips each of the last 3 months

        for _ in range(count):
            amount = round(random.uniform(low, high), 2)
            if category == "Dining" and month_index >= MONTHS_TO_GENERATE - 3:
                amount = round(amount * (1 + 0.1 * (month_index - (MONTHS_TO_GENERATE - 3) + 1)), 2)

            merchant = random.choice(MERCHANTS_BY_CATEGORY[category])
            transactions.append({
                "id": next_id,
                "title": f"{category} purchase",
                "amount": amount,
                "date": date(year, month, random_day(year, month)).isoformat(),
                "merchant": merchant,
                "category": category,
                "elasticity": CATEGORIES[category],
                "isAnomaly": False,
                "isRecurring": False,
                "rawBatchS3Key": "",
            })
            next_id += 1

    return transactions, next_id


# ---------------------------------------------------------------------------
# 3. Anomaly injection — deliberate outliers with ground-truth labels
# ---------------------------------------------------------------------------

ANOMALY_TEMPLATES = [
    {"title": "Electronics purchase", "merchant": "Best Buy", "category": "Shopping", "amount": 2400.00},
    {"title": "Emergency travel", "merchant": "Delta Airlines", "category": "Travel", "amount": 890.00},
    {"title": "Surprise dinner tab", "merchant": "Sushi House", "category": "Dining", "amount": 210.00},
]


def inject_anomaly(transactions: list[dict], next_id: int, year: int, month: int) -> tuple[list[dict], int]:
    """Insert one deliberate outlier transaction for this month."""
    template = random.choice(ANOMALY_TEMPLATES)
    transactions.append({
        "id": next_id,
        "title": template["title"],
        "amount": template["amount"],
        "date": date(year, month, random_day(year, month)).isoformat(),
        "merchant": template["merchant"],
        "category": template["category"],
        "elasticity": CATEGORIES[template["category"]],
        "isAnomaly": True,
        "isRecurring": False,
        "rawBatchS3Key": "",
    })
    return transactions, next_id + 1


# ---------------------------------------------------------------------------
# 4. Main — generate all months and write one JSON batch file per month
# ---------------------------------------------------------------------------

def main():
    output_dir = Path(__file__).parent / "data"
    output_dir.mkdir(exist_ok=True)

    next_id = 1
    start_year, start_month = month_add(TODAY.year, TODAY.month, -(MONTHS_TO_GENERATE - 1))

    for month_index in range(MONTHS_TO_GENERATE):
        year, month = month_add(start_year, start_month, month_index)

        transactions, next_id = generate_month(year, month, next_id, month_index)

        # every month gets exactly one deliberate anomaly for MVP 1 ground truth
        transactions, next_id = inject_anomaly(transactions, next_id, year, month)

        transactions.sort(key=lambda t: t["date"])

        filename = output_dir / f"transactions_{year}_{month:02d}.json"
        with open(filename, "w") as f:
            json.dump(transactions, f, indent=2)

        print(f"Wrote {len(transactions)} transactions to {filename}")

    print(f"\nDone. Generated {MONTHS_TO_GENERATE} months of data, {next_id - 1} transactions total.")


if __name__ == "__main__":
    main()