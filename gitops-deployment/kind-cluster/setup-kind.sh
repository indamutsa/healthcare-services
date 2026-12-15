#!/usr/bin/env bash
# Create the local kind cluster used by the development overlay.
# kind ships a default StorageClass named "standard"; the overlay uses it.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLUSTER_NAME="clinical-mlops"

for tool in kind kubectl docker; do
  if ! command -v "${tool}" > /dev/null 2>&1; then
    echo "[FAIL] ${tool} is not installed." >&2
    exit 1
  fi
done

if ! docker info > /dev/null 2>&1; then
  echo "[FAIL] Docker is not running." >&2
  exit 1
fi

if kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  echo "[FAIL] Cluster '${CLUSTER_NAME}' already exists. Delete it first: kind delete cluster --name ${CLUSTER_NAME}" >&2
  exit 1
fi

kind create cluster --name "${CLUSTER_NAME}" --config "${SCRIPT_DIR}/kind-config.yaml"
kubectl wait --for=condition=Ready nodes --all --timeout=300s

echo "[OK] Cluster ready. Next: scripts/generate-secrets.sh, create the Secrets, then scripts/deploy-all-layers.sh (see README.md)."
