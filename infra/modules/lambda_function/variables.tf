variable "name" {
  description = "Function name."
  type        = string
}

variable "source_dir" {
  description = "Directory containing the function code; zipped at plan time."
  type        = string
}

variable "role_arn" {
  description = "Execution role ARN."
  type        = string
}

variable "runtime" {
  description = "Lambda runtime."
  type        = string
  default     = "python3.12"
}

variable "handler" {
  description = "Handler entrypoint."
  type        = string
  default     = "handler.handler"
}

variable "timeout" {
  description = "Timeout in seconds."
  type        = number
  default     = 10
}

variable "memory_size" {
  description = "Memory in MB."
  type        = number
  default     = 128
}

variable "environment" {
  description = "Environment variables."
  type        = map(string)
  default     = {}
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days."
  type        = number
  default     = 7
}
