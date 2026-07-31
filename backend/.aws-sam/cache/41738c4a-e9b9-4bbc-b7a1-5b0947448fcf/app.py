"""
Insights Lambda — Personal Finance Dashboard (MVP 1)

Verifies JWT, scans all transactions from DynamoDB, converts DynamoDB's
Decimal number types back to plain int/float (Decimal isn't JSON-serializable
by default), then calls the compiled C++ insights_module.analyze() function
(available via the attached Lambda Layer) to run anomaly detection,
subscription price-creep detection, and category trend detection all at
once — returns one combined payload.

Requires a valid JWT in the Authorization header: Authorization: Bearer <token>
"""

import json
import os
import traceback
from decimal import Decimal

import boto3
import jwt

import insights_module  # provided by the attached Lambda Layer (/opt/python)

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
        # serialize natively — convert to int/float before handing the
        # JSON string to the C++ module.
        transactions_json = json.dumps(transactions, default=_decimal_default)

        result_json = insights_module.analyze(transactions_json)
        result = json.loads(result_json)

        return _response(200, result)

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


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