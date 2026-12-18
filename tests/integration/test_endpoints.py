"""endpoints: a producer registers, lists and deletes a destination URL."""
from conftest import api_event, body_of


def test_register_list_and_delete_endpoint(invoke):
    created = invoke("endpoints", api_event("POST /endpoints", body={"url": "https://example.com/hook"}))
    assert created["statusCode"] == 201
    endpoint = body_of(created)
    assert endpoint["endpoint_id"].startswith("ep_")
    assert endpoint["url"] == "https://example.com/hook"
    assert endpoint["active"] is True
    assert endpoint["signing_secret"].startswith("whsec_")

    listed = invoke("endpoints", api_event("GET /endpoints"))
    assert listed["statusCode"] == 200
    assert endpoint["endpoint_id"] in [e["endpoint_id"] for e in body_of(listed)["endpoints"]]

    deleted = invoke("endpoints", api_event("DELETE /endpoints/{endpoint_id}",
                                            path_params={"endpoint_id": endpoint["endpoint_id"]}))
    assert deleted["statusCode"] == 204
