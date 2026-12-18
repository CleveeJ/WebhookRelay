"""ingestion: POST /webhooks stores the event and queues it for every active endpoint."""
import re
import uuid

from conftest import PRODUCER_ID, api_event, body_of, now_iso


def test_webhook_is_queued(invoke, outputs, dynamodb):
    dynamodb.Table(outputs["endpoints_table_name"]).put_item(Item={
        "producer_id": PRODUCER_ID, "endpoint_id": f"ep_{uuid.uuid4().hex}",
        "url": "https://example.com/hook", "active": True, "created_at": now_iso()})

    resp = invoke("ingestion", api_event("POST /webhooks", body={
        "event_type": "order.created", "payload": {"order_id": "ord_1", "total": 42}}))

    assert resp["statusCode"] == 202
    body = body_of(resp)
    assert re.fullmatch(r"evt_[0-9a-f]{32}", body["event_id"])
    assert body["status"] == "QUEUED"
    assert body["endpoints"] >= 1
