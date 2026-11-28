# Dataset config files

Put one JSON file per dataset in this folder (`buoys.json` defines the dataset `buoys`).
Every deployment copies the `*.json` files here to the catalog folder in S3, and the
running server picks up new and changed files within a minute.

* File format: see "Configuration" in the top-level README, and `docs/CATALOG.md`.
* Examples: `examples/catalog/`.
* Draft a file from your data:
  `python -m tabledap_aws.cli init-dataset --id buoys --source "s3://my-bucket/buoys/*.csv" --out catalog`
* Never commit a plain-text `"password"`. Use `"password_hash"`
  (`python -m tabledap_aws.cli hash-password`).

Files removed from this folder are not removed from S3 unless the repository variable
`CATALOG_SYNC_DELETE` is `true`.
