output "erddap_url" {
  description = "Base URL of the API. Give this to ERDDAP clients as the server URL."
  value       = local.deploy_function ? "${trimsuffix(aws_lambda_function_url.api[0].function_url, "/")}${var.path_prefix}" : "(set image_uri and apply again)"
}

output "data_bucket" {
  description = "Bucket for data files and the catalog."
  value       = local.data_bucket
}

output "catalog_uri" {
  description = "Upload one JSON config file per dataset here."
  value       = "s3://${local.data_bucket}/${var.catalog_prefix}"
}

output "results_bucket" {
  value = aws_s3_bucket.results.bucket
}

output "ecr_repository_url" {
  description = "Push the container image here (see scripts/deploy.sh)."
  value       = aws_ecr_repository.app.repository_url
}
