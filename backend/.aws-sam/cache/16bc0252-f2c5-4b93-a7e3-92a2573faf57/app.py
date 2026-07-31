"""
Login Lambda — Personal Finance Dashboard (MVP 1)

Single-user JWT auth. No registration, no user table — credentials live
in environment variables (set from SAM template parameters at deploy time,
never committed to the repo).

Expects POST body: {"username": "...", "password": "..."}
Returns 200 {"token": "..."} on success, 401 on bad credentials,
400 on malformed request.
"""

import json
import os
import time
import traceback
import bcrypt
import jwt

LOGIN_USERNAME = os.environ["LOGIN_USERNAME"]
LOGIN_PASSWORD_HASH = os.environ["LOGIN_PASSWORD_HASH"]  # bcrypt hash, not plaintext
JWT_SECRET = os.environ["JWT_SECRET"]
TOKEN_EXPIRY_HOURS = 24


def lambda_handler(event, context):
    try:
        try:
            body = json.loads(event.get("body") or "{}")
        except json.JSONDecodeError:
            return _response(400, {"error": "Malformed JSON body"})

        username = body.get("username")
        password = body.get("password")

        if not username or not password:
            return _response(400, {"error": "username and password are required"})

        if username != LOGIN_USERNAME:
            return _response(401, {"error": "Invalid credentials"})

        password_bytes = password.encode("utf-8")
        stored_hash_bytes = LOGIN_PASSWORD_HASH.encode("utf-8")

        if not bcrypt.checkpw(password_bytes, stored_hash_bytes):
            return _response(401, {"error": "Invalid credentials"})

        now = int(time.time())
        payload = {
            "sub": username,
            "iat": now,
            "exp": now + TOKEN_EXPIRY_HOURS * 3600,
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

        return _response(200, {"token": token})

    except Exception:
        print(traceback.format_exc())
        return _response(500, {"error": "Internal error"})


def _response(status_code: int, body: dict):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
    },
        "body": json.dumps(body),
    }