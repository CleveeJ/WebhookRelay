import json
import time

MAX_DELAY = 8  # seconds; stays under this Lambda's own 10 s timeout


def _resp(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def handler(event, context):
    headers = event.get("headers") or {}
    params = event.get("queryStringParameters") or {}
    event_id = headers.get("x-webhook-event-id")

    # Logged so a test can confirm the delivery in CloudWatch Logs. This is a test-only receiver.
    print(json.dumps({
        "x-webhook-event-id": event_id,
        "x-webhook-event-type": headers.get("x-webhook-event-type"),
        "x-webhook-attempt": headers.get("x-webhook-attempt"),
        "x-webhook-signature": headers.get("x-webhook-signature"),
        "body": event.get("body"),
    }))

    # Optional switches to simulate failures, e.g. .../mock-receiver?status=500 or ?delay=7
    try:
        status = int(params.get("status", 200))
        delay = float(params.get("delay", 0))
    except ValueError:
        return _resp(400, {"error": "status and delay must be numbers"})
    if not 200 <= status <= 599:
        return _resp(400, {"error": "status must be between 200 and 599"})

    if delay > 0:
        time.sleep(min(delay, MAX_DELAY))

    if status != 200:
        return _resp(status, {"received": True, "event_id": event_id, "simulated_status": status})
    return _resp(200, {"received": True, "event_id": event_id})
