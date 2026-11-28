variable "aws_region" {
  description = "AWS region for the dev environment."
  type        = string
  default     = "us-east-1"
}

variable "delivery_lambda_timeout" {
  description = "Delivery Lambda timeout in seconds."
  type        = number
  default     = 10
}

variable "delivery_http_timeout" {
  description = "HTTP timeout for the delivery request in seconds. Must be less than the Lambda timeout."
  type        = number
  default     = 5

  validation {
    condition     = var.delivery_http_timeout < var.delivery_lambda_timeout
    error_message = "delivery_http_timeout must be less than delivery_lambda_timeout."
  }
}

variable "queue_visibility_timeout" {
  description = "Visibility timeout for the main SQS queue in seconds."
  type        = number
  default     = 60
}

variable "max_receive_count" {
  description = "Number of receives before SQS moves a message to the DLQ."
  type        = number
  default     = 5
}

variable "delivery_batch_size" {
  description = "Number of SQS messages per delivery Lambda invocation."
  type        = number
  default     = 1
}

variable "delivery_max_concurrency" {
  description = "Maximum concurrent delivery Lambda invocations from the event source mapping."
  type        = number
  default     = 2

  validation {
    condition     = var.delivery_max_concurrency >= 2
    error_message = "AWS requires maximum_concurrency of at least 2."
  }
}

variable "dlq_retention_seconds" {
  description = "Message retention for the dead-letter queue in seconds."
  type        = number
  default     = 1209600
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days."
  type        = number
  default     = 7
}
