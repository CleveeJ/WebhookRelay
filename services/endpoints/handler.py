"""
Endpoints Lambda — producer self-service for destinations.
Routes: POST /endpoints, GET /endpoints, DELETE /endpoints/{endpoint_id}.

Endpoint operations:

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
import base64
import binascii
import hashlib
import ipaddress
import json
import os
import socket
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

import boto3


dynamodb = boto3.resource("dynamodb")
producers = dynamodb.Table(os.environ["PRODUCERS_TABLE"])
endpoints = dynamodb.Table(os.environ["ENDPOINTS_TABLE"])


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }


def handler(event, context):
    headers = event.get("headers") or {}
    api_key = headers.get("x-api-key")
    if not isinstance(api_key, str) or not api_key:
        return response(401, {"error": "invalid API key"})

    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    result = producers.get_item(Key={"api_key_hash": key_hash})
    producer = result.get("Item")
    if not producer or not producer.get("active"):
        return response(401, {"error": "invalid API key"})

    route = event.get("routeKey")
    producer_id = producer["producer_id"]

    if route == "GET /endpoints":
        items = []
        query = {
            "KeyConditionExpression": "producer_id = :producer_id",
            "ExpressionAttributeValues": {":producer_id": producer_id},
        }
        while True:
            result = endpoints.query(**query)
            items.extend(result.get("Items", []))
            last_key = result.get("LastEvaluatedKey")
            if not last_key:
                break
            query["ExclusiveStartKey"] = last_key

        endpoint_list = []
        for item in items:
            endpoint_list.append({
                "endpoint_id": item["endpoint_id"],
                "url": item["url"],
                "active": item["active"],
                "created_at": item["created_at"],
            })
        return response(200, {"endpoints": endpoint_list})

    if route == "DELETE /endpoints/{endpoint_id}":
        path_parameters = event.get("pathParameters") or {}
        endpoint_id = path_parameters.get("endpoint_id")
        if not endpoint_id:
            return response(400, {"error": "endpoint_id is required"})

        try:
            endpoints.delete_item(
                Key={"producer_id": producer_id, "endpoint_id": endpoint_id},
                ConditionExpression="attribute_exists(endpoint_id)",
            )
        except endpoints.meta.client.exceptions.ConditionalCheckFailedException:
            return response(404, {"error": "endpoint not found"})
        return {"statusCode": 204, "body": ""}

    if route != "POST /endpoints":
        return response(404, {"error": "route not found"})

    try:
        raw_body = event.get("body") or ""
        if event.get("isBase64Encoded"):
            raw_body = base64.b64decode(raw_body, validate=True).decode("utf-8")
        body = json.loads(raw_body)
    except (ValueError, TypeError, UnicodeDecodeError, binascii.Error):
        return response(400, {"error": "body must be valid JSON"})

    url = None
    if isinstance(body, dict):
        url = body.get("url")

    if (
        not isinstance(url, str)
        or not url
        or len(url) > 2048
        or any(char.isspace() or ord(char) < 32 for char in url)
    ):
        return response(400, {"error": "url must be a valid HTTPS URL of at most 2048 characters"})

    try:
        parsed = urlsplit(url)
        port = parsed.port
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or "@" in parsed.netloc
        ):
            return response(400, {"error": "url must be HTTPS and must not contain credentials"})

        addresses = socket.getaddrinfo(parsed.hostname, port or 443, type=socket.SOCK_STREAM)
        if not addresses:
            return response(400, {"error": "url must resolve only to public IP addresses"})

        for address in addresses:
            ip = address[4][0]
            if not ipaddress.ip_address(ip).is_global:
                return response(400, {"error": "url must resolve only to public IP addresses"})
    except (ValueError, UnicodeError, OSError):
        return response(400, {"error": "url hostname or port is invalid or could not be resolved"})

    endpoint_id = "ep_" + uuid.uuid4().hex
    endpoints.put_item(
        Item={
            "producer_id": producer_id,
            "endpoint_id": endpoint_id,
            "url": url,
            "active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    return response(201, {"endpoint_id": endpoint_id, "url": url, "active": True})
