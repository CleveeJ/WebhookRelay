module "ingestion" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-ingestion"
  source_dir         = "${path.root}/../services/ingestion"
  role_arn           = data.aws_iam_role.lab.arn
  log_retention_days = var.log_retention_days

  environment = {
    EVENTS_TABLE    = aws_dynamodb_table.events.name
    PRODUCERS_TABLE = aws_dynamodb_table.producers.name
    ENDPOINTS_TABLE = aws_dynamodb_table.endpoints.name
    QUEUE_URL       = module.queue.queue_url
  }
}

module "endpoints" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-endpoints"
  source_dir         = "${path.root}/../services/endpoints"
  role_arn           = data.aws_iam_role.lab.arn
  log_retention_days = var.log_retention_days

  environment = {
    PRODUCERS_TABLE = aws_dynamodb_table.producers.name
    ENDPOINTS_TABLE = aws_dynamodb_table.endpoints.name
  }
}

module "signup" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-signup"
  source_dir         = "${path.root}/../services/signup"
  role_arn           = data.aws_iam_role.lab.arn
  log_retention_days = var.log_retention_days

  environment = {
    PRODUCERS_TABLE = aws_dynamodb_table.producers.name
  }
}

module "delivery" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-delivery"
  source_dir         = "${path.root}/../services/delivery"
  role_arn           = data.aws_iam_role.lab.arn
  timeout            = var.delivery_lambda_timeout
  log_retention_days = var.log_retention_days

  environment = {
    EVENTS_TABLE    = aws_dynamodb_table.events.name
    ENDPOINTS_TABLE = aws_dynamodb_table.endpoints.name
    HTTP_TIMEOUT    = tostring(var.delivery_http_timeout)
  }
}

module "status" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-status"
  source_dir         = "${path.root}/../services/status"
  role_arn           = data.aws_iam_role.lab.arn
  log_retention_days = var.log_retention_days

  environment = {
    EVENTS_TABLE    = aws_dynamodb_table.events.name
    PRODUCERS_TABLE = aws_dynamodb_table.producers.name
  }
}

module "mock_receiver" {
  source = "./modules/lambda_function"

  name               = "${local.name_prefix}-mock-receiver"
  source_dir         = "${path.root}/../services/mock_receiver"
  role_arn           = data.aws_iam_role.lab.arn
  log_retention_days = var.log_retention_days
}

resource "aws_lambda_event_source_mapping" "delivery" {
  event_source_arn        = module.queue.queue_arn
  function_name           = module.delivery.arn
  batch_size              = var.delivery_batch_size
  function_response_types = ["ReportBatchItemFailures"]

  scaling_config {
    maximum_concurrency = var.delivery_max_concurrency
  }
}
