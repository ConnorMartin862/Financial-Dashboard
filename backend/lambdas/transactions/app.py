"""
Transactions Lambda — Personal Finance Dashboard (MVP 1)

Returns individual transaction records, filtered by category or merchant.
Powers drill-down views: clicking a category in the Overview chart, or a
subscription in the Insights panel, calls this to fetch the actual
transactions behind that aggregate.

Requires a valid JWT in the Authorization header: Authorization: Bearer <token>
Requires exactly one query parameter: ?category=X or ?merchant=X
(not both, not neither — this endpoint is for filtered drill-down, not a
full-table dump).

GET /transactions?category=Dining
GET /transactions?merchant=StreamPlus
"""

import json
import os
import traceback
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key, Attr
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

        params = event.get("queryStringParameters") or {}
        category = params.get("category")
        merchant = params.get("merchant")

        if bool(category) == bool(merchant):
            # True == True (both given) or False == False (neither given) —
            # either way, that's not a valid single-filter request.
            return _response(400, {
                "error": "Provide exactly one query parameter: category or merchant"
            })

        if category:
            transactions = _query_by_category(category)
        else:
            transactions = _scan_by_merchant(merchant)

        transactions_clean = json.loads(
            json.dumps(transactions, default=_decimal_default)
        )

        return _response(200, {
            "transactions": transactions_clean,
            "count": len(transactions_clean),
        })

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


def _query_by_category(category: str):
    """Fast, indexed query using the category-index GSI."""
    items = []
    response = table.query(
        IndexName="category-index",
        KeyConditionExpression=Key("category").eq(category),
    )
    items.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:
        response = table.query(
            IndexName="category-index",
            KeyConditionExpression=Key("category").eq(category),
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        items.extend(response.get("Items", []))

    return items


def _scan_by_merchant(merchant: str):
    """No index on merchant, so this scans the whole table with a filter —
    same tradeoff already accepted for the summary endpoint's date-range
    queries. Fine at MVP 1 scale."""
    items = []
    response = table.scan(FilterExpression=Attr("merchant").eq(merchant))
    items.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:
        response = table.scan(
            FilterExpression=Attr("merchant").eq(merchant),
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        items.extend(response.get("Items", []))

    return items


def _decimal_default(obj):
    if isinstance(obj, Decimal):
        if obj == obj.to_integral_value():
            return int(obj)
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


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