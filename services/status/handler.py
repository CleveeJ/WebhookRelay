"""
Status Lambda — GET /events and GET /events/{event_id}.

PLACEHOLDER: the real logic must work like this:

1. Authenticate exactly like ingestion (x-api-key -> sha256 -> PRODUCERS_TABLE). Fail -> 401.

2. Tell the routes apart with event["routeKey"]:

   "GET /events"
   - Query EVENTS_TABLE IndexName="by_producer", producer_id = X, ScanIndexForward=False (newest first).
   - Query string "limit": default 20, max 100.
   - Pagination: when LastEvaluatedKey is present, return it base64(JSON)-encoded as "next";
     the client sends it back as ?next=... (decode it into ExclusiveStartKey).
   - 200 {"events": [{event_id, event_type, status, received_at}], "next": str | null}

   "GET /events/{event_id}"
   - event_id = event["pathParameters"]["event_id"]
   - GetItem EVENTS_TABLE. Missing OR item.producer_id != caller -> 404
     (never reveal that another producer's event exists).
   - 200 {event_id, event_type, status, received_at, deliveries: {endpoint_id: {status, attempts,
     last_status_code, last_error, updated_at}}}

Env: EVENTS_TABLE, PRODUCERS_TABLE.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"statusCode": 200, "body": json.dumps({"events": []})}
