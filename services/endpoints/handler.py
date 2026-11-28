"""Placeholder - real implementation comes later.

Notes for the real implementation:
- Validate the URL: https only, length <= 2048, and the host must not resolve
  to private, loopback or link-local addresses (10/8, 172.16/12, 192.168/16,
  127/8, 169.254/16, ::1, fc00::/7).
- Delivery re-checks the resolved IP before each POST, to guard against DNS
  rebinding.
- endpoint_id must match ^[a-z0-9-]{1,64}$.
"""
import json


def handler(event, context):
    print(json.dumps(event))
    return {"statusCode": 200, "body": json.dumps({"endpoints": []})}
