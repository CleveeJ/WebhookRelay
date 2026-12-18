import base64
import hashlib
import importlib
import json
import os
import socket
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class EndpointsPostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.producers = MagicMock()
        cls.endpoints = MagicMock()
        class ConditionalCheckFailed(Exception):
            pass

        cls.conditional_failure = ConditionalCheckFailed
        cls.endpoints.meta.client.exceptions.ConditionalCheckFailedException = ConditionalCheckFailed
        dynamodb = MagicMock()
        dynamodb.Table.side_effect = lambda name: {
            "producers": cls.producers,
            "endpoints": cls.endpoints,
        }[name]
        boto3 = types.ModuleType("boto3")
        boto3.resource = lambda name: dynamodb
        with patch.dict(sys.modules, {"boto3": boto3}), patch.dict(
            os.environ, {"PRODUCERS_TABLE": "producers", "ENDPOINTS_TABLE": "endpoints"}
        ):
            sys.modules.pop("services.endpoints.handler", None)
            cls.module = importlib.import_module("services.endpoints.handler")

    def setUp(self):
        self.producers.reset_mock()
        self.endpoints.reset_mock()
        self.endpoints.query.side_effect = None
        self.endpoints.delete_item.side_effect = None
        self.producers.get_item.return_value = {"Item": {"producer_id": "prd_1", "active": True}}
        self.event = {
            "routeKey": "POST /endpoints",
            "headers": {"x-api-key": "test-key"},
            "body": json.dumps({"url": "https://example.com/webhook"}),
        }

    @patch("socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))])
    def test_success_and_base64_body(self, dns):
        self.event["body"] = base64.b64encode(self.event["body"].encode()).decode()
        self.event["isBase64Encoded"] = True
        result = self.module.handler(self.event, None)
        self.assertEqual(result["statusCode"], 201)
        body = json.loads(result["body"])
        item = self.endpoints.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["producer_id"], "prd_1")
        self.assertEqual(item["endpoint_id"], body["endpoint_id"])
        self.assertEqual(item["url"], "https://example.com/webhook")
        self.producers.get_item.assert_called_once_with(Key={"api_key_hash": hashlib.sha256(b"test-key").hexdigest()})

    def test_missing_invalid_and_inactive_keys(self):
        for headers, item in [({}, {}), ({"x-api-key": "bad"}, {}), ({"x-api-key": "bad"}, {"Item": {"active": False}})]:
            with self.subTest(headers=headers, item=item):
                self.event["headers"] = headers
                self.producers.get_item.return_value = item
                self.assertEqual(self.module.handler(self.event, None)["statusCode"], 401)
                self.endpoints.put_item.assert_not_called()

    def test_invalid_bodies_and_urls(self):
        for body in ["{", "[]", json.dumps({"url": "http://example.com"}), json.dumps({"url": "https://user@example.com"}), json.dumps({"url": "https://example.com:bad"})]:
            with self.subTest(body=body):
                self.event["body"] = body
                self.assertEqual(self.module.handler(self.event, None)["statusCode"], 400)
                self.endpoints.put_item.assert_not_called()

    @patch("socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)), (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))])
    def test_rejects_any_private_dns_address(self, dns):
        self.assertEqual(self.module.handler(self.event, None)["statusCode"], 400)
        self.endpoints.put_item.assert_not_called()

    @patch("socket.getaddrinfo", side_effect=socket.gaierror("lookup failed"))
    def test_rejects_unresolvable_host(self, dns):
        self.assertEqual(self.module.handler(self.event, None)["statusCode"], 400)
        self.endpoints.put_item.assert_not_called()

    def test_get_returns_all_pages_for_authenticated_producer(self):
        self.event["routeKey"] = "GET /endpoints"
        first = {"producer_id": "prd_1", "endpoint_id": "ep_1", "url": "https://example.com", "active": True, "created_at": "today"}
        second = {"producer_id": "prd_1", "endpoint_id": "ep_2", "url": "https://example.org", "active": True, "created_at": "today"}
        last_key = {"producer_id": "prd_1", "endpoint_id": "ep_1"}
        self.endpoints.query.side_effect = [
            {"Items": [first], "LastEvaluatedKey": last_key},
            {"Items": [second]},
        ]
        result = self.module.handler(self.event, None)
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual([item["endpoint_id"] for item in json.loads(result["body"])["endpoints"]], ["ep_1", "ep_2"])
        calls = self.endpoints.query.call_args_list
        self.assertEqual(calls[0].kwargs["ExpressionAttributeValues"], {":producer_id": "prd_1"})
        self.assertEqual(calls[1].kwargs["ExclusiveStartKey"], last_key)

    def test_delete_uses_producer_and_endpoint_id(self):
        self.event["routeKey"] = "DELETE /endpoints/{endpoint_id}"
        self.event["pathParameters"] = {"endpoint_id": "ep_1"}
        result = self.module.handler(self.event, None)
        self.assertEqual(result, {"statusCode": 204, "body": ""})
        self.endpoints.delete_item.assert_called_once_with(
            Key={"producer_id": "prd_1", "endpoint_id": "ep_1"},
            ConditionExpression="attribute_exists(endpoint_id)",
        )

    def test_delete_missing_endpoint_returns_404(self):
        self.event["routeKey"] = "DELETE /endpoints/{endpoint_id}"
        self.event["pathParameters"] = {"endpoint_id": "ep_other"}
        self.endpoints.delete_item.side_effect = self.conditional_failure()
        self.assertEqual(self.module.handler(self.event, None)["statusCode"], 404)

    def test_get_and_delete_require_authentication(self):
        self.event["headers"] = {}
        for route in ["GET /endpoints", "DELETE /endpoints/{endpoint_id}"]:
            with self.subTest(route=route):
                self.event["routeKey"] = route
                self.assertEqual(self.module.handler(self.event, None)["statusCode"], 401)
        self.endpoints.query.assert_not_called()
        self.endpoints.delete_item.assert_not_called()


if __name__ == "__main__":
    unittest.main()
