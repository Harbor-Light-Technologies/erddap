# One-time setup, run from your own computer with administrator credentials:
#
#   terraform -chdir=terraform/bootstrap init
#   terraform -chdir=terraform/bootstrap apply -var github_repository=OWNER/REPO
#
# It creates what GitHub Actions needs to deploy without stored AWS keys:
#   * an S3 bucket for Terraform state
#   * trust between AWS and GitHub (an OIDC identity provider)
#   * an IAM role that only this repository's "production" environment can assume
#
# Its own state stays on your computer (terraform.tfstate in this folder); keep that file.

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "github_repository" {
  description = "The GitHub repository allowed to deploy, as OWNER/REPO."
  type        = string
}

variable "github_environment" {
  description = "The GitHub environment the deploy job runs in."
  type        = string
  default     = "production"
}

variable "name" {
  description = "Must match `name` in terraform/deploy.tfvars."
  type        = string
  default     = "tabledap"
}

variable "data_bucket_name" {
  description = "Existing data bucket, if deploy.tfvars names one. Lets the deploy role publish catalog files there."
  type        = string
  default     = ""
}

variable "create_oidc_provider" {
  description = "Set false if this AWS account already has the token.actions.githubusercontent.com provider."
  type        = bool
  default     = true
}

data "aws_caller_identity" "current" {}

locals {
  account_id   = data.aws_caller_identity.current.account_id
  oidc_url     = "token.actions.githubusercontent.com"
  provider_arn = var.create_oidc_provider ? aws_iam_openid_connect_provider.github[0].arn : "arn:aws:iam::${local.account_id}:oidc-provider/${local.oidc_url}"
  # buckets the main configuration creates are named "<name>-data-..." and "<name>-results-..."
  bucket_arns = concat(
    ["arn:aws:s3:::${var.name}-data-*", "arn:aws:s3:::${var.name}-results-*", aws_s3_bucket.state.arn],
    var.data_bucket_name == "" ? [] : ["arn:aws:s3:::${var.data_bucket_name}"],
  )
}

# ---------------------------------------------------------------- Terraform state

resource "aws_s3_bucket" "state" {
  bucket_prefix = "${var.name}-tfstate-"
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------- GitHub -> AWS trust

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_oidc_provider ? 1 : 0
  url            = "https://${local.oidc_url}"
  client_id_list = ["sts.amazonaws.com"]
  thumbprint_list = [
    "6938fd4d98bab03faadb97b34396831e3780aea1",
    "1c58a3a8518e8759bf075b76b750d4f2df264fcd",
  ]
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.oidc_url}:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Only jobs of this repository that run in the named environment.
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_url}:sub"
      values   = ["repo:${var.github_repository}:environment:${var.github_environment}"]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name               = "${var.name}-github-deploy"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

# What a deployment may touch: only resources named after this project.
data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "Buckets"
    actions   = ["s3:*"]
    resources = concat(local.bucket_arns, [for arn in local.bucket_arns : "${arn}/*"])
  }

  statement {
    sid       = "ImageRegistryLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  statement {
    sid       = "ImageRegistry"
    actions   = ["ecr:*"]
    resources = ["arn:aws:ecr:${var.aws_region}:${local.account_id}:repository/${var.name}"]
  }

  statement {
    sid       = "Function"
    actions   = ["lambda:*"]
    resources = ["arn:aws:lambda:${var.aws_region}:${local.account_id}:function:${var.name}"]
  }

  statement {
    sid = "FunctionRole"
    actions = [
      "iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:UpdateRole", "iam:TagRole",
      "iam:UntagRole", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole", "iam:GetRolePolicy", "iam:PutRolePolicy",
      "iam:DeleteRolePolicy", "iam:UpdateAssumeRolePolicy",
    ]
    resources = ["arn:aws:iam::${local.account_id}:role/${var.name}-*"]
  }

  statement {
    sid       = "PassFunctionRole"
    actions   = ["iam:PassRole"]
    resources = ["arn:aws:iam::${local.account_id}:role/${var.name}-*"]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["lambda.amazonaws.com"]
    }
  }

  statement {
    sid       = "Logs"
    actions   = ["logs:*"]
    resources = ["arn:aws:logs:${var.aws_region}:${local.account_id}:log-group:/aws/lambda/${var.name}*"]
  }

  statement {
    sid       = "ReadOnlyLookups"
    actions   = ["logs:DescribeLogGroups", "sts:GetCallerIdentity", "s3:ListAllMyBuckets"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}

# ---------------------------------------------------------------- what to copy into GitHub

output "AWS_ROLE_ARN" {
  description = "GitHub repository variable AWS_ROLE_ARN"
  value       = aws_iam_role.deploy.arn
}

output "AWS_REGION" {
  description = "GitHub repository variable AWS_REGION"
  value       = var.aws_region
}

output "TF_STATE_BUCKET" {
  description = "GitHub repository variable TF_STATE_BUCKET"
  value       = aws_s3_bucket.state.bucket
}
