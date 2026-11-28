provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = "webhookrelay"
      Env       = "dev"
      ManagedBy = "terraform"
    }
  }
}

# Learner Lab cannot create IAM roles; every Lambda uses the pre-provisioned LabRole.
data "aws_iam_role" "lab" {
  name = "LabRole"
}

locals {
  name_prefix = "webhookrelay-dev"
}
