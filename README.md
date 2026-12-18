# WebhookRelay

> 🚧 **Under development.** This project is still being built. The infrastructure
> is defined in Terraform, but the Lambda handlers are placeholders and the
> features described below are not working yet.

WebhookRelay is a serverless webhook relay service on AWS. Producers send events
to one API, and WebhookRelay delivers each event to every HTTPS endpoint that
producer has registered. Failed deliveries are retried and their status can be
checked at any time, so producers never have to build their own retry and
delivery-tracking logic.

![WebhookRelay architecture](ARCHITECTURE.png)

## How it works

1. A producer sends an event to `POST /webhooks` with its `x-api-key`.
2. Amazon API Gateway (HTTP API) passes the request to the **ingestion** Lambda.
3. Ingestion checks the API key, stores the event in DynamoDB, and puts one
   message per destination on an SQS queue.
4. SQS triggers the **delivery** Lambda.
5. Delivery sends the event to the destination URL with an HTTP POST (5 s
   timeout) and records the result. Failed deliveries are retried; after 5 failed
   attempts the message goes to a dead-letter queue (DLQ).

## Features

- **Self-service sign-up**: `POST /producers` returns an API key, shown only once.
  Only a SHA-256 hash of the key is stored.
- **Endpoint management**: producers register, list and delete their own
  destination URLs (`/endpoints`).
- **Delivery status**: `GET /events` and `GET /events/{event_id}` show each event
  and the status of every delivery.
- **Reliable delivery**: SQS with retries, a DLQ, and idempotency keys so a
  repeated request does not create a duplicate event.
- **Signed webhooks**: every delivery carries an `X-Webhook-Signature`
  (HMAC-SHA256 with a per-endpoint secret), so receivers can check that a
  request really comes from WebhookRelay and wasn't changed.
- **SSRF protection**: only public HTTPS URLs are accepted, checked again before
  every delivery, and redirects are not followed.
- **Monitoring**: CloudWatch alarms for a non-empty DLQ and delivery errors, and
  a log group for every Lambda.
- **Test receiver**: `POST /mock-receiver` is a fake destination that can simulate
  errors and timeouts.

## API routes

| Method | Route                       | Description                        |
| ------ | --------------------------- | ---------------------------------- |
| POST   | `/producers`                | Sign up and get an API key         |
| POST   | `/endpoints`                | Register a destination URL         |
| GET    | `/endpoints`                | List your destination URLs         |
| DELETE | `/endpoints/{endpoint_id}`  | Remove a destination URL           |
| POST   | `/webhooks`                 | Send an event                      |
| GET    | `/events`                   | List your events                   |
| GET    | `/events/{event_id}`        | Show one event and its deliveries  |
| POST   | `/mock-receiver`            | Test destination                   |

## Verifying webhooks

`POST /endpoints` returns a `signing_secret` (`whsec_…`) once; store it in your
receiver. Every delivery has this header:

```
X-Webhook-Signature: t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>.<raw body>">
```

Check it on the **raw** request body, before parsing the JSON:

```python
import hashlib, hmac, time

def verify(secret: str, header: str, raw_body: bytes, tolerance=300) -> bool:
    parts = dict(p.split("=", 1) for p in header.split(","))
    if abs(time.time() - int(parts["t"])) > tolerance:  # reject old, replayed requests
        return False
    expected = hmac.new(secret.encode(), f"{parts['t']}.".encode() + raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, parts["v1"])
```

## Tech stack

- **AWS**: API Gateway (HTTP API), Lambda (Python), SQS, DynamoDB (on-demand),
  CloudWatch, S3 for Terraform state
- **Terraform** (>= 1.10) for all infrastructure
- **GitHub Actions** for `fmt`, `validate`, `plan` and `apply`

The project runs in an AWS Learner Lab account in `us-east-1`, with `LabRole` as
the IAM role for every Lambda.

## Repository layout

```
services/
  ingestion/        Accepts webhook events (POST /webhooks)
  delivery/         Delivers events from SQS to destinations
  signup/           Producer sign-up (POST /producers)
  endpoints/        Manages destination URLs (/endpoints)
  status/           Event and delivery status (/events)
  mock_receiver/    Fake destination for testing
  common/           Shared helpers
infra/              Terraform root module (API, Lambda, SQS, DynamoDB, monitoring)
  modules/          Reusable lambda_function and queue modules
scripts/
  bootstrap-state.sh  Creates the S3 bucket for Terraform state
.github/workflows/  Terraform CI/CD
```

## Status

- [x] Repository scaffold and Terraform state bootstrap
- [x] Infrastructure: API Gateway, Lambda, SQS, DynamoDB, CloudWatch
- [x] CI/CD with GitHub Actions
- [ ] Lambda handler logic (currently placeholders)
- [ ] End-to-end testing
