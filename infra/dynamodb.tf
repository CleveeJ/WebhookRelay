resource "aws_dynamodb_table" "events" {
  name         = "${local.name_prefix}-events"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "event_id"

  attribute {
    name = "event_id"
    type = "S"
  }

  attribute {
    name = "producer_id"
    type = "S"
  }

  # ISO-8601 timestamp.
  attribute {
    name = "received_at"
    type = "S"
  }

  # Lets GET /events list one producer's events, newest first, without a Scan.
  global_secondary_index {
    name            = "by_producer"
    hash_key        = "producer_id"
    range_key       = "received_at"
    projection_type = "ALL"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

# Producer item shape (not enforced by Terraform):
# {
#   api_key_hash: "<sha256 hex of the API key>",
#   producer_id:  "demo",
#   name:         "demo",
#   active:       true,
#   created_at:   "2025-01-01T00:00:00Z"
# }
resource "aws_dynamodb_table" "producers" {
  name         = "${local.name_prefix}-producers"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "api_key_hash"

  attribute {
    name = "api_key_hash"
    type = "S"
  }
}

# Endpoint item shape (not enforced by Terraform):
# {producer_id, endpoint_id, url, active, created_at}
resource "aws_dynamodb_table" "endpoints" {
  name         = "${local.name_prefix}-endpoints"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "producer_id"
  range_key    = "endpoint_id"

  attribute {
    name = "producer_id"
    type = "S"
  }

  attribute {
    name = "endpoint_id"
    type = "S"
  }
}
