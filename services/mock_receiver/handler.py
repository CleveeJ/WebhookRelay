"""
Mock receiver Lambda — POST /mock-receiver. A fake "shop" destination for testing.

PLACEHOLDER: the real logic must work like this:

1. Log the headers we care about (x-webhook-event-id, x-webhook-event-type, x-webhook-attempt)
   and the body, so the test can check delivery in CloudWatch Logs.
2. Optional query-string switches to simulate failures (they become part of the registered URL):
     ?status=500  -> respond with that status code (500 tests retry -> DLQ; 400 tests FAILED_PERMANENT)
     ?delay=7     -> time.sleep(7) before replying, longer than HTTP_TIMEOUT=5, to test a delivery timeout
                     (cap the delay at 8 s so it stays under this Lambda's own 10 s timeout)
   Example: register ".../mock-receiver?status=500" as an endpoint to watch retries end in the DLQ.
3. Default: 200 {"received": true, "event_id": <x-webhook-event-id>}.

Env: none.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"statusCode": 200, "body": json.dumps({"ok": True})}
