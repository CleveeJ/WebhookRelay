module "queue" {
  source = "./modules/queue"

  name                  = "${local.name_prefix}-events"
  visibility_timeout    = var.queue_visibility_timeout
  max_receive_count     = var.max_receive_count
  dlq_retention_seconds = var.dlq_retention_seconds
}
