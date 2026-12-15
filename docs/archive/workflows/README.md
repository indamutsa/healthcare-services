# Archived workflows

These workflows are not active. They are kept here, outside `.github/`, so that GitHub does not run them.

- `deploy-production.yml` and `deploy-staging.yml` need a cluster, a container registry and credentials that this repository does not configure.
- `build-images.yml` pushes images to ghcr.io on every push and refers to the path `applications/model-training`, which does not exist.

The active workflow is `.github/workflows/ci.yml`.
