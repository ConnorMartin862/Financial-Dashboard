"""
pure_python_reference.py

A pure-Python port of the C++ detect_anomalies() logic in insights.cpp,
matching it line-for-line (same median calc, same MAD calc, same
z_score formula and threshold) so the benchmark is apples-to-apples.

If this doesn't match your C++ output on the same input, the benchmark
numbers aren't trustworthy — so run `verify_correctness()` in
benchmark.py before trusting any timing result.
"""

from collections import defaultdict


def _median(sorted_values):
    n = len(sorted_values)
    if n % 2 == 1:
        return sorted_values[n // 2]
    return (sorted_values[n // 2] + sorted_values[n // 2 - 1]) / 2.0


def compute_category_stats(transactions):
    """Mirrors compute_category_stats() in insights.cpp exactly."""
    storage = defaultdict(list)
    for t in transactions:
        storage[t["category"]].append(t["amount"])

    stats = {}
    for category, values in storage.items():
        values_sorted = sorted(values)
        median = _median(values_sorted)

        distances = sorted(abs(v - median) for v in values_sorted)
        mad = _median(distances)

        stats[category] = {"median": median, "mad": mad}

    return stats


def detect_anomalies(transactions):
    """
    Pure-Python equivalent of the C++ detect_anomalies(). Takes a list of
    transaction dicts (not a JSON string) since this version never needs
    serialization — that's the whole point of the comparison.
    """
    stats = compute_category_stats(transactions)
    threshold = 3.5
    anomalies = []

    for t in transactions:
        cat_stats = stats.get(t["category"])
        if cat_stats is None or cat_stats["mad"] == 0:
            continue
        z_score = 0.6745 * (t["amount"] - cat_stats["median"]) / cat_stats["mad"]
        if z_score > threshold:
            anomalies.append({
                "transactionId": t["id"],
                "category": t["category"],
                "merchant": t["merchant"],
                "amount": t["amount"],
                "date": t["date"],
                "categoryMedian": cat_stats["median"],
                "categoryMad": cat_stats["mad"],
            })

    return {"anomalies": anomalies, "anomalyCount": len(anomalies)}