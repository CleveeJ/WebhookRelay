# WebhookRelay

Webhook relay service on AWS: API Gateway HTTP API -> ingestion Lambda -> SQS ->
delivery Lambda -> destination, with DynamoDB status tracking.

> Status: project scaffold and Terraform bootstrap. Application infrastructure
> and handlers are not implemented yet.

## Repository layout

```
services/
  common/                       Shared helpers
  ingestion/                    Accepts webhook events
  delivery/                     Delivers events to the destination
infra/
  bootstrap/                    One-time S3 state bucket setup (local state)
  modules/                      Reusable Terraform modules
  versions.tf                   Terraform and provider pinning
  backend.tf                    Partial S3 backend configuration
  variables.tf                  Root variables
  main.tf                       Root resources
  outputs.tf                    Root outputs
  dev.tfvars                    Non-secret dev values
```

## Prerequisites

- Terraform >= 1.10
- AWS CLI v2

## AWS credentials

This project currently targets an AWS lab account (Vocareum) in `us-east-1`.
Configure credentials in your shell or `~/.aws`; never commit access keys or
session tokens. Temporary lab credentials must be refreshed when they expire.

## Bootstrap

The S3 bucket used for Terraform remote state is created once by the bootstrap
stack, which keeps local state:

```bash
terraform -chdir=infra/bootstrap init
terraform -chdir=infra/bootstrap apply -var="aws_region=us-east-1"
```

The root stack then initializes against that bucket once its name is known.

## Status

- [x] Repository scaffold
- [ ] Bootstrap S3 state bucket
- [ ] Queue and compute modules
- [ ] Ingestion and delivery services
- [ ] API Gateway routes
- [ ] CI/CD
