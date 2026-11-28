locals {
  create_data_bucket = var.data_bucket_name == ""
  data_bucket        = local.create_data_bucket ? aws_s3_bucket.data[0].bucket : var.data_bucket_name
  data_bucket_arn    = "arn:aws:s3:::${local.data_bucket}"
  deploy_function    = var.image_uri != ""
  tags               = merge({ Project = var.name }, var.tags)
}

data "aws_caller_identity" "current" {}

# ---------------------------------------------------------------- storage

resource "aws_s3_bucket" "data" {
  count         = local.create_data_bucket ? 1 : 0
  bucket_prefix = "${var.name}-data-"
  tags          = local.tags
}

resource "aws_s3_bucket_public_access_block" "data" {
  count                   = local.create_data_bucket ? 1 : 0
  bucket                  = aws_s3_bucket.data[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Responses too large for a Lambda payload are written here and served by presigned URL.
resource "aws_s3_bucket" "results" {
  bucket_prefix = "${var.name}-results-"
  force_destroy = true
  tags          = local.tags
}

resource "aws_s3_bucket_public_access_block" "results" {
  bucket                  = aws_s3_bucket.results.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "results" {
  bucket = aws_s3_bucket.results.id

  rule {
    id     = "expire-results"
    status = "Enabled"

    filter {}

    expiration {
      days = var.results_expiration_days
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# ---------------------------------------------------------------- image registry

resource "aws_ecr_repository" "app" {
  name                 = var.name
  image_tag_mutability = "MUTABLE"
  force_delete         = true
  tags                 = local.tags

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 10 most recent images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

# ---------------------------------------------------------------- permissions

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name_prefix        = "${var.name}-"
  assume_role_policy = data.aws_iam_policy_document.assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "lambda" {
  statement {
    sid       = "ReadData"
    actions   = ["s3:GetObject"]
    resources = ["${local.data_bucket_arn}/*"]
  }

  statement {
    sid       = "ListData"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = [local.data_bucket_arn]
  }

  statement {
    sid       = "LargeResponses"
    actions   = ["s3:PutObject", "s3:GetObject"]
    resources = ["${aws_s3_bucket.results.arn}/*"]
  }

  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.lambda.arn}:*"]
  }
}

resource "aws_iam_role_policy" "lambda" {
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda.json
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = var.log_retention_days
  tags              = local.tags
}

# ---------------------------------------------------------------- function

resource "aws_lambda_function" "api" {
  count         = local.deploy_function ? 1 : 0
  function_name = var.name
  role          = aws_iam_role.lambda.arn
  package_type  = "Image"
  image_uri     = var.image_uri
  architectures = ["x86_64"]
  memory_size   = var.memory_mb
  timeout       = var.timeout_seconds
  tags          = local.tags

  ephemeral_storage {
    size = var.ephemeral_storage_mb
  }

  environment {
    variables = {
      CATALOG_URI            = "s3://${local.data_bucket}/${var.catalog_prefix}"
      RESULTS_URI            = "s3://${aws_s3_bucket.results.bucket}/results"
      PATH_PREFIX            = var.path_prefix
      BASE_URL               = var.base_url
      MAX_RESPONSE_ROWS      = tostring(var.max_response_rows)
      CORS_ALLOW_ORIGIN      = var.cors_allow_origin
      URL_CACHE_DIR          = "/tmp/url-cache"
      DUCKDB_TEMP_DIR        = "/tmp/duckdb"
      MPLCONFIGDIR           = "/tmp/matplotlib"
      RESULT_URL_TTL_SECONDS = "900"
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda, aws_iam_role_policy.lambda]
}

# A public HTTPS endpoint, like a public ERDDAP. Function URLs have no 30-second limit
# (API Gateway does), which matters for large downloads.
resource "aws_lambda_function_url" "api" {
  count              = local.deploy_function ? 1 : 0
  function_name      = aws_lambda_function.api[0].function_name
  authorization_type = "NONE"
}

resource "aws_lambda_permission" "public_url" {
  count                  = local.deploy_function ? 1 : 0
  statement_id           = "AllowPublicFunctionUrl"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.api[0].function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

# Function URLs created since October 2025 need lambda:InvokeFunction as well as
# lambda:InvokeFunctionUrl. The condition limits it to calls that arrive through the URL.
# Needs an AWS provider release that knows `invoked_via_function_url`.
resource "aws_lambda_permission" "public_invoke" {
  count                    = local.deploy_function ? 1 : 0
  statement_id             = "AllowPublicInvokeViaFunctionUrl"
  action                   = "lambda:InvokeFunction"
  function_name            = aws_lambda_function.api[0].function_name
  principal                = "*"
  invoked_via_function_url = true
}
