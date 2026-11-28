"""Placeholder - real implementation comes later.

Notes for the implementation:
- Request: POST /producers {"name": "PayKu"}. The name must match
  ^[A-Za-z0-9 ._-]{1,64}$.
- The server generates producer_id (e.g. "prd_" + uuid4().hex). It is never
  client-chosen, so there are no uniqueness races.
- The server generates the API key with secrets.token_hex(32) and stores only
  its SHA-256 hash, using a conditional put with
  attribute_not_exists(api_key_hash).
- The key is returned exactly once, with status 201.
- Never log the key.
"""
import json


def handler(event, context):
    return {"statusCode": 201, "body": json.dumps({"producer_id": None, "api_key": None})}
