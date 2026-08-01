"""
Insights Lambda — Personal Finance Dashboard (MVP 1)

Verifies JWT, scans all transactions from DynamoDB, converts DynamoDB's
Decimal number types back to plain int/float (Decimal isn't JSON-serializable
by default).

Anomaly detection runs through the numpy-buffer C++ path
(insights_numpy_module) — this crosses the Python<->C++ boundary once, as
contiguous arrays, instead of once per transaction, and benchmarked ~5-7x
faster than the original JSON-string path at scale (verified in
backend/scripts/bench/, correctness-checked against a pure-Python
reference before being trusted).

Subscription price-creep and category trend detection still run through
the original JSON-string path (insights_module) — they're string/date-keyed
rather than numeric-array-shaped, so the buffer approach doesn't apply
there without a larger redesign. Both code paths use the same underlying
median/MAD algorithm; only the anomaly detector's I/O boundary changed.

Requires a valid JWT in the Authorization header: Authorization: Bearer <token>
"""

import json
import os
import traceback
from decimal import Decimal

import boto3
import jwt
import numpy as np

import insights_module         # JSON path — subscription creep, category trends
import insights_numpy_module   # numpy path — anomaly detection

JWT_SECRET = os.environ["JWT_SECRET"]
TABLE_NAME = os.environ["TRANSACTIONS_TABLE"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


def lambda_handler(event, context):
    try:
        auth_error = _check_auth(event)
        if auth_error:
            return auth_error

        transactions = _scan_all_transactions()

        # DynamoDB returns all numbers as Decimal, which json.dumps can't
        # serialize natively — convert to int/float before using the data
        # in either code path below.
        transactions = json.loads(json.dumps(transactions, default=_decimal_default))

        anomaly_result = _detect_anomalies_numpy(transactions)

        # Subscription creep and category trends still go through the
        # original JSON-string module — unchanged from before.
        transactions_json = json.dumps(transactions)
        subscription_result = json.loads(insights_module.detect_subscription_creep(transactions_json))
        trend_result = json.loads(insights_module.detect_category_trends(transactions_json))

        result = {
            "anomalies": anomaly_result["anomalies"],
            "anomalyCount": anomaly_result["anomalyCount"],
            "subscriptions": subscription_result["subscriptions"],
            "subscriptionCount": subscription_result["subscriptionCount"],
            "trends": trend_result["trends"],
            "trendCount": trend_result["trendCount"],
        }

        return _response(200, result)

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


def _detect_anomalies_numpy(transactions):
    """Builds numpy arrays from the transaction list and runs anomaly
    detection through the buffer-based C++ path. Returns the same shape
    the JSON version did: {"anomalies": [...], "anomalyCount": N}, so
    nothing downstream (frontend, response contract) needs to change.

    Category is passed as a small integer code (mapped here, once) since
    the numpy path needs a fixed-width numeric buffer — strings would
    reintroduce the per-row Python object overhead this path exists to
    avoid. Empty input returns an empty result without touching numpy/C++,
    since an all-empty array has no meaningful category stats to compute.
    """
    if not transactions:
        return {"anomalies": [], "anomalyCount": 0}

    categories = sorted({t["category"] for t in transactions})
    cat_to_code = {c: i for i, c in enumerate(categories)}

    amounts = np.array([t["amount"] for t in transactions], dtype=np.float64)
    codes = np.array([cat_to_code[t["category"]] for t in transactions], dtype=np.int32)

    result = insights_numpy_module.detect_anomalies(amounts, codes)
    mask = result["is_anomaly"]
    medians = result["category_median"]
    mads = result["category_mad"]

    anomalies = []
    for i, t in enumerate(transactions):
        if mask[i]:
            anomalies.append({
                "transactionId": t["id"],
                "category": t["category"],
                "merchant": t["merchant"],
                "amount": t["amount"],
                "date": t["date"],
                "categoryMedian": float(medians[i]),
                "categoryMad": float(mads[i]),
            })

    return {"anomalies": anomalies, "anomalyCount": len(anomalies)}


def _decimal_default(obj):
    """json.dumps hook: convert Decimal to int if it's a whole number,
    otherwise float. Runs automatically whenever json.dumps hits a type
    it doesn't know how to serialize."""
    if isinstance(obj, Decimal):
        if obj == obj.to_integral_value():
            return int(obj)
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _scan_all_transactions():
    """Same pagination pattern as the summary Lambda — scan the whole
    table, following LastEvaluatedKey past DynamoDB's 1MB page limit
    if needed. Fine at MVP 1 scale."""
    items = []
    response = table.scan()
    items.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))

    return items


def _check_auth(event):
    headers = event.get("headers") or {}
    auth_header = headers.get("Authorization") or headers.get("authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return _response(401, {"error": "Missing or malformed Authorization header"})

    token = auth_header.split(" ", 1)[1]
    try:
        jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return _response(401, {"error": "Token expired"})
    except jwt.InvalidTokenError:
        return _response(401, {"error": "Invalid token"})

    return None


def _response(status_code: int, body: dict):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }