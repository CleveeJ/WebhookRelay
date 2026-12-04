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
import json


def handler(event, context):
    return {"statusCode": 201, "body": json.dumps({"producer_id": None, "api_key": None})}
