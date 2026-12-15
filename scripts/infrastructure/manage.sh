#!/bin/bash
#
# Infrastructure Layer (Level 0) Management
# Orchestrates: MinIO, PostgreSQL, Redis, Kafka, Zookeeper
#
# Note: Common utilities (config.sh, utils.sh, validation.sh) must be sourced before this script

# Get the directory of this script
INFRA_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Source infrastructure-specific scripts
source "${INFRA_SCRIPT_DIR}/init-minio.sh"
source "${INFRA_SCRIPT_DIR}/init-postgres.sh"
source "${INFRA_SCRIPT_DIR}/init-kafka.sh"
source "${INFRA_SCRIPT_DIR}/health-checks.sh"

# --- Infrastructure Management Functions ---

# Start infrastructure services
start_infrastructure() {
    local force_recreate=${1:-false}

    print_level_header 0 "Starting"

    # Check if already running
    if check_level_running 0 && [ "$force_recreate" != true ]; then
        log_info "Infrastructure is already running"
        echo ""
        echo "Services:"
        for service in ${LEVEL_SERVICES[0]}; do
            if check_service_running "$service"; then
                echo -e "  ${GREEN}[OK]${NC} $service"
            fi
        done
        return 0
    fi

    # List services to start
    echo "  Services to start:"
    for service in ${LEVEL_SERVICES[0]}; do
        if check_service_running "$service"; then
            if [ "$force_recreate" = true ]; then
                echo -e "    - $service ${YELLOW}[RESTARTING]${NC}"
            else
                echo -e "    - $service ${GREEN}[ALREADY RUNNING]${NC}"
            fi
        else
            echo -e "    - $service ${BLUE}[STARTING]${NC}"
        fi
    done

    # Add minio-setup to the list
    echo -e "    - minio-setup ${BLUE}[STARTING]${NC}"
    echo ""

    # Start services using docker compose
    docker_compose_up 0 "$force_recreate"

    echo ""
    echo -e "  ${GREEN}[OK] Level 0 started${NC}"
}

# Stop infrastructure services
stop_infrastructure() {
    print_level_header 0 "Stopping"
    docker_compose_down 0
}

# Restart infrastructure services
restart_infrastructure() {
    print_level_header 0 "Restarting"
    
    log_info "Restarting infrastructure..."
    stop_infrastructure
    sleep 5
    start_infrastructure false
    
    log_success "Infrastructure (Level 0) restarted successfully"
}

# Rebuild infrastructure from scratch
rebuild_infrastructure() {
    print_header "Rebuilding Infrastructure (Level 0)"
    
    echo -e "${YELLOW}This will:${NC}"
    echo "  1. Stop all infrastructure services"
    echo "  2. Rebuild all images"
    echo "  3. Force recreate all containers"
    echo ""
    
    # Stop services
    log_info "Step 1: Stopping services..."
    stop_infrastructure
    
    # Build images
    log_info "Step 2: Building images..."
    docker_compose_build 0
    
    # Start with force recreate
    log_info "Step 3: Starting with force recreate..."
    start_infrastructure true
    
    log_success "Infrastructure rebuild complete"
}

# Show infrastructure status
show_infrastructure_status() {
    print_level_header 0 "Status"
    
    local services="${LEVEL_SERVICES[0]}"
    local running_count=$(count_running_services 0)
    local total_count=$(count_total_services 0)
    
    echo "Services:"
    for service in $services; do
        if check_service_running "$service"; then
            echo -e "  ${GREEN}[OK]${NC} $service"
        else
            echo -e "  ${RED}[FAIL]${NC} $service"
        fi
    done
    
    echo ""
    echo "Status: $running_count/$total_count services running"
    
    if [ "$running_count" -eq "$total_count" ]; then
        echo -e "${GREEN}[OK] Infrastructure is running${NC}"
    elif [ "$running_count" -gt 0 ]; then
        echo -e "${YELLOW}[WARN] Infrastructure is partially running${NC}"
    else
        echo -e "${RED}[FAIL] Infrastructure is stopped${NC}"
    fi
}

# Show service URLs
show_service_urls() {
    print_header "Infrastructure Service URLs"

    echo "Access your infrastructure services:"
    echo ""

    if check_service_running "minio"; then
        echo -e "  ${GREEN}[OK]${NC} MinIO Console:      http://127.0.0.1:9001"
        echo "    Sign in with MINIO_ACCESS_KEY / MINIO_SECRET_KEY from .env"
        echo ""
    fi

    if check_service_running "kafka-ui"; then
        echo -e "  ${GREEN}[OK]${NC} Kafka UI:           http://127.0.0.1:8090"
        echo ""
    fi

    if check_service_running "redis-insight"; then
        echo -e "  ${GREEN}[OK]${NC} Redis Insight:      http://127.0.0.1:5540"
        echo ""
    fi

    if check_service_running "postgres-mlflow"; then
        echo -e "  ${GREEN}[OK]${NC} PostgreSQL MLflow:  127.0.0.1:5432"
        echo "    Database: mlflow"
        echo "    Username: mlflow (password: POSTGRES_MLFLOW_PASSWORD in .env)"
        echo ""
    fi

    if check_service_running "postgres-airflow"; then
        echo -e "  ${GREEN}[OK]${NC} PostgreSQL Airflow: 127.0.0.1:5433"
        echo "    Database: airflow"
        echo "    Username: airflow (password: POSTGRES_AIRFLOW_PASSWORD in .env)"
        echo ""
    fi

    echo -e "${CYAN}Tip:${NC} Use these URLs to access and monitor your infrastructure"
}

# --- Export Functions ---
export -f start_infrastructure
export -f stop_infrastructure
export -f restart_infrastructure
export -f rebuild_infrastructure
export -f show_infrastructure_status
export -f show_service_urls