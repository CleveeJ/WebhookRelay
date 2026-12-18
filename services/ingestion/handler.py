import base64
import binascii
import hashlib
import json
import os
import time
import uuid
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

_ddb = boto3.resource("dynamodb")
events = _ddb.Table(os.environ["EVENTS_TABLE"])
producers = _ddb.Table(os.environ["PRODUCERS_TABLE"])
endpoints = _ddb.Table(os.environ["ENDPOINTS_TABLE"])
sqs = boto3.client("sqs")
QUEUE_URL = os.environ["QUEUE_URL"]

EVENT_TTL_SECONDS = 7 * 24 * 3600
SQS_BATCH_SIZE = 10  # send_message_batch maximum


def _resp(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _authenticate(event):
    """producer_id of the caller, or None. Never log the raw key."""
    api_key = (event.get("headers") or {}).get("x-api-key")
    if not api_key:
        return None
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    item = producers.get_item(Key={"api_key_hash": key_hash}).get("Item")
    if not item or not item.get("active", False):
        return None
    return item["producer_id"]


def _parse_body(event):
    """(event_type, payload) or an error message."""
    raw = event.get("body") or ""
    try:
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        body = json.loads(raw)
    except (binascii.Error, ValueError):
        return None, None, "body must be valid JSON"
    if not isinstance(body, dict):
        return None, None, "body must be a JSON object"
    event_type, payload = body.get("event_type"), body.get("payload")
    if not isinstance(event_type, str) or not event_type.strip():
        return None, None, "event_type is required (string)"
    if not isinstance(payload, dict):
        return None, None, "payload is required (object)"
    return event_type, payload, None


def _event_id(event, producer_id):
    """Deterministic per producer when the caller sends an idempotency-key, random otherwise."""
    idem_key = (event.get("headers") or {}).get("idempotency-key")
    if idem_key:
        return "evt_" + hashlib.sha256(f"{producer_id}:{idem_key}".encode()).hexdigest()[:32]
    return "evt_" + uuid.uuid4().hex


def _active_endpoints(producer_id):
    items, kwargs = [], {"KeyConditionExpression": Key("producer_id").eq(producer_id)}
    while True:
        result = endpoints.query(**kwargs)
        items += [i for i in result.get("Items", []) if i.get("active")]
        if "LastEvaluatedKey" not in result:
            return items
        kwargs["ExclusiveStartKey"] = result["LastEvaluatedKey"]


def _store_event(event_id, producer_id, event_type, payload, targets):
    """True if stored now, False if an event with this id already exists."""
    try:
        events.put_item(
            Item={
                "event_id": event_id,
                "producer_id": producer_id,
                "event_type": event_type,
                "payload": json.dumps(payload),
                "status": "PENDING",
                "received_at": datetime.now(timezone.utc).isoformat(),
                "deliveries": {ep["endpoint_id"]: {"status": "PENDING", "attempts": 0} for ep in targets},
                "expires_at": int(time.time()) + EVENT_TTL_SECONDS,
            },
            ConditionExpression="attribute_not_exists(event_id)",
        )
        return True
    except events.meta.client.exceptions.ConditionalCheckFailedException:
        return False


def _enqueue(event_id, targets):
    """One SQS message per endpoint. True if every message was accepted."""
    for start in range(0, len(targets), SQS_BATCH_SIZE):
        batch = targets[start:start + SQS_BATCH_SIZE]
        result = sqs.send_message_batch(QueueUrl=QUEUE_URL, Entries=[
            {"Id": str(i), "MessageBody": json.dumps(
                {"event_id": event_id, "endpoint_id": ep["endpoint_id"], "url": ep["url"]})}
            for i, ep in enumerate(batch)
        ])
        if result.get("Failed"):
            return False
    return True


def handler(event, context):
    producer_id = _authenticate(event)
    if producer_id is None:
        return _resp(401, {"error": "missing or invalid API key"})

    event_type, payload, error = _parse_body(event)
    if error:
        return _resp(400, {"error": error})

    event_id = _event_id(event, producer_id)

    targets = _active_endpoints(producer_id)
    if not targets:
        return _resp(422, {"error": "no active endpoints registered"})

    if not _store_event(event_id, producer_id, event_type, payload, targets):
        stored = events.get_item(Key={"event_id": event_id}).get("Item") or {}
        if stored.get("status") != "PENDING":
            return _resp(200, {"event_id": event_id, "duplicate": True})
        # The earlier request stored the event but failed to enqueue: retry for the same
        # endpoints it recorded (an endpoint deleted since then is skipped).
        recorded = stored.get("deliveries") or {}
        targets = [ep for ep in targets if ep["endpoint_id"] in recorded]

    try:
        ok = _enqueue(event_id, targets)
    except Exception as exc:  # any SQS error: keep PENDING so the producer can retry
        print(json.dumps({"msg": "enqueue failed", "event_id": event_id, "error": type(exc).__name__}))
        ok = False
    if not ok:
        return _resp(500, {"error": "could not queue the event, retry with the same idempotency-key"})

    events.update_item(
        Key={"event_id": event_id},
        UpdateExpression="SET #s = :queued",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":queued": "QUEUED"},
    )
    # Never log the payload (it may contain customer data).
    print(json.dumps({"msg": "event queued", "event_id": event_id, "producer_id": producer_id,
                      "endpoints": len(targets)}))
    return _resp(202, {"event_id": event_id, "status": "QUEUED", "endpoints": len(targets)})
