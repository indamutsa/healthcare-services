# Argo CD for Kubernetes deployment

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

Level 7 needs a cluster deployment path with desired state stored in the repository.

## Decision

Define applications in Argo CD against Git-hosted manifests. Keep environment overlays in Kustomize and retain rollout resources under `argo-rollouts/`.

## Consequences

Cluster state can be reviewed as manifest changes. Verify application paths, target namespaces and overlay rendering before syncing. The local Compose stack has an independent lifecycle.

## Evidence

[Argo CD applications](../../../gitops-deployment/argocd/applications/), [Kustomize overlays](../../../gitops-deployment/kubernetes-manifests/overlays/), [rollout definitions](../../../gitops-deployment/argo-rollouts/).
