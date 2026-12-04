"""
Delivery Lambda — triggered by the SQS event source mapping (batch size 1, ReportBatchItemFailures).

PLACEHOLDER: the real logic must work like this:

For each record in event["Records"] (catch every exception per record and never raise
from handler(): a raise would fail the whole batch):

1. Parse record["body"] -> {"event_id", "endpoint_id", "url"}.
   attempt = int(record["attributes"]["ApproximateReceiveCount"])   # 1..5

2. Load the event: GetItem EVENTS_TABLE {event_id}.
   - Missing (TTL-expired) -> treat as success and skip.
   - deliveries[endpoint_id].status == "DELIVERED" -> skip (SQS is at-least-once, so this is a duplicate).

3. SSRF re-check before each send (DNS may have changed since registration; this blocks DNS rebinding):
   - The scheme must be https.
   - Resolve the hostname; EVERY resolved IP must be ipaddress.ip_address(ip).is_global.
   - Fail -> mark FAILED_PERMANENT (no retry), count the record as handled.

4. POST the payload with urllib.request (no extra dependencies):
   - timeout = HTTP_TIMEOUT seconds (5; below the Lambda timeout of 10)
   - headers: Content-Type: application/json, X-Webhook-Event-Id, X-Webhook-Event-Type, X-Webhook-Attempt
   - Do NOT follow redirects (a redirect could point to an internal IP). Use a custom
     HTTPRedirectHandler that raises, and treat 3xx as a failure.

5. Classify the result and UpdateItem deliveries.<endpoint_id> = {status, attempts, last_status_code, last_error, updated_at}:
   - 2xx                                       -> "DELIVERED"
   - 4xx except 408/429                        -> "FAILED_PERMANENT" (the receiver rejected it; retrying won't help)
   - 5xx / 408 / 429 / timeout / conn error:
       attempt < 5   -> "RETRYING" and add {"itemIdentifier": record["messageId"]} to the failures
                        (SQS redelivers after the 60 s visibility timeout)
       attempt >= 5  -> "FAILED_PERMANENT" and still add it to the failures, so SQS moves it to the DLQ
                        (5 = var.max_receive_count; pass it as an env var if that changes)

6. Recompute the top-level event status from the deliveries map:
   all DELIVERED -> "DELIVERED"; any RETRYING/PENDING -> "RETRYING"; otherwise -> "FAILED_PERMANENT".

Return {"batchItemFailures": [...]}. An empty list means every record succeeded.
Never log the payload (it may contain customer data); log event_id, endpoint_id, attempt and status code.

Env: EVENTS_TABLE, HTTP_TIMEOUT.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"batchItemFailures": []}
