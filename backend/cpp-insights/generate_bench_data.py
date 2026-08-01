"""
generate_bench_data.py

Generates N synthetic transactions across a realistic category spread,
with a small consistent fraction of true anomalies injected, so both
implementations have real detection work to do (not just N no-ops).

This is separate from generate_synthetic_data.py (which produces
6 months of ingest-realistic batches) — this one exists purely to
produce arbitrary volumes (1K, 10K, 100K, 1M) for timing purposes.
"""

import random
from datetime import date, timedelta

random.seed(7)

CATEGORIES = ["Rent", "Utilities", "Groceries", "Gas", "Dining",
              "Entertainment", "Shopping", "Subscriptions", "Travel"]

AMOUNT_RANGES = {
    "Rent": (1200, 1600),
    "Utilities": (60, 150),
    "Groceries": (25, 90),
    "Gas": (30, 70),
    "Dining": (10, 60),
    "Entertainment": (15, 80),
    "Shopping": (20, 200),
    "Subscriptions": (5, 20),
    "Travel": (100, 600),
}

MERCHANTS = ["Kroger", "Shell", "Chipotle", "Amazon", "Delta Airlines",
             "Target", "Best Buy", "Local Diner", "StreamPlus"]

ANOMALY_RATE = 0.005  # 0.5% of transactions are true outliers


def generate(n, start_id=1):
    transactions = []
    base_date = date(2026, 1, 1)

    for i in range(n):
        category = random.choice(CATEGORIES)
        low, high = AMOUNT_RANGES[category]

        is_anomaly = random.random() < ANOMALY_RATE
        if is_anomaly:
            amount = round(high * random.uniform(6, 12), 2)  # far outside normal range
        else:
            amount = round(random.uniform(low, high), 2)

        transactions.append({
            "id": start_id + i,
            "title": f"{category} purchase",
            "amount": amount,
            "date": (base_date + timedelta(days=random.randint(0, 180))).isoformat(),
            "merchant": random.choice(MERCHANTS),
            "category": category,
            "elasticity": "elastic",
            "isAnomaly": is_anomaly,   # ground truth, not read by the algorithm
            "isRecurring": False,
            "rawBatchS3Key": "",
        })

    return transactions


if __name__ == "__main__":
    for n in (1_000, 10_000, 100_000):
        data = generate(n)
        true_anomalies = sum(1 for t in data if t["isAnomaly"])
        print(f"N={n}: generated {len(data)} transactions, {true_anomalies} true anomalies")