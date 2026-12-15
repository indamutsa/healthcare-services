#!/usr/bin/env bash
# Deploy the canonical model-serving stack to a local kind cluster.
#
# Renders kubernetes-manifests/overlays/development with Kustomize. Spark,
# Airflow, Helm and rollout files under examples/ are not deployed by this script.
#
# Prerequisites: a kind cluster (kind-cluster/setup-kind.sh) and the four Secrets
# described in README.md, created in the target namespace.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GITOPS_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${GITOPS_DIR}/.." && pwd)"

CLUSTER_NAME="clinical-mlops"
EXPECTED_CONTEXT="kind-${CLUSTER_NAME}"
NAMESPACE="clinical-mlops-dev"
OVERLAY="${GITOPS_DIR}/kubernetes-manifests/overlays/development"
REQUIRED_SECRETS=(minio-credentials postgres-mlflow-credentials redis-credentials model-serving-credentials)
SKIP_IMAGE_BUILD="${SKIP_IMAGE_BUILD:-false}"

current_context="$(kubectl config current-context)"
if [[ "${current_context}" != "${EXPECTED_CONTEXT}" ]]; then
  echo "[FAIL] kubectl context is '${current_context}', expected '${EXPECTED_CONTEXT}'." >&2
  exit 1
fi

if [[ "${SKIP_IMAGE_BUILD}" != "true" ]]; then
  echo "[INFO] Building local images and loading them into kind..."
  docker build -t healthcare-model-serving:local "${REPO_ROOT}/applications/model-serving"
  docker build -t healthcare-mlflow:local -f "${GITOPS_DIR}/kubernetes-manifests/ml-pipeline/Dockerfile.mlflow" "${GITOPS_DIR}/kubernetes-manifests/ml-pipeline"
  kind load docker-image --name "${CLUSTER_NAME}" healthcare-model-serving:local healthcare-mlflow:local
fi

echo "[INFO] Creating namespace ${NAMESPACE}..."
kubectl apply -f "${OVERLAY}/namespace.yaml"

missing=()
for name in "${REQUIRED_SECRETS[@]}"; do
  if ! kubectl -n "${NAMESPACE}" get secret "${name}" > /dev/null 2>&1; then
    missing+=("${name}")
  fi
done
if (( ${#missing[@]} > 0 )); then
  echo "[FAIL] Missing Secrets in ${NAMESPACE}: ${missing[*]}" >&2
  echo "       Run scripts/generate-secrets.sh, then create them as shown in README.md." >&2
  exit 1
fi

echo "[INFO] Applying ${OVERLAY}..."
kubectl apply -k "${OVERLAY}"

for deployment in postgres-mlflow redis minio mlflow model-serving; do
  kubectl -n "${NAMESPACE}" rollout status "deployment/${deployment}" --timeout=300s
done

echo "[OK] Deployed. Reach the services with port-forward, for example:"
echo "  kubectl -n ${NAMESPACE} port-forward svc/model-serving 8000:8000"
echo "  kubectl -n ${NAMESPACE} port-forward svc/mlflow 5000:5000"
