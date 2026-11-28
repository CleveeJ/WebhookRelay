"""Placeholder - real implementation comes later."""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"batchItemFailures": []}
