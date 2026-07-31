"""
Summary Lambda — Personal Finance Dashboard (MVP 1)

Powers the Overview and Trends screens: last-30-days vs. prior-30-days,
month-by-month breakdown, category breakdown, and fixed vs. flexible
(elasticity) spend split.

Requires a valid JWT in the Authorization header: Authorization: Bearer <token>

Note: expense-only for MVP 1 — the synthetic data generator doesn't produce
income transactions, so there's no income vs. expense comparison here yet.

Returns 200 with a single JSON payload covering all of the above.
"""

import json
import os
import traceback
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import boto3
import jwt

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

        if not transactions:
            return _response(200, {
                "last30Days": {"total": 0, "count": 0},
                "prior30Days": {"total": 0, "count": 0},
                "percentChange": None,
                "monthly": [],
                "categoryBreakdown": [],
                "elasticityBreakdown": {"fixed": 0, "flexible": 0},
            })

        today = date.today()
        last_30_start = today - timedelta(days=30)
        prior_30_start = today - timedelta(days=60)

        last_30_total = 0.0
        last_30_count = 0
        prior_30_total = 0.0
        prior_30_count = 0

        monthly = defaultdict(lambda: {"total": 0.0, "count": 0})
        category_totals = defaultdict(float)
        elasticity_totals = {"fixed": 0.0, "flexible": 0.0}

        for txn in transactions:
            amount = float(txn["amount"])
            txn_date = date.fromisoformat(txn["date"])
            month_key = txn_date.strftime("%Y-%m")

            monthly[month_key]["total"] += amount
            monthly[month_key]["count"] += 1

            category_totals[txn["category"]] += amount

            elasticity_key = "fixed" if txn.get("elasticity") == "inelastic" else "flexible"
            elasticity_totals[elasticity_key] += amount

            if last_30_start <= txn_date <= today:
                last_30_total += amount
                last_30_count += 1
            elif prior_30_start <= txn_date < last_30_start:
                prior_30_total += amount
                prior_30_count += 1

        percent_change = None
        if prior_30_total > 0:
            percent_change = round(((last_30_total - prior_30_total) / prior_30_total) * 100, 1)

        monthly_list = [
            {"month": month, "total": round(data["total"], 2), "count": data["count"]}
            for month, data in sorted(monthly.items())
        ]
        for i in range(1, len(monthly_list)):
            prev_total = monthly_list[i - 1]["total"]
            curr_total = monthly_list[i]["total"]
            monthly_list[i]["deltaFromPrior"] = (
                round(((curr_total - prev_total) / prev_total) * 100, 1) if prev_total > 0 else None
            )
        if monthly_list:
            monthly_list[0]["deltaFromPrior"] = None

        category_breakdown = [
            {"category": cat, "total": round(total, 2)}
            for cat, total in sorted(category_totals.items(), key=lambda x: -x[1])
        ]

        return _response(200, {
            "last30Days": {"total": round(last_30_total, 2), "count": last_30_count},
            "prior30Days": {"total": round(prior_30_total, 2), "count": prior_30_count},
            "percentChange": percent_change,
            "monthly": monthly_list,
            "categoryBreakdown": category_breakdown,
            "elasticityBreakdown": {
                "fixed": round(elasticity_totals["fixed"], 2),
                "flexible": round(elasticity_totals["flexible"], 2),
            },
        })

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


def _scan_all_transactions():
    """Scan the whole table, paginating past DynamoDB's 1MB-per-page limit
    if needed. Fine at MVP 1 scale (a few hundred items)."""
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