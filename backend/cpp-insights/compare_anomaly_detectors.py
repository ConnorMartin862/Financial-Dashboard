#!/usr/bin/env python3
"""
compare_anomaly_detectors.py

On-demand comparison between the two detect_anomalies implementations:

  - insights_module        (insights.cpp)       — JSON string in/out
  - insights_numpy_module   (insights_numpy.cpp) — numpy buffers in/out

Both must already be built (see build instructions at the bottom of this
file, or the project README) and importable from wherever you run this.

Usage:
    python compare_anomaly_detectors.py --n 500000
    python compare_anomaly_detectors.py --n 100000 --trials 10
    python compare_anomaly_detectors.py --sizes 1000 10000 100000 1000000
"""

import argparse
import json
import statistics
import sys
import time

sys.path.insert(0, ".")  # so bench/ siblings are importable regardless of cwd

from generate_bench_data import generate
from pure_python_reference import detect_anomalies as py_detect_anomalies

try:
    import insights_module
except ImportError:
    insights_module = None

try:
    import insights_numpy_module
except ImportError:
    insights_numpy_module = None

import numpy as np


def time_it(fn, trials):
    samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def verify_correctness(n, cat_to_code):
    """Confirms all available implementations agree before timing anything.
    A benchmark comparing implementations that disagree on the answer is
    not a benchmark — it's a bug waiting to be reported as a speedup."""
    data = generate(n)
    expected = sorted(a["transactionId"] for a in py_detect_anomalies(data)["anomalies"])

    ok = True

    if insights_module is not None:
        payload = json.dumps(data)
        json_result = json.loads(insights_module.detect_anomalies(payload))
        json_ids = sorted(a["transactionId"] for a in json_result["anomalies"])
        if json_ids != expected:
            print(f"MISMATCH (insights_module / JSON version): "
                  f"expected {len(expected)} anomalies, got {len(json_ids)}")
            ok = False

    if insights_numpy_module is not None:
        amounts = np.array([t["amount"] for t in data], dtype=np.float64)
        codes = np.array([cat_to_code[t["category"]] for t in data], dtype=np.int32)
        result = insights_numpy_module.detect_anomalies(amounts, codes)
        mask = result["is_anomaly"]
        numpy_ids = sorted(data[i]["id"] for i in range(len(data)) if mask[i])
        if numpy_ids != expected:
            print(f"MISMATCH (insights_numpy_module): "
                  f"expected {len(expected)} anomalies, got {len(numpy_ids)}")
            ok = False

    if ok:
        print(f"Verified: all available implementations agree on {len(expected)} "
              f"anomalies at N={n}.\n")
    return ok


def run_comparison(sizes, trials):
    header = f"{'N':>10} | {'Pure Python':>12}"
    if insights_module is not None:
        header += f" | {'JSON C++':>10}"
    if insights_numpy_module is not None:
        header += f" | {'Numpy C++':>10} | {'Speedup':>9}"
    print(header)
    print("-" * len(header))

    for n in sizes:
        data = generate(n)
        categories = sorted(set(t["category"] for t in data))
        cat_to_code = {c: i for i, c in enumerate(categories)}

        py_t = time_it(lambda: py_detect_anomalies(data), trials)
        row = f"{n:>10} | {py_t:>12.4f}"

        if insights_module is not None:
            payload = json.dumps(data)
            json_t = time_it(lambda: insights_module.detect_anomalies(payload), trials)
            row += f" | {json_t:>10.4f}"

        if insights_numpy_module is not None:
            amounts = np.array([t["amount"] for t in data], dtype=np.float64)
            codes = np.array([cat_to_code[t["category"]] for t in data], dtype=np.int32)
            numpy_t = time_it(lambda: insights_numpy_module.detect_anomalies(amounts, codes), trials)
            speedup = py_t / numpy_t if numpy_t > 0 else float("inf")
            row += f" | {numpy_t:>10.4f} | {speedup:>8.2f}x"

        print(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=None,
                         help="single size to test (default: use --sizes list)")
    parser.add_argument("--sizes", type=int, nargs="+",
                         default=[1_000, 10_000, 100_000, 500_000, 1_000_000],
                         help="sizes to test if --n not given")
    parser.add_argument("--trials", type=int, default=5,
                         help="timing trials per size (median is reported)")
    args = parser.parse_args()

    sizes = [args.n] if args.n else args.sizes

    if insights_module is None and insights_numpy_module is None:
        print("Neither insights_module nor insights_numpy_module is importable.")
        print("Build them first (see comment at the bottom of insights_numpy.cpp / project README).")
        sys.exit(1)

    categories_check = sorted({"Rent", "Utilities", "Groceries", "Gas", "Dining",
                                "Entertainment", "Shopping", "Subscriptions", "Travel"})
    cat_to_code = {c: i for i, c in enumerate(categories_check)}

    if not verify_correctness(sizes[0], cat_to_code):
        print("Fix the mismatch above before trusting any timing numbers.")
        sys.exit(1)

    run_comparison(sizes, args.trials)


if __name__ == "__main__":
    main()