github_repository = "OWNER/REPO"
aws_region        = "us-east-1"
name              = "tabledap"

# If terraform/deploy.tfvars names an existing data bucket, repeat it here.
data_bucket_name = ""

# false if your AWS account already trusts GitHub Actions (IAM > Identity providers).
create_oidc_provider = true
