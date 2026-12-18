"""mock_receiver: the fake destination answers 200 by default."""
from conftest import api_event, body_of


def test_receives_webhook(invoke):
    resp = invoke("mock_receiver", api_event(
        "POST /mock-receiver", body={"order_id": "ord_1"}, api_key=None,
        headers={"x-webhook-event-id": "evt_test_1", "x-webhook-event-type": "order.created",
                 "x-webhook-attempt": "1"}))

    assert resp["statusCode"] == 200
    assert body_of(resp) == {"received": True, "event_id": "evt_test_1"}
