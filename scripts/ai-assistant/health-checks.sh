#!/bin/bash
# AI Assistant (Level 9) health checks

run_ai_assistant_health_checks() {
    print_level_header 9 "Health checks"
    local service health
    local result=0

    for service in ${LEVEL_SERVICES[9]}; do
        if health=$(docker inspect --format '{{.State.Health.Status}}' "$service" 2>/dev/null) && [ "$health" = healthy ]; then
            echo -e "  ${GREEN}[OK]${NC} $service"
        else
            echo -e "  ${RED}[FAIL]${NC} $service (${health:-unavailable})"
            result=1
        fi
    done

    return "$result"
}
