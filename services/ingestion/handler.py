"""
Ingestion Lambda — POST /webhooks (API Gateway HTTP API, payload v2.0).

PLACEHOLDER: the real logic must work like this:

1. Authenticate the producer
   - Read header "x-api-key" (HTTP API lowercases header names). Missing -> 401.
   - key_hash = sha256(api_key).hexdigest()
   - GetItem PRODUCERS_TABLE {api_key_hash: key_hash}. Not found or active == False -> 401.
   - Never log the raw key.

2. Validate the body
   - If event["isBase64Encoded"], base64-decode event["body"] first.
   - Must be a JSON object: {"event_type": str (required), "payload": object (required)}.
   - Bad JSON or missing fields -> 400 {"error": "..."}.

3. Build the event_id (idempotency)
   - With header "idempotency-key": event_id = "evt_" + sha256(producer_id + ":" + key)[:32]
     (deterministic and scoped per producer, so a retry from the producer maps to the same event).
   - Without it: event_id = "evt_" + uuid4().hex.

4. Load the destinations
   - Query ENDPOINTS_TABLE where producer_id = X, keeping only items with active == True.
   - None -> 422 {"error": "no active endpoints registered"}.

5. Store the event
   - PutItem EVENTS_TABLE with ConditionExpression "attribute_not_exists(event_id)":
     {event_id, producer_id, event_type, payload (JSON string), status: "PENDING",
      received_at (ISO-8601 UTC; it is the sort key of GSI by_producer),
      deliveries: {endpoint_id: {status: "PENDING", attempts: 0}},
      expires_at: now + 7 days (epoch seconds, DynamoDB TTL)}
   - ConditionalCheckFailedException means a duplicate:
       * if the stored status is still "PENDING" (the earlier enqueue failed) -> continue to step 6
       * otherwise return 200 {"event_id": ..., "duplicate": true} without enqueuing again.

6. Enqueue
   - Send one SQS message per endpoint to QUEUE_URL (send_message_batch, max 10 per call):
     body = {"event_id", "endpoint_id", "url"}.
   - On success, UpdateItem status = "QUEUED".
   - If SQS fails -> 500 and leave status PENDING so the producer can retry with the same idempotency-key.

7. Return 202 {"event_id": ..., "status": "QUEUED", "endpoints": n}.

Env: EVENTS_TABLE, PRODUCERS_TABLE, ENDPOINTS_TABLE, QUEUE_URL.
Response shape (all API handlers): {"statusCode": int, "headers": {"content-type": "application/json"}, "body": json.dumps(...)}.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"statusCode": 200, "body": json.dumps({"ok": True})}
