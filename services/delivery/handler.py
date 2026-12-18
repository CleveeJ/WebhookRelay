import hashlib
import hmac
import ipaddress
import json
import os
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse

import boto3

_ddb = boto3.resource("dynamodb")
events = _ddb.Table(os.environ["EVENTS_TABLE"])
endpoints = _ddb.Table(os.environ["ENDPOINTS_TABLE"])
HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "5"))
# Must equal the queue's max_receive_count (var.max_receive_count, 5): the last attempt.
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "5"))

DELIVERED, RETRYING, FAILED = "DELIVERED", "RETRYING", "FAILED_PERMANENT"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: it could point to an internal address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect not followed", headers, fp)


_opener = urllib.request.build_opener(_NoRedirect)


def _unsafe_reason(url):
    """None if the URL is a public HTTPS target, otherwise why not (SSRF re-check before every send)."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return "url must be https with a hostname"
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return None  # can't resolve now: let the send fail as a connection error (retried)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            return f"resolves to a non-public address ({ip})"
    return None


def signature(secret, timestamp, body):
    """X-Webhook-Signature value: t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>.<body>">.

    The receiver recomputes it with its copy of the secret and compares (hmac.compare_digest);
    the timestamp lets it reject old, replayed requests.
    """
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={mac}"


def _send(url, item, attempt, secret):
    """POST the payload. Returns (status_code or None, error or None)."""
    body = item["payload"].encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "X-Webhook-Event-Id": item["event_id"],
        "X-Webhook-Event-Type": item.get("event_type", ""),
        "X-Webhook-Attempt": str(attempt),
        "X-Webhook-Signature": signature(secret, int(time.time()), body),
    })
    try:
        with _opener.open(req, timeout=HTTP_TIMEOUT) as resp:
            return resp.status, None
    except urllib.error.HTTPError as exc:
        return exc.code, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, f"{type(reason).__name__}: {reason}"[:200]


def _classify(code, attempt):
    """(delivery status, report as batch item failure?)"""
    if code is not None and 200 <= code < 300:
        return DELIVERED, False
    if code is not None and (300 <= code < 400 or (400 <= code < 500 and code not in (408, 429))):
        return FAILED, False  # redirect or rejected by the receiver: retrying won't help
    # 5xx, 408, 429, timeout or connection error: retry; the last attempt goes to the DLQ.
    if attempt < MAX_ATTEMPTS:
        return RETRYING, True
    return FAILED, True


def _event_status(deliveries):
    statuses = [d.get("status") for d in deliveries.values()]
    if statuses and all(s == DELIVERED for s in statuses):
        return DELIVERED
    if any(s in (RETRYING, "PENDING") for s in statuses):
        return RETRYING
    return FAILED


def _record_result(event_id, endpoint_id, status, attempt, code, error):
    updated = events.update_item(
        Key={"event_id": event_id},
        UpdateExpression="SET deliveries.#ep = :d",
        ExpressionAttributeNames={"#ep": endpoint_id},
        ExpressionAttributeValues={":d": {
            "status": status, "attempts": attempt, "last_status_code": code,
            "last_error": error, "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        ReturnValues="ALL_NEW",
    )["Attributes"]
    events.update_item(
        Key={"event_id": event_id},
        UpdateExpression="SET #s = :s",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": _event_status(updated.get("deliveries") or {})},
    )


def _process(record):
    """True if SQS should redeliver this record."""
    msg = json.loads(record["body"])
    event_id, endpoint_id, url = msg["event_id"], msg["endpoint_id"], msg["url"]
    attempt = int(record["attributes"]["ApproximateReceiveCount"])

    item = events.get_item(Key={"event_id": event_id}).get("Item")
    if not item:
        return False  # expired by TTL: nothing to deliver
    if (item.get("deliveries") or {}).get(endpoint_id, {}).get("status") == DELIVERED:
        return False  # SQS is at-least-once: this is a duplicate

    endpoint = endpoints.get_item(
        Key={"producer_id": item["producer_id"], "endpoint_id": endpoint_id}).get("Item") or {}
    secret = endpoint.get("signing_secret")

    reason = _unsafe_reason(url)
    if not secret:
        reason = "endpoint deleted or has no signing secret: cannot sign the webhook"
    if reason:
        _record_result(event_id, endpoint_id, FAILED, attempt, None, reason)
        status, retry, code = FAILED, False, None
    else:
        code, error = _send(url, item, attempt, secret)
        status, retry = _classify(code, attempt)
        _record_result(event_id, endpoint_id, status, attempt, code, error)

    # Never log the payload (it may contain customer data).
    print(json.dumps({"event_id": event_id, "endpoint_id": endpoint_id, "attempt": attempt,
                      "status_code": code, "status": status}))
    return retry


def handler(event, context):
    failures = []
    for record in event.get("Records", []):
        try:
            if _process(record):
                failures.append({"itemIdentifier": record["messageId"]})
        except Exception as exc:  # never raise: that would fail the whole batch
            print(json.dumps({"msg": "record failed", "message_id": record.get("messageId"),
                              "error": type(exc).__name__}))
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
