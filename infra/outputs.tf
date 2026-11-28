output "api_url" {
  description = "Base URL of the HTTP API."
  value       = aws_apigatewayv2_stage.default.invoke_url
}

output "webhook_endpoint" {
  description = "URL producers POST webhooks to."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/webhooks"
}

output "mock_receiver_url" {
  description = "Test destination; register it as an endpoint (POST /endpoints)."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/mock-receiver"
}

output "queue_url" {
  value = module.queue.queue_url
}

output "dlq_url" {
  value = module.queue.dlq_url
}

output "table_name" {
  value = aws_dynamodb_table.events.name
}

output "ingestion_function_name" {
  value = module.ingestion.function_name
}

output "delivery_function_name" {
  value = module.delivery.function_name
}

output "producers_table_name" {
  value = aws_dynamodb_table.producers.name
}

output "events_endpoint" {
  description = "Base URL of the status endpoints (GET /events, GET /events/{event_id})."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/events"
}

output "status_function_name" {
  value = module.status.function_name
}

output "mock_receiver_function_name" {
  value = module.mock_receiver.function_name
}

output "endpoints_table_name" {
  value = aws_dynamodb_table.endpoints.name
}

output "endpoints_url" {
  description = "Base URL producers use to manage their endpoints (POST/GET /endpoints, DELETE /endpoints/{endpoint_id})."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/endpoints"
}

output "endpoints_function_name" {
  value = module.endpoints.function_name
}

output "signup_url" {
  description = "Public producer self sign-up URL (POST /producers)."
  value       = "${trimsuffix(aws_apigatewayv2_stage.default.invoke_url, "/")}/producers"
}

output "signup_function_name" {
  value = module.signup.function_name
}
