"""delivery: an SQS message is POSTed to its endpoint and the delivery is marked DELIVERED.

The target must be a public HTTPS URL (the handler blocks anything else), so this test
needs internet access from the Lambda container: it posts to httpbin.org, which answers 200.
"""
import uuid

from conftest import PRODUCER_ID, now_iso, sqs_event

TARGET_URL = "https://httpbin.org/status/200"


def test_message_is_delivered(invoke, outputs, dynamodb):
    events = dynamodb.Table(outputs["table_name"])
    event_id, endpoint_id = f"evt_{uuid.uuid4().hex}", f"ep_{uuid.uuid4().hex}"
    events.put_item(Item={
        "event_id": event_id, "producer_id": PRODUCER_ID, "event_type": "order.created",
        "payload": '{"order_id": "ord_1"}', "status": "QUEUED", "received_at": now_iso(),
        "deliveries": {endpoint_id: {"status": "PENDING", "attempts": 0}}})
    # Delivery signs every webhook with the endpoint's secret, so the endpoint row must exist.
    dynamodb.Table(outputs["endpoints_table_name"]).put_item(Item={
        "producer_id": PRODUCER_ID, "endpoint_id": endpoint_id, "url": TARGET_URL, "active": True,
        "signing_secret": "whsec_" + "0" * 64, "created_at": now_iso()})
    queue_arn = "arn:aws:sqs:us-east-1:000000000000:" + outputs["queue_url"].rsplit("/", 1)[-1]

    resp = invoke("delivery", sqs_event(
        {"event_id": event_id, "endpoint_id": endpoint_id, "url": TARGET_URL}, queue_arn))

    assert resp == {"batchItemFailures": []}
    item = events.get_item(Key={"event_id": event_id})["Item"]
    assert item["deliveries"][endpoint_id]["status"] == "DELIVERED"
    assert item["status"] == "DELIVERED"
