#!/usr/bin/env bash
# Generate random credentials for a local (kind) cluster.
#
# Writes one env file per Kubernetes Secret into gitops-deployment/.secrets/
# (git-ignored, mode 600). Values are never printed. Create the Secrets with:
#
#   kubectl -n clinical-mlops-dev create secret generic minio-credentials \
#     --from-env-file=.secrets/minio-credentials.env
#
# See ../README.md for the full list. Existing files are kept unless --force is given.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SECRETS_DIR="${SECRETS_DIR:-${SCRIPT_DIR}/../.secrets}"

MLFLOW_DB_USER="mlflow"
MLFLOW_DB_NAME="mlflow"

FORCE=false
if [[ "${1:-}" == "--force" ]]; then
  FORCE=true
fi

# Lowercase hex: safe in env files and accepted by the Redis startup check.
random_hex() {
  openssl rand -hex "$1"
}

umask 077
mkdir -p "${SECRETS_DIR}"
printf '*\n' > "${SECRETS_DIR}/.gitignore"

# Reads the file body from stdin.
write_env_file() {
  local name="$1"
  local target="${SECRETS_DIR}/${name}.env"
  if [[ -e "${target}" && "${FORCE}" != "true" ]]; then
    echo "[SKIP] ${target} exists (use --force to replace it)"
    cat > /dev/null
    return
  fi
  cat > "${target}"
  chmod 600 "${target}"
  echo "[OK] wrote ${target}"
}

MINIO_ACCESS_KEY="$(random_hex 10)"
MINIO_SECRET_KEY="$(random_hex 20)"
MLFLOW_DB_PW="$(random_hex 20)"
REDIS_PW="$(random_hex 20)"
MODEL_API_KEY="$(random_hex 24)"

write_env_file minio-credentials <<ENV
accessKey=${MINIO_ACCESS_KEY}
secretKey=${MINIO_SECRET_KEY}
ENV

write_env_file postgres-mlflow-credentials <<ENV
username=${MLFLOW_DB_USER}
password=${MLFLOW_DB_PW}
database=${MLFLOW_DB_NAME}
connection-string=postgresql://${MLFLOW_DB_USER}:${MLFLOW_DB_PW}@postgres-mlflow:5432/${MLFLOW_DB_NAME}
ENV

write_env_file redis-credentials <<ENV
password=${REDIS_PW}
ENV

write_env_file model-serving-credentials <<ENV
api-key=${MODEL_API_KEY}
ENV

echo "Secret values were written to ${SECRETS_DIR} and are not shown here."
echo "Next: create the Secrets with kubectl create secret generic --from-env-file (see README.md)."
