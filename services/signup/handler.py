"""
Signup Lambda — POST /producers (public, no auth: open self sign-up for the team).

PLACEHOLDER: the real logic must work like this:

1. Body {"name": str}; trim it, 1..64 chars, otherwise 400.
2. producer_id = "prd_" + uuid4().hex
   api_key     = "whr_" + secrets.token_hex(32)       # 256-bit random, server-generated
   key_hash    = hashlib.sha256(api_key.encode()).hexdigest()
3. PutItem PRODUCERS_TABLE {api_key_hash: key_hash, producer_id, name, active: True, created_at}
   with ConditionExpression "attribute_not_exists(api_key_hash)" (a collision is practically impossible,
   but the condition guarantees a key is never overwritten).
4. 201 {"producer_id", "name", "api_key", "note": "Store this key now; it is shown only once."}

Security:
- Store ONLY the hash; the plain key exists only in this single response.
- NEVER print/log the event, the body or the key (CloudWatch would leak it).
- No recovery: a lost key means signing up again (a new producer).

Env: PRODUCERS_TABLE.
"""
import base64
import hashlib
import json
import os
import secrets
import uuid
from datetime import datetime, timezone

import boto3

producers = boto3.resource("dynamodb").Table(os.environ["PRODUCERS_TABLE"])


def _resp(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _body(event):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    return json.loads(raw) if raw else {}


def handler(event, context):
    try:
        body = _body(event)
    except (ValueError, UnicodeDecodeError):
        return _resp(400, {"error": "body must be valid JSON"})

    name = body.get("name") if isinstance(body, dict) else None
    if not isinstance(name, str) or not (1 <= len(name.strip()) <= 64):
        return _resp(400, {"error": "name is required (1-64 characters)"})
    name = name.strip()

    producer_id = "prd_" + uuid.uuid4().hex
    api_key = "whr_" + secrets.token_hex(32)
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()

    try:
        producers.put_item(
            Item={
                "api_key_hash": key_hash,
                "producer_id": producer_id,
                "name": name,
                "active": True,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            ConditionExpression="attribute_not_exists(api_key_hash)",
        )
    except producers.meta.client.exceptions.ConditionalCheckFailedException:
        return _resp(500, {"error": "key collision, please retry"})

    print(json.dumps({"msg": "producer created", "producer_id": producer_id}))
    return _resp(201, {
        "producer_id": producer_id,
        "name": name,
        "api_key": api_key,
        "note": "Store this key now; it is shown only once.",
    })