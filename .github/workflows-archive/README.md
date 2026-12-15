# Archived Workflows
deploy-production.yml and deploy-staging.yml require external cluster/registry credentials and deployment targets not configured on push or PR.
build-images.yml was also archived because it pushes to ghcr.io on push and referenced the nonexistent applications/model-training path.
