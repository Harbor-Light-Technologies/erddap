aws_region = "us-east-1"
name       = "tabledap"

# Use an existing bucket that already holds your CSV files, or leave empty to create one.
data_bucket_name = ""
catalog_prefix   = "catalog/"

# Leave empty for the first apply; scripts/deploy.sh fills it in.
image_uri = ""

memory_mb       = 3008
timeout_seconds = 300
