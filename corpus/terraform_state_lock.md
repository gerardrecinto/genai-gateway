# Terraform state lock

A stuck lock on an S3 backend with DynamoDB locking is released with terraform force-unlock and the lock id from the error message.

Only force-unlock after confirming that no other apply is running. Unlocking during a live apply can corrupt the state file.

Plan checks belong in CI. Run terraform fmt and validate on every pull request, and run plan before any apply.
