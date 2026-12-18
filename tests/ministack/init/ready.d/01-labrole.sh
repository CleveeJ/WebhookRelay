#!/bin/sh
# MiniStack ready.d init script: creates the fake LabRole that
# `data "aws_iam_role" "lab"` looks up. AWS_ENDPOINT_URL and the fake
# credentials are provided by MiniStack. Safe to run more than once.
aws --endpoint-url "${AWS_ENDPOINT_URL:-http://localhost:4566}" iam create-role \
  --role-name LabRole \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' \
  >/dev/null 2>&1 || echo "LabRole already exists (or create failed); continuing"
echo "LabRole ready"
