"""
Ingest Lambda — Personal Finance Dashboard (MVP 1)

Accepts a JSON array of transactions (one month's batch from the synthetic
data generator), uploads the raw array to S3, and writes each transaction
into DynamoDB, tagging every record with the S3 key it came from.

Requires a valid JWT (from the login endpoint) in the Authorization header:
    Authorization: Bearer <token>

Expects POST body: [ {transaction}, {transaction}, ... ]
Returns 200 {"message", "count", "rawBatchS3Key"} on success.
"""

import json
import os
import traceback
import uuid
from decimal import Decimal

import boto3
import jwt

JWT_SECRET = os.environ["JWT_SECRET"]
TABLE_NAME = os.environ["TRANSACTIONS_TABLE"]
BUCKET_NAME = os.environ["RAW_BUCKET"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
s3 = boto3.client("s3")


def _to_decimal(obj):
    """Recursively convert every float in a dict/list to Decimal,
    since DynamoDB's SDK rejects native Python floats outright."""
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_decimal(v) for v in obj]
    return obj


def lambda_handler(event, context):
    try:
        auth_error = _check_auth(event)
        if auth_error:
            return auth_error

        try:
            transactions = json.loads(event.get("body") or "[]")
        except json.JSONDecodeError:
            return _response(400, {"error": "Malformed JSON body"})

        if not isinstance(transactions, list) or not transactions:
            return _response(400, {"error": "Body must be a non-empty JSON array of transactions"})

        batch_key = f"raw/{uuid.uuid4()}.json"
        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=batch_key,
            Body=json.dumps(transactions),
            ContentType="application/json",
        )

        with table.batch_writer() as batch:
            for txn in transactions:
                item = _to_decimal(dict(txn))
                item["rawBatchS3Key"] = batch_key
                batch.put_item(Item=item)

        return _response(200, {
            "message": "Ingest successful",
            "count": len(transactions),
            "rawBatchS3Key": batch_key,
        })

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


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