resource "aws_apigatewayv2_api" "this" {
  name          = "${local.name_prefix}-api"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.this.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_apigatewayv2_integration" "ingestion" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = module.ingestion.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "status" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = module.status.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_integration" "mock_receiver" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = module.mock_receiver.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "webhooks" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "POST /webhooks"
  target    = "integrations/${aws_apigatewayv2_integration.ingestion.id}"
}

resource "aws_apigatewayv2_route" "events_list" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "GET /events"
  target    = "integrations/${aws_apigatewayv2_integration.status.id}"
}

resource "aws_apigatewayv2_route" "events_get" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "GET /events/{event_id}"
  target    = "integrations/${aws_apigatewayv2_integration.status.id}"
}

resource "aws_apigatewayv2_route" "mock_receiver" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "POST /mock-receiver"
  target    = "integrations/${aws_apigatewayv2_integration.mock_receiver.id}"
}

resource "aws_lambda_permission" "ingestion" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = module.ingestion.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}

resource "aws_lambda_permission" "status" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = module.status.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}

resource "aws_lambda_permission" "mock_receiver" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = module.mock_receiver.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}

resource "aws_apigatewayv2_integration" "endpoints" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = module.endpoints.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "endpoints_create" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "POST /endpoints"
  target    = "integrations/${aws_apigatewayv2_integration.endpoints.id}"
}

resource "aws_apigatewayv2_route" "endpoints_list" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "GET /endpoints"
  target    = "integrations/${aws_apigatewayv2_integration.endpoints.id}"
}

resource "aws_apigatewayv2_route" "endpoints_delete" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "DELETE /endpoints/{endpoint_id}"
  target    = "integrations/${aws_apigatewayv2_integration.endpoints.id}"
}

resource "aws_lambda_permission" "endpoints" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = module.endpoints.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}

resource "aws_apigatewayv2_integration" "signup" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = module.signup.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "producers_create" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "POST /producers"
  target    = "integrations/${aws_apigatewayv2_integration.signup.id}"
}

resource "aws_lambda_permission" "signup" {
  statement_id  = "AllowApiGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = module.signup.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}
