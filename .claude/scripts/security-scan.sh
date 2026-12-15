#!/usr/bin/env bash
set -euo pipefail

repo_root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$repo_root"

status=0
if command -v gitleaks >/dev/null 2>&1; then
    printf '%s\n' 'Scanning committed history for exposed credentials.'
    gitleaks git --redact . || status=1
else
    printf '%s\n' 'Skipping committed-history scan: gitleaks is unavailable.'
fi

if command -v trivy >/dev/null 2>&1; then
    printf '%s\n' 'Scanning Kubernetes manifests for configuration findings.'
    trivy config --skip-check-update --exit-code 1 gitops-deployment/kubernetes-manifests || status=1
else
    printf '%s\n' 'Skipping Kubernetes configuration scan: trivy is unavailable.'
fi

exit "$status"
