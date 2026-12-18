"""status: GET /events/{event_id} shows an event and its deliveries."""
import uuid

from conftest import PRODUCER_ID, api_event, body_of, now_iso


def test_get_event(invoke, outputs, dynamodb):
    event_id = f"evt_{uuid.uuid4().hex}"
    dynamodb.Table(outputs["table_name"]).put_item(Item={
        "event_id": event_id, "producer_id": PRODUCER_ID, "event_type": "order.created",
        "payload": '{"order_id": "ord_1"}', "status": "DELIVERED", "received_at": now_iso(),
        "deliveries": {"ep_test_1": {"status": "DELIVERED", "attempts": 1}}})

    resp = invoke("status", api_event("GET /events/{event_id}", path_params={"event_id": event_id}))

    assert resp["statusCode"] == 200
    body = body_of(resp)
    assert body["event_id"] == event_id
    assert body["status"] == "DELIVERED"
    assert body["deliveries"]["ep_test_1"]["status"] == "DELIVERED"
