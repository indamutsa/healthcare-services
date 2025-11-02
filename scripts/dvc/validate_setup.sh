#!/bin/bash
set -euo pipefail

# DVC Setup Validation Script
# Validates that DVC is properly configured and operational

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}DVC Setup Validation${NC}"
echo -e "${CYAN}========================================${NC}"
echo ""

# Track results
PASSED=0
FAILED=0
WARNINGS=0

check_pass() {
    echo -e "${GREEN}✓ PASS${NC}: $1"
    ((PASSED++))
}

check_fail() {
    echo -e "${RED}✗ FAIL${NC}: $1"
    ((FAILED++))
}

check_warn() {
    echo -e "${YELLOW}⚠ WARN${NC}: $1"
    ((WARNINGS++))
}

# 1. Check DVC Installation
echo -e "${CYAN}1. Checking DVC installation...${NC}"
if /usr/bin/python3 -m dvc version &>/dev/null; then
    DVC_VERSION=$(/usr/bin/python3 -m dvc version 2>/dev/null | head -1 | awk '{print $3}')
    check_pass "DVC installed (version $DVC_VERSION)"
else
    check_fail "DVC not installed"
fi
echo ""

# 2. Check DVC initialization
echo -e "${CYAN}2. Checking DVC repository initialization...${NC}"
if [ -d ".dvc" ]; then
    check_pass "DVC repository initialized (.dvc/ exists)"
else
    check_fail "DVC repository not initialized"
fi
echo ""

# 3. Check DVC remote configuration
echo -e "${CYAN}3. Checking DVC remote configuration...${NC}"
if /usr/bin/python3 -m dvc remote list 2>/dev/null | grep -q "minio"; then
    check_pass "DVC remote 'minio' configured"

    # Check endpoint URL
    ENDPOINT=$(grep "endpointurl" .dvc/config | awk '{print $3}')
    if [ "$ENDPOINT" == "http://localhost:9000" ]; then
        check_pass "Endpoint URL: $ENDPOINT"
    else
        check_warn "Endpoint URL: $ENDPOINT (expected http://localhost:9000)"
    fi

    # Check credentials
    if grep -q "access_key_id" .dvc/config; then
        check_pass "Access credentials configured"
    else
        check_fail "Access credentials not configured"
    fi
else
    check_fail "DVC remote not configured"
fi
echo ""

# 4. Check MinIO availability
echo -e "${CYAN}4. Checking MinIO service...${NC}"
if docker ps --format '{{.Names}}' | grep -q "^minio$"; then
    check_pass "MinIO container running"

    # Check MinIO health
    if docker exec minio mc ls local/ &>/dev/null; then
        check_pass "MinIO accessible"

        # Check bucket exists
        if docker exec minio mc ls local/clinical-mlops &>/dev/null; then
            check_pass "Bucket 'clinical-mlops' exists"
        else
            check_fail "Bucket 'clinical-mlops' not found"
        fi
    else
        check_fail "MinIO not accessible"
    fi
else
    check_fail "MinIO container not running (start with: ./pipeline-manager.sh --start --level 0)"
fi
echo ""

# 5. Check data directory structure
echo -e "${CYAN}5. Checking data directory structure...${NC}"
REQUIRED_DIRS=("data/bronze" "data/silver" "data/gold" "data/features/offline" "data/features/online")
for dir in "${REQUIRED_DIRS[@]}"; do
    if [ -d "$dir" ]; then
        check_pass "Directory exists: $dir"
    else
        check_fail "Directory missing: $dir"
    fi
done
echo ""

# 6. Check DVC tracking files
echo -e "${CYAN}6. Checking DVC tracking files...${NC}"
DVC_COUNT=$(find data -name "*.dvc" -type f 2>/dev/null | wc -l)
if [ "$DVC_COUNT" -gt 0 ]; then
    check_pass "Found $DVC_COUNT DVC tracking files"

    # List tracking files
    echo -e "${CYAN}   Tracked datasets:${NC}"
    find data -name "*.dvc" -type f 2>/dev/null | while read -r dvc_file; do
        echo "     - $dvc_file"
    done
else
    check_warn "No DVC tracking files found (run versioning scripts to track data)"
fi
echo ""

