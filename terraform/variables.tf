variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Name prefix for all resources."
  type        = string
  default     = "tabledap"
}

variable "data_bucket_name" {
  description = "Existing S3 bucket that holds the CSV/Parquet data. Leave empty to create one."
  type        = string
  default     = ""
}

variable "catalog_prefix" {
  description = "Folder (S3 prefix) inside the data bucket holding one JSON config file per dataset. A single combined file such as catalog.json also works."
  type        = string
  default     = "catalog/"
}

variable "ephemeral_storage_mb" {
  description = "Lambda /tmp size. Source files given as URLs are cached here, so it must hold them all."
  type        = number
  default     = 2048
}

variable "image_uri" {
  description = "Lambda container image URI (ECR). Leave empty on the first apply, push the image with scripts/deploy.sh, then set it."
  type        = string
  default     = ""
}

variable "path_prefix" {
  description = "URL path prefix. ERDDAP uses /erddap, and clients expect it."
  type        = string
  default     = "/erddap"
}

variable "base_url" {
  description = "Public base URL (scheme and host) if the API sits behind your own domain or CloudFront. Empty = use the request's host."
  type        = string
  default     = ""
}

variable "memory_mb" {
  description = "Lambda memory. Responses are built in memory, so size this for your largest response."
  type        = number
  default     = 3008
}

variable "timeout_seconds" {
  description = "Lambda timeout. Lambda function URLs allow up to 900 seconds."
  type        = number
  default     = 300
}

variable "max_response_rows" {
  description = "Requests that would return more rows than this get HTTP 413."
  type        = number
  default     = 5000000
}

variable "results_expiration_days" {
  description = "Days to keep large responses that were offloaded to S3."
  type        = number
  default     = 1
}

variable "cors_allow_origin" {
  description = "Value of Access-Control-Allow-Origin."
  type        = string
  default     = "*"
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "tags" {
  type    = map(string)
  default = {}
}
