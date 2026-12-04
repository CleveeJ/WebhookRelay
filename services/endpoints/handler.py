"""
Endpoints Lambda — producer self-service for destinations.
Routes: POST /endpoints, GET /endpoints, DELETE /endpoints/{endpoint_id}.

PLACEHOLDER: the real logic must work like this:

1. Authenticate like ingestion (x-api-key -> sha256 -> PRODUCERS_TABLE). Fail -> 401.
   Every operation is scoped to that producer_id; a producer can never see or touch another's endpoints.

2. Branch on event["routeKey"]:

   "POST /endpoints"   body {"url": str}
   - SSRF validation (reject -> 400 with the reason):
       * parse with urllib.parse; scheme must be "https"; hostname required; no user:pass@
       * len(url) <= 2048
       * resolve with socket.getaddrinfo; EVERY IP must be ipaddress.ip_address(ip).is_global
         (blocks 127.0.0.0/8, 10/8, 172.16/12, 192.168/16, 169.254.169.254 metadata, ::1, ...)
   - endpoint_id = "ep_" + uuid4().hex
   - PutItem ENDPOINTS_TABLE {producer_id, endpoint_id, url, active: True, created_at}
   - 201 {endpoint_id, url, active}

   "GET /endpoints"
   - Query ENDPOINTS_TABLE where producer_id = X
   - 200 {"endpoints": [{endpoint_id, url, active, created_at}]}

   "DELETE /endpoints/{endpoint_id}"
   - DeleteItem {producer_id, endpoint_id} with ConditionExpression "attribute_exists(endpoint_id)"
   - ConditionalCheckFailedException -> 404; success -> 204 (empty body)
   - Messages already in the queue still carry the url, so deliveries already in flight finish normally.

Env: PRODUCERS_TABLE, ENDPOINTS_TABLE.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"statusCode": 200, "body": json.dumps({"endpoints": []})}
