import base64
import binascii
import hashlib
import json
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

_ddb = boto3.resource("dynamodb")
events = _ddb.Table(os.environ["EVENTS_TABLE"])
producers = _ddb.Table(os.environ["PRODUCERS_TABLE"])

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
DELIVERY_FIELDS = ("status", "attempts", "last_status_code", "last_error", "updated_at")


def _json_default(value):
    # DynamoDB returns numbers as Decimal; json can't encode those by itself.
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _resp(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, default=_json_default)}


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


def _list_events(event, producer_id):
    params = event.get("queryStringParameters") or {}

    try:
        limit = int(params.get("limit", DEFAULT_LIMIT))
    except ValueError:
        return _resp(400, {"error": "limit must be an integer"})
    if limit < 1:
        return _resp(400, {"error": "limit must be at least 1"})
    limit = min(limit, MAX_LIMIT)

    query = {
        "IndexName": "by_producer",
        "KeyConditionExpression": Key("producer_id").eq(producer_id),
        "ScanIndexForward": False,  # newest first
        "Limit": limit,
    }
    if params.get("next"):
        try:
            start_key = json.loads(base64.urlsafe_b64decode(params["next"]))
        except (binascii.Error, ValueError):
            return _resp(400, {"error": "invalid next token"})
        # The token comes from the client: only allow paging through the caller's own events.
        if not isinstance(start_key, dict) or start_key.get("producer_id") != producer_id:
            return _resp(400, {"error": "invalid next token"})
        query["ExclusiveStartKey"] = start_key

    result = events.query(**query)
    items = [{k: item.get(k) for k in ("event_id", "event_type", "status", "received_at")}
             for item in result.get("Items", [])]

    last_key = result.get("LastEvaluatedKey")
    next_token = (base64.urlsafe_b64encode(json.dumps(last_key, default=_json_default).encode()).decode()
                  if last_key else None)
    return _resp(200, {"events": items, "next": next_token})


def _get_event(event, producer_id):
    event_id = (event.get("pathParameters") or {}).get("event_id")
    item = events.get_item(Key={"event_id": event_id}).get("Item") if event_id else None
    # Same 404 for "missing" and "someone else's": never reveal that another producer's event exists.
    if not item or item.get("producer_id") != producer_id:
        return _resp(404, {"error": "event not found"})

    deliveries = {
        endpoint_id: {field: d.get(field) for field in DELIVERY_FIELDS}
        for endpoint_id, d in (item.get("deliveries") or {}).items()
    }
    return _resp(200, {
        "event_id": item["event_id"],
        "event_type": item.get("event_type"),
        "status": item.get("status"),
        "received_at": item.get("received_at"),
        "deliveries": deliveries,
    })


def handler(event, context):
    producer_id = _authenticate(event)
    if producer_id is None:
        return _resp(401, {"error": "missing or invalid API key"})

    route = event.get("routeKey")
    if route == "GET /events":
        return _list_events(event, producer_id)
    if route == "GET /events/{event_id}":
        return _get_event(event, producer_id)
    return _resp(404, {"error": "route not found"})
