# Settings used by the GitHub Actions deployment (.github/workflows/deploy.yml).
# Nothing secret belongs in this file. The AWS region comes from the AWS_REGION
# repository variable.

name = "tabledap"

# An existing bucket that holds your data, or "" to have one created.
data_bucket_name = ""

# Folder in the data bucket for the dataset config files. The deployment copies the
# repository's catalog/*.json files there.
catalog_prefix = "catalog/"

memory_mb            = 3008
timeout_seconds      = 300
ephemeral_storage_mb = 2048

# Set when the API is reached through your own domain or CloudFront, e.g. "https://data.example.org".
base_url = ""
