"""signup: POST /producers creates a producer and returns its API key once."""
import re

from conftest import api_event, body_of


def test_signup_returns_new_api_key(invoke):
    resp = invoke("signup", api_event("POST /producers", body={"name": "Happy shop"}, api_key=None))

    assert resp["statusCode"] == 201
    body = body_of(resp)
    assert body["name"] == "Happy shop"
    assert re.fullmatch(r"prd_[0-9a-f]{32}", body["producer_id"])
    assert re.fullmatch(r"whr_[0-9a-f]{64}", body["api_key"])
