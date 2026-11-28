variable "name" {
  description = "Main queue name; the DLQ is named <name>-dlq."
  type        = string
}

variable "visibility_timeout" {
  description = "Visibility timeout of the main queue in seconds."
  type        = number
}

variable "max_receive_count" {
  description = "Receives before a message moves to the DLQ."
  type        = number
}

variable "dlq_retention_seconds" {
  description = "Message retention of the DLQ in seconds."
  type        = number
}
