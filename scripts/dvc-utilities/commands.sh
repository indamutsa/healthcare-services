#!/bin/bash
# DVC Utilities Commands for Pipeline Manager
# Provides DVC versioning and lineage functionality

# Version data for a specific date and layer
dvc_version_data() {
    local date="$1"
    local layer="$2"  # bronze, silver, gold, features, or all

    echo "${GREEN}📦 Versioning $layer data for $date...${NC}"

    case "$layer" in
        bronze)
            ./scripts/dvc/version_bronze.sh "$date"
            ;;
        silver)
            ./scripts/dvc/version_all_layers.sh "$date" silver
            ;;
        gold)
            ./scripts/dvc/version_all_layers.sh "$date" gold
            ;;
        features)
            ./scripts/dvc/version_features.sh "$date"
            ;;
        all)
            ./scripts/dvc/version_all_layers.sh "$date" all
            ./scripts/dvc/version_features.sh "$date"
            ;;
        *)
            echo "${RED}❌ Invalid layer: $layer${NC}"
            echo "Valid layers: bronze, silver, gold, features, all"
            return 1
            ;;
    esac
}

# Create a snapshot of all data
dvc_create_snapshot() {
    local snapshot_name="$1"
    local description="$2"

    echo "${GREEN}📸 Creating snapshot: $snapshot_name...${NC}"
    ./scripts/dvc/create_snapshot.sh "$snapshot_name" "$description"
}

# Restore data from a snapshot
dvc_restore_snapshot() {
    local snapshot_name="$1"

    echo "${GREEN}🔄 Restoring snapshot: $snapshot_name...${NC}"
    ./scripts/dvc/restore_snapshot.sh "$snapshot_name"
}

# Query lineage for a model
dvc_query_lineage() {
    local mlflow_run_id="$1"

    echo "${GREEN}🔍 Querying lineage for MLflow run: $mlflow_run_id...${NC}"
    ./scripts/dvc/query_lineage.sh "$mlflow_run_id"
}

# Show DVC status
dvc_show_status() {
    echo "${GREEN}📊 DVC Status:${NC}"
    echo ""

    # Show DVC config
    echo "${CYAN}Remote Configuration:${NC}"
    /usr/bin/python3 -m dvc remote list -v
    echo ""

    # Show tracked files
    echo "${CYAN}Tracked Files:${NC}"
    local dvc_count=$(find data -name "*.dvc" -type f 2>/dev/null | wc -l)
    echo "  DVC files: $dvc_count"
    echo ""

    # Show data layers
    echo "${CYAN}Data Layers:${NC}"
    for layer in bronze silver gold features; do
        if [ -d "data/$layer" ]; then
            local layer_dvc=$(find "data/$layer" -name "*.dvc" -type f 2>/dev/null | wc -l)
            echo "  $layer: $layer_dvc DVC files"
        fi
    done
    echo ""

    # Show remote storage
    echo "${CYAN}Remote Storage (MinIO):${NC}"
    if docker ps --format '{{.Names}}' | grep -q "^minio$"; then
        local file_count=$(docker exec minio mc ls local/clinical-mlops/files/md5/ 2>/dev/null | grep -c "^" || echo "0")
        echo "  Status: ✓ Running"
        echo "  Files in remote: $file_count directories"
    else
        echo "  Status: ✗ Not running"
    fi
}

# Push data to remote
dvc_push() {
    echo "${GREEN}📤 Pushing data to DVC remote (MinIO)...${NC}"
    /usr/bin/python3 -m dvc push
    echo "${GREEN}✓ Push complete${NC}"
}

# Pull data from remote
dvc_pull() {
    local target="${1:-}"

    echo "${GREEN}📥 Pulling data from DVC remote (MinIO)...${NC}"
    if [ -n "$target" ]; then
        /usr/bin/python3 -m dvc pull "$target"
    else
        /usr/bin/python3 -m dvc pull
    fi
    echo "${GREEN}✓ Pull complete${NC}"
}

# Show DVC help
dvc_show_help() {
    cat << EOF
${CYAN}DVC (Data Version Control) Utilities${NC}

${GREEN}Available Commands:${NC}
  --dvc-version-data [DATE] [LAYER]   Version data for specific layer
                                       Layers: bronze, silver, gold, features, all
                                       Example: --dvc-version-data 2025-10-30 bronze

  --dvc-create-snapshot [NAME] [DESC]  Create a snapshot of all data
                                       Example: --dvc-create-snapshot baseline "Initial dataset"

  --dvc-restore-snapshot [NAME]        Restore from a snapshot
                                       Example: --dvc-restore-snapshot baseline

  --dvc-query-lineage [RUN_ID]         Query data lineage for MLflow run
                                       Example: --dvc-query-lineage abc123def456

  --dvc-status                         Show DVC status and configuration

  --dvc-push                           Push data to DVC remote (MinIO)

  --dvc-pull [TARGET]                  Pull data from DVC remote
                                       Example: --dvc-pull data/bronze/clinical_vitals/date=2025-10-30.dvc

${GREEN}Common Workflows:${NC}

  ${CYAN}1. Daily Data Versioning:${NC}
     ./pipeline-manager.sh --dvc-version-data \$(date +%Y-%m-%d) all

  ${CYAN}2. Create Baseline Snapshot:${NC}
     ./pipeline-manager.sh --dvc-create-snapshot prod-baseline "Production baseline"

  ${CYAN}3. Check Data Status:${NC}
     ./pipeline-manager.sh --dvc-status

  ${CYAN}4. Query Model Lineage:${NC}
     ./pipeline-manager.sh --dvc-query-lineage <mlflow-run-id>

${YELLOW}Note:${NC} DVC requires MinIO (Level 0) to be running for push/pull operations.
      Start infrastructure: ./pipeline-manager.sh --start --level 0

EOF
}