# 7. Check DVC scripts
echo -e "${CYAN}7. Checking DVC utility scripts...${NC}"
REQUIRED_SCRIPTS=(
    "scripts/dvc/version_bronze.sh"
    "scripts/dvc/version_features.sh"
    "scripts/dvc/version_all_layers.sh"
    "scripts/dvc/create_snapshot.sh"
    "scripts/dvc/restore_snapshot.sh"
    "scripts/dvc/query_lineage.sh"
)
for script in "${REQUIRED_SCRIPTS[@]}"; do
    if [ -f "$script" ] && [ -x "$script" ]; then
        check_pass "Script exists and executable: $(basename $script)"
    elif [ -f "$script" ]; then
        check_warn "Script exists but not executable: $(basename $script)"
    else
        check_fail "Script missing: $script"
    fi
done
echo ""

# 8. Check DVC utilities integration
echo -e "${CYAN}8. Checking DVC utilities integration...${NC}"
if [ -f "scripts/dvc-utilities/commands.sh" ]; then
    check_pass "DVC utilities module exists"

    # Try sourcing it
    if source scripts/dvc-utilities/commands.sh 2>/dev/null; then
        check_pass "DVC utilities module can be sourced"
    else
        check_fail "DVC utilities module has errors"
    fi
else
    check_fail "DVC utilities module missing"
fi
echo ""

# 9. Check Airflow DAG
echo -e "${CYAN}9. Checking Airflow DAG for DVC automation...${NC}"
if [ -f "orchestration/airflow/dags/dvc_data_versioning.py" ]; then
    check_pass "DVC versioning DAG exists"

    # Check if it can be compiled
    if /usr/bin/python3 -m py_compile orchestration/airflow/dags/dvc_data_versioning.py 2>/dev/null; then
        check_pass "DVC versioning DAG compiles successfully"
    else
        check_fail "DVC versioning DAG has syntax errors"
    fi
else
    check_fail "DVC versioning DAG missing"
fi
echo ""

# 10. Test DVC connectivity (if MinIO is running)
echo -e "${CYAN}10. Testing DVC push/pull connectivity...${NC}"
if docker ps --format '{{.Names}}' | grep -q "^minio$"; then
    # Try to get DVC status
    if /usr/bin/python3 -m dvc status &>/dev/null; then
        check_pass "DVC can communicate with remote"

        # Check if data is in remote
        REMOTE_FILES=$(docker exec minio mc ls local/clinical-mlops/files/md5/ 2>/dev/null | wc -l || echo "0")
        if [ "$REMOTE_FILES" -gt 0 ]; then
            check_pass "Data found in remote storage ($REMOTE_FILES items)"
        else
            check_warn "No data in remote storage (run versioning scripts to upload)"
        fi
    else
        check_fail "DVC cannot communicate with remote"
    fi
else
    check_warn "Skipping connectivity test (MinIO not running)"
fi
echo ""

# Summary
echo -e "${CYAN}========================================${NC}"
echo -e "${CYAN}Validation Summary${NC}"
echo -e "${CYAN}========================================${NC}"
echo -e "${GREEN}Passed:${NC}   $PASSED"
echo -e "${RED}Failed:${NC}   $FAILED"
echo -e "${YELLOW}Warnings:${NC} $WARNINGS"
echo ""

if [ "$FAILED" -eq 0 ]; then
    echo -e "${GREEN}✓ DVC setup is valid and operational!${NC}"
    echo ""
    echo -e "${CYAN}Next Steps:${NC}"
    echo "  1. Generate sample data:"
    echo "     python3 scripts/dvc/generate_sample_data.py"
    echo ""
    echo "  2. Version the data:"
    echo "     ./scripts/dvc/version_all_layers.sh \$(date +%Y-%m-%d) all"
    echo ""
    echo "  3. Check DVC status:"
    echo "     source scripts/dvc-utilities/commands.sh && dvc_show_status"
    echo ""
    echo "  4. Start Airflow for automated versioning:"
    echo "     ./pipeline-manager.sh --start --level 5"
    exit 0
else
    echo -e "${RED}✗ DVC setup has issues that need to be resolved${NC}"
    echo ""
    echo -e "${CYAN}Common Fixes:${NC}"
    echo "  • Install DVC: pip install 'dvc[s3]' boto3 s3fs"
    echo "  • Initialize DVC: python3 -m dvc init"
    echo "  • Configure remote: python3 -m dvc remote add -d minio s3://clinical-mlops"
    echo "  • Start MinIO: ./pipeline-manager.sh --start --level 0"
    echo "  • Make scripts executable: chmod +x scripts/dvc/*.sh"
    exit 1
fi
