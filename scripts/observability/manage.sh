#!/bin/bash
#
# Observability/Monitoring (Level 6) Management Script for Clinical MLOps Platform
# Handles Prometheus, Grafana, OpenSearch, Data Prepper, log forwarder, and Filebeat services
#
# Note: Common utilities must be sourced before this script

set -e

# Level 6 Services
OBSERVABILITY_SERVICES=(
    "prometheus"
    "grafana"
    "opensearch"
    "opensearch-dashboards"
    "data-prepper"
    "log-forwarder"
    "filebeat"
    "monitoring-service"
)

# Verify every observability service is running; returns non-zero if any is not.
verify_observability_services() {
    local all_running=true
    local service
    for service in "${OBSERVABILITY_SERVICES[@]}"; do
        if check_service_running "$service"; then
            echo -e "  ${GREEN}[OK]${NC} $service is running"
        else
            echo -e "  ${RED}[FAIL]${NC} $service is not running"
            all_running=false
        fi
    done
    [ "$all_running" = true ]
}

# Start Observability Services
start_observability() {
    local rebuild="$1"

    print_level_header 6 "Starting"

    # Ensure Level 0 dependencies are running (infrastructure)
    log_info "Checking dependencies..."
    if ! check_level_running 0; then
        echo -e "  ${YELLOW}[WARN] Dependency: Level 0 (Infrastructure) not running${NC}"
        echo -e "  ${CYAN}-> Auto-starting Level 0...${NC}"
        echo ""
        start_infrastructure false || return $?
    fi

    # List services to start
    echo "  Services to start:"
    local service
    for service in "${OBSERVABILITY_SERVICES[@]}"; do
        if check_service_running "$service"; then
            if [ "$rebuild" = true ]; then
                echo -e "    - $service ${YELLOW}[RESTARTING]${NC}"
            else
                echo -e "    - $service ${GREEN}[ALREADY RUNNING]${NC}"
            fi
        else
            echo -e "    - $service ${BLUE}[STARTING]${NC}"
        fi
    done

    echo ""

    # Start services using docker compose
    log_info "Starting observability services..."

    if [ "$rebuild" = true ]; then
        docker compose --profile observability up -d --force-recreate || return $?
    else
        docker compose --profile observability up -d || return $?
    fi

    # Wait for services to be ready
    log_info "Waiting for observability services to be ready..."
    sleep 10

    if verify_observability_services; then
        log_success "Observability services started successfully"
    else
        log_error "Some observability services are not running"
        return 1
    fi

    echo ""
    show_observability_urls
    echo ""
}

# Stop Observability Services. Named volumes are always kept; use --reset to remove them.
stop_observability() {
    local remove_containers="$1"

    print_level_header 6 "Stopping"

    # List services to stop
    echo "  Services to stop:"
    local service
    for service in "${OBSERVABILITY_SERVICES[@]}"; do
        if check_service_running "$service"; then
            echo -e "    - $service ${YELLOW}[STOPPING]${NC}"
        else
            echo -e "    - $service ${GRAY}[NOT RUNNING]${NC}"
        fi
    done

    echo ""

    log_info "Stopping observability services..."
    docker compose --profile observability stop "${OBSERVABILITY_SERVICES[@]}" || return $?
    if [ "$remove_containers" = true ]; then
        docker compose --profile observability rm --force "${OBSERVABILITY_SERVICES[@]}" || return $?
    fi

    log_success "Observability services stopped successfully"
}

# Rebuild Observability Services (containers are recreated, volumes are kept)
rebuild_observability() {
    print_level_header 6 "Rebuilding"

    log_info "Rebuilding observability services..."
    docker compose --profile observability up -d --build --force-recreate || return $?

    # Wait for services to be ready
    log_info "Waiting for observability services to be ready..."
    sleep 15

    if verify_observability_services; then
        log_success "Observability services rebuilt and started successfully"
    else
        log_error "Some observability services are not running"
        return 1
    fi
}
