#!/bin/bash
#
# Observability Health Checks for Clinical MLOps Platform
# Provides detailed health monitoring for monitoring services.
# Every check returns non-zero on failure and run_observability_health_checks
# aggregates them, so the pipeline manager can fail the command.
#
# Note: Common utilities must be sourced before this script

set -e

PROMETHEUS_URL="http://127.0.0.1:9090"
GRAFANA_URL="http://127.0.0.1:3000"
OPENSEARCH_URL="https://127.0.0.1:9200"
DASHBOARDS_URL="http://127.0.0.1:5601"
DATA_PREPPER_URL="http://127.0.0.1:4900"
OBSERVABILITY_CURL_TIMEOUT=5

# Call OpenSearch with the admin password read from the running container, so the
# secret never appears on a command line. The certificate is self-signed.
opensearch_get() {
    local path="$1"
    local password
    password=$(docker exec opensearch printenv OPENSEARCH_INITIAL_ADMIN_PASSWORD 2>/dev/null) || return 1
    printf 'user = "admin:%s"\n' "$password" |
        curl -fksS --max-time "$OBSERVABILITY_CURL_TIMEOUT" -K - "${OPENSEARCH_URL}${path}"
}

# Detailed Prometheus checks
check_prometheus() {
    echo -e "${CYAN}Checking Prometheus...${NC}"

    if ! curl -fsS --max-time "$OBSERVABILITY_CURL_TIMEOUT" "$PROMETHEUS_URL/-/healthy" >/dev/null 2>&1; then
        echo -e "  ${RED}[FAIL]${NC} Health endpoint not responding"
        return 1
    fi

    local targets up_count total
    targets=$(curl -fsS --max-time "$OBSERVABILITY_CURL_TIMEOUT" "$PROMETHEUS_URL/api/v1/targets" 2>/dev/null) || {
        echo -e "  ${RED}[FAIL]${NC} Targets API not responding"
        return 1
    }
    total=$(echo "$targets" | jq -r '.data.activeTargets | length' 2>/dev/null || echo 0)
    up_count=$(echo "$targets" | jq -r '[.data.activeTargets[] | select(.health == "up")] | length' 2>/dev/null || echo 0)
    echo -e "  ${GREEN}[OK]${NC} Healthy; $up_count of $total scrape targets up"
    return 0
}

# Detailed Grafana checks
check_grafana() {
    echo -e "${CYAN}Checking Grafana...${NC}"

    if ! curl -fsS --max-time "$OBSERVABILITY_CURL_TIMEOUT" "$GRAFANA_URL/api/health" >/dev/null 2>&1; then
        echo -e "  ${RED}[FAIL]${NC} Health endpoint not responding"
        return 1
    fi
    echo -e "  ${GREEN}[OK]${NC} Health endpoint responding"
    return 0
}

# Detailed OpenSearch checks
check_opensearch() {
    echo -e "${CYAN}Checking OpenSearch...${NC}"

    local health status
    health=$(opensearch_get "/_cluster/health" 2>/dev/null) || {
        echo -e "  ${RED}[FAIL]${NC} Not responding (is the opensearch container running?)"
        return 1
    }
    status=$(echo "$health" | jq -r '.status' 2>/dev/null || echo unknown)
    if [ "$status" = "red" ] || [ "$status" = "unknown" ]; then
        echo -e "  ${RED}[FAIL]${NC} Cluster status: $status"
        return 1
    fi
    echo -e "  ${GREEN}[OK]${NC} Cluster status: $status"
    return 0
}

# Detailed OpenSearch Dashboards checks
check_opensearch_dashboards() {
    echo -e "${CYAN}Checking OpenSearch Dashboards...${NC}"

    if ! curl -fsS --max-time "$OBSERVABILITY_CURL_TIMEOUT" "$DASHBOARDS_URL/api/status" >/dev/null 2>&1; then
        echo -e "  ${RED}[FAIL]${NC} Status endpoint not responding"
        return 1
    fi
    echo -e "  ${GREEN}[OK]${NC} Status endpoint responding"
    return 0
}

# Data Prepper serves its management API on 4900 (published on 127.0.0.1:4900).
check_data_prepper() {
    echo -e "${CYAN}Checking Data Prepper...${NC}"

    if ! curl -fsS --max-time "$OBSERVABILITY_CURL_TIMEOUT" "$DATA_PREPPER_URL/list" >/dev/null 2>&1; then
        echo -e "  ${RED}[FAIL]${NC} Management API not responding on port 4900"
        return 1
    fi
    echo -e "  ${GREEN}[OK]${NC} Management API responding"
    return 0
}

# Log shippers have no HTTP endpoint; check the containers are running.
check_log_shippers() {
    echo -e "${CYAN}Checking log shippers...${NC}"

    local failed=0 service
    for service in log-forwarder filebeat; do
        if check_service_running "$service"; then
            echo -e "  ${GREEN}[OK]${NC} $service running"
        else
            echo -e "  ${RED}[FAIL]${NC} $service not running"
            failed=1
        fi
    done
    return "$failed"
}

# Level 6 entry point used by pipeline-manager.sh --health
run_observability_health_checks() {
    local failed=0
    local check
    for check in check_prometheus check_grafana check_opensearch check_opensearch_dashboards check_data_prepper check_log_shippers; do
        "$check" || failed=1
    done

    if [ "$failed" -ne 0 ]; then
        log_error "Observability health checks failed"
        return 1
    fi
    log_success "Observability health checks passed"
}

# Quick observability status for visualization
quick_observability_status() {
    echo -e "${CYAN}Observability Services Status:${NC}"

    local label check
    for label in "Prometheus:check_prometheus" "Grafana:check_grafana" "OpenSearch:check_opensearch" \
        "OpenSearch Dashboards:check_opensearch_dashboards" "Data Prepper:check_data_prepper" \
        "Log shippers:check_log_shippers"; do
        check="${label##*:}"
        if "$check" >/dev/null 2>&1; then
            echo -e "  ${GREEN}[OK]${NC} ${label%%:*}"
        else
            echo -e "  ${RED}[FAIL]${NC} ${label%%:*}"
        fi
    done
}

# Show observability URLs (all bound to loopback)
show_observability_urls() {
    echo -e "${CYAN}Observability URLs:${NC}"
    echo -e "  - Prometheus:     $PROMETHEUS_URL"
    echo -e "  - Grafana:        $GRAFANA_URL"
    echo -e "  - OpenSearch:     $OPENSEARCH_URL (self-signed certificate)"
    echo -e "  - OpenSearch Dashboards: $DASHBOARDS_URL"
    echo -e "  - Data Prepper:   $DATA_PREPPER_URL"
    echo -e "  Sign-in names and passwords are the values you set in .env."
}
