#!/bin/sh
set -eu
umask 077

config_dir=/opt/data-prepper-config
pipeline_config=$(mktemp)

# Quote for YAML first, then escape the sed replacement.
password=$(printf '%s' "${OPENSEARCH_INITIAL_ADMIN_PASSWORD:?Set OPENSEARCH_INITIAL_ADMIN_PASSWORD}" |
    sed -e "s/'/''/g" -e 's/[\&|]/\\&/g')
sed "s|__OPENSEARCH_PASSWORD__|'$password'|" \
    "$config_dir/pipelines/logs-pipeline.yaml" \
    "$config_dir/pipelines/metrics-pipeline.yaml" > "$pipeline_config"

exec /usr/share/data-prepper/bin/data-prepper "$pipeline_config" \
    "$config_dir/config/data-prepper-config.yaml"
