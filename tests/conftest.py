"""Shared fixtures for the integration tests: invoke the Lambdas deployed on MiniStack.

Run `scripts/test-local.sh --keep` first: it deploys infra/ to MiniStack and writes
tests/tf-outputs.json, which these fixtures read for the function, table and queue names.
"""
import base64
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import boto3
import pytest
from botocore.config import Config

# Safety: tests only ever talk to MiniStack with fake credentials. Overwrite, never inherit.
os.environ.update(AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                  AWS_DEFAULT_REGION="us-east-1")
for _v in ("AWS_SESSION_TOKEN", "AWS_PROFILE"):
    os.environ.pop(_v, None)

ENDPOINT = "http://localhost:4566"
OUTPUTS_FILE = Path(__file__).resolve().parent / "tf-outputs.json"

# Fixed test producer, seeded into the producers table before the tests.
API_KEY = "whr_test_" + "0" * 64
PRODUCER_ID = "prd_test_a"

# max_attempts=1: a botocore retry after a timeout would invoke the Lambda twice.
_CONFIG = Config(retries={"max_attempts": 1}, read_timeout=60)


def _client(service):
    return boto3.client(service, endpoint_url=ENDPOINT, config=_CONFIG)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


@pytest.fixture(scope="session")
def outputs():
    """Terraform outputs as {name: value}."""
    if not OUTPUTS_FILE.exists():
        pytest.exit(f"{OUTPUTS_FILE.name} not found: run scripts/test-local.sh --keep first", returncode=2)
    raw = json.loads(OUTPUTS_FILE.read_text(encoding="utf-8"))
    return {name: o["value"] for name, o in raw.items()}


@pytest.fixture(scope="session")
def dynamodb():
    return boto3.resource("dynamodb", endpoint_url=ENDPOINT, config=_CONFIG)


@pytest.fixture(scope="session", autouse=True)
def test_producer(outputs, dynamodb):
    """The producer that API_KEY belongs to (only the sha256 of the key is stored)."""
    dynamodb.Table(outputs["producers_table_name"]).put_item(Item={
        "api_key_hash": hashlib.sha256(API_KEY.encode()).hexdigest(),
        "producer_id": PRODUCER_ID, "name": "Test producer", "active": True,
        "created_at": now_iso()})


@pytest.fixture(scope="session")
def invoke(outputs):
    """invoke("ingestion", event) -> the Lambda's response, like the console Test button.

    Fails the test with the Lambda's log if the function raised an error.
    """
    lam = _client("lambda")

    def _invoke(lambda_name, event):
        resp = lam.invoke(FunctionName=outputs[f"{lambda_name}_function_name"],
                          Payload=json.dumps(event).encode(), LogType="Tail")
        payload = json.loads(resp["Payload"].read() or b"null")
        if resp.get("FunctionError"):
            log = base64.b64decode(resp.get("LogResult", "")).decode("utf-8", "replace")
            pytest.fail(f"{lambda_name} raised {resp['FunctionError']}: {payload}\n--- log ---\n{log}")
        return payload

    return _invoke


def api_event(route_key, body=None, path_params=None, headers=None, api_key=API_KEY):
    """API Gateway HTTP API event (payload format 2.0), trimmed to the fields the handlers read.

    Format: https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-lambda.html
    """
    method, path = route_key.split(" ", 1)
    for name, value in (path_params or {}).items():
        path = path.replace("{" + name + "}", value)
    hdrs = {"content-type": "application/json", **(headers or {})}
    if api_key:
        hdrs["x-api-key"] = api_key
    return {
        "version": "2.0",
        "routeKey": route_key,
        "rawPath": path,
        "rawQueryString": "",
        "headers": hdrs,
        "pathParameters": path_params or {},
        "requestContext": {"http": {"method": method, "path": path}, "routeKey": route_key,
                           "stage": "$default"},
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def sqs_event(message_body, queue_arn, receive_count=1):
    """SQS event with one record, as the event source mapping delivers it.

    Format: https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html
    """
    return {"Records": [{
        "messageId": str(uuid.uuid4()),
        "receiptHandle": "test-receipt",
        "body": json.dumps(message_body),
        "attributes": {"ApproximateReceiveCount": str(receive_count)},
        "messageAttributes": {},
        "eventSource": "aws:sqs",
        "eventSourceARN": queue_arn,
        "awsRegion": "us-east-1",
    }]}


def body_of(resp):
    """The JSON body of an API response."""
    return json.loads(resp["body"])
