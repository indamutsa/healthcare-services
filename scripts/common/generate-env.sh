#!/usr/bin/env bash
# Create .env from .env.template and fill every empty secret with a random value.
# Values are written to .env only; nothing is printed. Existing non-empty values
# in .env are kept, so the script is safe to re-run.
#
# Usage: scripts/common/generate-env.sh [--force]
#   --force   regenerate .env from the template, discarding the current file

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TEMPLATE="$ROOT_DIR/.env.template"
TARGET="$ROOT_DIR/.env"

# Variables the operator must supply; never generated.
USER_SUPPLIED=" ANTHROPIC_API_KEY LANGFUSE_INIT_USER_EMAIL "

command -v openssl >/dev/null 2>&1 || { echo "openssl is required" >&2; exit 1; }

hex() { openssl rand -hex "$1"; }
fernet() { openssl rand -base64 32 | tr '+/' '-_'; }
# Meets the OpenSearch password policy: mixed case, digit, symbol.
strong() { printf 'Os%s-9%s' "$(hex 8)" "$(hex 8 | tr 'a-f' 'A-F')"; }

generate() {
    case "$1" in
        AIRFLOW_FERNET_KEY) fernet ;;
        LANGFUSE_ENCRYPTION_KEY) hex 32 ;;
        LANGFUSE_PUBLIC_KEY) printf 'pk-lf-%s' "$(hex 16)" ;;
        LANGFUSE_SECRET_KEY) printf 'sk-lf-%s' "$(hex 16)" ;;
        LITELLM_MASTER_KEY) printf 'sk-%s' "$(hex 16)" ;;
        OPENSEARCH_INITIAL_ADMIN_PASSWORD) strong ;;
        AIRFLOW_ADMIN_USER) printf 'airflow_admin' ;;
        GRAFANA_ADMIN_USER) printf 'grafana_admin' ;;
        LANGFUSE_INIT_USER_NAME) printf 'local_admin' ;;
        LANGFUSE_INIT_ORG_ID) printf 'clinical-mlops' ;;
        LANGFUSE_INIT_PROJECT_ID) printf 'clinical-rag' ;;
        *) hex 24 ;;
    esac
}

if [[ -e "$TARGET" && "${1:-}" != "--force" ]]; then
    source_file="$TARGET"
else
    source_file="$TEMPLATE"
fi

tmp="$(mktemp)"
umask 077

while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" =~ ^([A-Z][A-Z0-9_]*)=$ ]]; then
        name="${BASH_REMATCH[1]}"
        if [[ "$USER_SUPPLIED" == *" $name "* ]]; then
            printf '%s=\n' "$name" >> "$tmp"
        else
            printf '%s=%s\n' "$name" "$(generate "$name")" >> "$tmp"
        fi
    else
        printf '%s\n' "$line" >> "$tmp"
    fi
done < "$source_file"

mv "$tmp" "$TARGET"
chmod 600 "$TARGET"

echo "Wrote $TARGET (permissions 600)."
echo "Still to set by hand: ANTHROPIC_API_KEY and LANGFUSE_INIT_USER_EMAIL (only for the rag profile)."
