#!/usr/bin/env bash
# Deploy from your own computer: build the image, push it to ECR, apply Terraform.
# (The usual route is GitHub Actions: see "Deploy from GitHub" in the README.)
#
#   scripts/deploy.sh [terraform var-file]
#
# Needs: docker, terraform (>= 1.6), aws cli v2 with credentials.
set -euo pipefail

cd "$(dirname "$0")/.."
VARFILE="${1:-terraform/terraform.tfvars}"
[ -f "$VARFILE" ] || { echo "Missing $VARFILE (copy terraform/example.tfvars)"; exit 1; }
VARFILE="$(cd "$(dirname "$VARFILE")" && pwd)/$(basename "$VARFILE")"

terraform -chdir=terraform init -input=false

# 1. The image registry (the function needs an image before it can be created).
terraform -chdir=terraform apply -input=false -auto-approve -var-file="$VARFILE" \
  -target=aws_ecr_repository.app

REPO="$(terraform -chdir=terraform output -raw ecr_repository_url)"
REGION="$(echo "$REPO" | cut -d. -f4)"
TAG="$(date -u +%Y%m%d%H%M%S)"

# 2. Build and push.
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${REPO%%/*}"
docker build --platform linux/amd64 --provenance=false -t "$REPO:$TAG" .
docker push "$REPO:$TAG"

# 3. Deploy the function.
terraform -chdir=terraform apply -input=false -auto-approve -var-file="$VARFILE" -var image_uri="$REPO:$TAG"

echo
echo "ERDDAP URL: $(terraform -chdir=terraform output -raw erddap_url)"
echo "Catalog:    $(terraform -chdir=terraform output -raw catalog_uri)"
