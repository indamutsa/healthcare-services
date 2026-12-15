#!/bin/bash
# AI Assistant (Level 9) management

start_ai_assistant() {
    print_level_header 9 "Starting"
    docker_compose_up 9
    log_success "AI Assistant (Level 9) started"
}

stop_ai_assistant() {
    print_level_header 9 "Stopping"
    local -a services
    read -r -a services <<< "${LEVEL_SERVICE_NAMES[9]}"
    docker compose --profile "${LEVEL_PROFILES[9]}" stop "${services[@]}" clinical-rag-ingest
    log_success "AI Assistant (Level 9) stopped"
}

rebuild_ai_assistant() {
    print_level_header 9 "Rebuilding"
    docker compose --profile "${LEVEL_PROFILES[9]}" build --no-cache clinical-rag clinical-rag-mcp clinical-rag-ingest
    stop_ai_assistant
    start_infrastructure false
    start_ai_assistant
}

show_ai_assistant_status() {
    print_level_header 9 "Status"
    local service
    for service in ${LEVEL_SERVICES[9]}; do
        if check_service_running "$service"; then
            echo -e "  ${GREEN}[OK]${NC} $service"
        else
            echo -e "  ${RED}[FAIL]${NC} $service"
        fi
    done
    echo "Status: $(count_running_services 9)/$(count_total_services 9) services running"
}

show_ai_assistant_urls() {
    print_header "AI Assistant Service URLs"
    echo "  Clinical RAG API: http://localhost:8010"
    echo "  Clinical RAG MCP: http://localhost:8011/mcp"
    echo "  LiteLLM:          http://localhost:4010"
    echo "  Langfuse:         http://localhost:3100"
}

run_rag_ingest() {
    print_level_header 9 "Running ingest"
    docker compose run --rm clinical-rag-ingest
    log_success "Clinical RAG ingest completed"
}
