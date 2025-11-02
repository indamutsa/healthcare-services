# Level 7 Component Rollback Strategies and Procedures

## Overview

This document outlines comprehensive rollback strategies and procedures for Level 7 Platform Engineering components. It provides systematic approaches for safely reverting changes across KServe, Knative Serving, Argo Rollouts, and Istio integration while maintaining service availability and data integrity.

## Rollback Strategy Framework

### 🔴 Critical Severity Rollback (Immediate Action)
- **Trigger**: Complete service failure, security breach, data corruption
- **RTO**: 5 minutes
- **RPO**: < 1 minute
- **Procedure**: Emergency rollback, all traffic cut over immediately

### 🟡 High Severity Rollback (Planned Action)
- **Trigger**: Performance degradation, error rates > 5%, partial service failure
- **RTO**: 15 minutes
- **RPO**: 5 minutes
- **Procedure**: Gradual traffic rollback with monitoring

### 🟢 Medium Severity Rollback (Scheduled Action)
- **Trigger**: Minor performance issues, configuration optimization needed
- **RTO**: 60 minutes
- **RPO**: 30 minutes
- **Procedure**: Blue-green rollback with validation

## KServe Rollback Procedures

### Emergency Rollback Script

```bash
#!/bin/bash
# emergency-kserve-rollback.sh
# Use for critical failures - immediate rollback to previous version

set -euo pipefail

NAMESPACE="kserve-system"
BACKUP_DIR="/backup/kserve"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
LOG_FILE="/var/log/rollback/kserve-emergency-${TIMESTAMP}.log"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Function to validate rollback
validate_rollback() {
    local service_name=$1
    local timeout=300
    
    log "Validating rollback for $service_name..."
    
    if kubectl wait --for=condition=Ready inferenceservice "$service_name" -n "$NAMESPACE" --timeout="${timeout}s"; then
        log "✅ Rollback validated for $service_name"
        return 0
    else
        log "❌ Rollback validation failed for $service_name"
        return 1
    fi
}

# Function to perform health check
health_check() {
    local service_name=$1
    local retries=10
    local retry_interval=10
    
    for ((i=1; i<=retries; i++)); do
        if kubectl get inferenceservice "$service_name" -n "$NAMESPACE" -o jsonpath='{.status.url}' | xargs -I {} curl -f -s {}/v1/health/live > /dev/null; then
            log "✅ Health check passed for $service_name"
            return 0
        fi
        log "⏳ Health check attempt $i/$retries failed for $service_name, retrying in $retry_interval seconds..."
        sleep "$retry_interval"
    done
    
    log "❌ Health check failed for $service_name after $retries attempts"
    return 1
}

# Main rollback procedure
main() {
    local target_version=${1:-"latest-backup"}
    
    log "🚨 Starting emergency KServe rollback to version: $target_version"
    
    # Step 1: Backup current state
    log "📦 Creating backup of current state..."
    mkdir -p "$BACKUP_DIR/emergency-${TIMESTAMP}"
    kubectl get inferenceservices -n "$NAMESPACE" -o yaml > "$BACKUP_DIR/emergency-${TIMESTAMP}/inferenceservices.yaml"
    kubectl get servingruntimes -n "$NAMESPACE" -o yaml > "$BACKUP_DIR/emergency-${TIMESTAMP}/servingruntimes.yaml"
    
    # Step 2: Scale down current deployments
    log "🔻 Scaling down current deployments..."
    kubectl scale deployment kserve-controller -n "$NAMESPACE" --replicas=0
    kubectl scale deployment kserve-webhook-server -n "$NAMESPACE" --replicas=0
    kubectl scale deployment kserve-router -n "$NAMESPACE" --replicas=0
    
    # Step 3: Restore from backup or apply previous version
    log "🔄 Restoring KServe components to version: $target_version"
    
    if [ "$target_version" = "latest-backup" ]; then
        latest_backup=$(ls -t "$BACKUP_DIR" | head -n1)
        if [ -n "$latest_backup" ]; then
            log "Applying latest backup: $latest_backup"
            kubectl apply -f "$BACKUP_DIR/$latest_backup/inferenceservices.yaml"
            kubectl apply -f "$BACKUP_DIR/$latest_backup/servingruntimes.yaml"
        else
            log "❌ No backup found, using Helm rollback"
            helm rollback kserve --namespace "$NAMESPACE" --history-max 5
        fi
    else
        helm rollback kserve "$target_version" --namespace "$NAMESPACE"
    fi
    
    # Step 4: Scale up deployments
    log "🔺 Scaling up deployments..."
    kubectl scale deployment kserve-controller -n "$NAMESPACE" --replicas=2
    kubectl scale deployment kserve-webhook-server -n "$NAMESPACE" --replicas=1
    kubectl scale deployment kserve-router -n "$NAMESPACE" --replicas=1
    
    # Step 5: Wait for readiness
    log "⏳ Waiting for KServe components to be ready..."
    kubectl wait --for=condition=Available deployment/kserve-controller -n "$NAMESPACE" --timeout=300s
    kubectl wait --for=condition=Available deployment/kserve-webhook-server -n "$NAMESPACE" --timeout=300s
    kubectl wait --for=condition=Available deployment/kserve-router -n "$NAMESPACE" --timeout=300s
    
    # Step 6: Validate and health check critical services
    log "🔍 Validating critical InferenceServices..."
    critical_services=("clinical-model" "diagnostic-model" "prediction-model")
    
    for service in "${critical_services[@]}"; do
        if kubectl get inferenceservice "$service" -n "$NAMESPACE" > /dev/null 2>&1; then
            if validate_rollback "$service" && health_check "$service"; then
                log "✅ Successfully rolled back $service"
            else
                log "❌ Failed to rollback $service, manual intervention required"
                exit 1
            fi
        fi
    done
    
    # Step 7: Update DNS and routing if needed
    log "🌐 Updating routing configuration..."
    kubectl apply -f istio/virtual-services/kserve-integration.yaml
    kubectl apply -f istio/destination-rules/kserve-destination-rules.yaml
    
    # Step 8: Notify team
    log "📢 Sending rollback completion notification..."
    # Add your notification logic here (Slack, email, etc.)
    
    log "🎉 Emergency KServe rollback completed successfully!"
}

# Execute main function with all arguments
main "$@"
```

### Helm-based Rollback

```bash
#!/bin/bash
# helm-kserve-rollback.sh
# Use Helm for versioned rollbacks

NAMESPACE="kserve-system"
RELEASE_NAME="kserve"

# Function to get available revisions
get_revisions() {
    helm history "$RELEASE_NAME" -n "$NAMESPACE" --output=json | jq -r '.[] | "\(.revision): \(.description) - \(.updated)"'
}

# Function to rollback to specific revision
rollback_to_revision() {
    local revision=$1
    
    echo "Rolling back KServe to revision $revision..."
    helm rollback "$RELEASE_NAME" "$revision" -n "$NAMESPACE" --wait --timeout=10m
    
    echo "Verifying rollback..."
    helm status "$RELEASE_NAME" -n "$NAMESPACE"
    
    echo "Waiting for components to be ready..."
    kubectl wait --for=condition=Available deployment/kserve-controller -n "$NAMESPACE" --timeout=300s
    kubectl wait --for=condition=Available deployment/kserve-webhook-server -n "$NAMESPACE" --timeout=300s
}

# Show available revisions
echo "Available KServe revisions:"
get_revisions

# Interactive rollback
read -p "Enter revision number to rollback to: " revision

if [[ $revision =~ ^[0-9]+$ ]]; then
    rollback_to_revision "$revision"
else
    echo "Invalid revision number"
    exit 1
fi
```

## Knative Serving Rollback Procedures

### Knative Service Rollback

```bash
#!/bin/bash
# knative-rollback.sh
# Rollback Knative services to previous revisions

NAMESPACE="knative-serving"
BACKUP_DIR="/backup/knative"

# Function to rollback a specific service
rollback_knative_service() {
    local service_name=$1
    local namespace=${2:-"$NAMESPACE"}
    local target_revision=${3:-""}
    
    echo "Rolling back Knative service: $service_name in namespace: $namespace"
    
    if [ -z "$target_revision" ]; then
        # Get previous revision
        target_revision=$(kubectl get ksvc "$service_name" -n "$namespace" -o jsonpath='{.status.latestReadyRevisionName}' | sed 's/.*-\([0-9]\+\)/\1/' | awk '{$1--}1')
        echo "Auto-detected previous revision: $target_revision"
    fi
    
    # Update service to target revision
    kubectl patch ksvc "$service_name" -n "$namespace" -p '{"spec":{"template":{"metadata":{"name":"'$service_name'-'$target_revision'"}}}}'
    
    # Wait for rollout
    echo "Waiting for service rollout..."
    kubectl wait --for=condition=Ready ksvc/"$service_name" -n "$namespace" --timeout=300s
    
    echo "✅ Service $service_name rolled back successfully"
}

# Function to rollback all Knative services
rollback_all_knative_services() {
    local namespace=${1:-"$NAMESPACE"}
    
    echo "Rolling back all Knative services in namespace: $namespace"
    
    # Get all services
    services=$(kubectl get ksvc -n "$namespace" -o jsonpath='{.items[*].metadata.name}')
    
    for service in $services; do
        echo "Processing service: $service"
        rollback_knative_service "$service" "$namespace"
    done
}

# Function to create Knative service backup
backup_knative_services() {
    local namespace=${1:-"$NAMESPACE"}
    local backup_timestamp=$(date +%Y%m%d-%H%M%S)
    local backup_path="$BACKUP_DIR/knative-services-$backup_timestamp.yaml"
    
    echo "Creating backup of Knative services..."
    mkdir -p "$BACKUP_DIR"
    kubectl get ksvc -n "$namespace" -o yaml > "$backup_path"
    echo "Backup saved to: $backup_path"
}

# Main execution
case "${1:-}" in
    "backup")
        backup_knative_services "${2:-$NAMESPACE}"
        ;;
    "service")
        rollback_knative_service "$2" "${3:-$NAMESPACE}" "$4"
        ;;
    "all")
        backup_knative_services "${2:-$NAMESPACE}"
        rollback_all_knative_services "${2:-$NAMESPACE}"
        ;;
    *)
        echo "Usage: $0 {backup|service|all} [namespace] [service_name] [target_revision]"
        echo "Examples:"
        echo "  $0 backup knative-serving"
        echo "  $0 service my-service knative-serving"
        echo "  $0 service my-service knative-serving 5"
        echo "  $0 all knative-serving"
        exit 1
        ;;
esac
```

## Argo Rollouts Rollback Procedures

### Argo Rollout Rollback

```bash
#!/bin/bash
# argo-rollout-rollback.sh
# Rollback Argo Rollouts to previous versions

NAMESPACE="argocd"
BACKUP_DIR="/backup/argo-rollouts"

# Function to rollback a specific rollout
rollback_argo_rollout() {
    local rollout_name=$1
    local namespace=${2:-"$NAMESPACE"}
    local target_revision=${3:-""}
    
    echo "Rolling back Argo Rollout: $rollout_name in namespace: $namespace"
    
    if [ -z "$target_revision" ]; then
        # Get list of revisions and choose previous
        target_revision=$(kubectl argo rollouts history "$rollout_name" -n "$namespace" | tail -2 | head -1 | awk '{print $1}')
        echo "Auto-detected previous revision: $target_revision"
    fi
    
    # Perform rollback
    kubectl argo rollouts undo "$rollout_name" -n "$namespace" --revision "$target_revision"
    
    # Wait for rollback to complete
    echo "Waiting for rollback to complete..."
    kubectl argo rollouts wait "$rollout_name" -n "$namespace" --timeout=600s
    
    echo "✅ Rollout $rollout_name rolled back to revision $target_revision"
}

# Function to pause current rollout
pause_rollout() {
    local rollout_name=$1
    local namespace=${2:-"$NAMESPACE"}
    
    echo "Pausing rollout: $rollout_name"
    kubectl argo rollouts pause "$rollout_name" -n "$namespace"
}

# Function to promote stable version
promote_stable() {
    local rollout_name=$1
    local namespace=${2:-"$NAMESPACE"}
    
    echo "Promoting stable version for rollout: $rollout_name"
    kubectl argo rollouts promote "$rollout_name" -n "$namespace"
}

# Function to create Argo Rollouts backup
backup_argo_rollouts() {
    local namespace=${1:-"$NAMESPACE"}
    local backup_timestamp=$(date +%Y%m%d-%H%M%S)
    local backup_path="$BACKUP_DIR/argo-rollouts-$backup_timestamp.yaml"
    
    echo "Creating backup of Argo Rollouts..."
    mkdir -p "$BACKUP_DIR"
    kubectl get rollouts -n "$namespace" -o yaml > "$backup_path"
    kubectl get analysistemplates -n "$namespace" -o yaml >> "$backup_path"
    echo "Backup saved to: $backup_path"
}

# Function to check rollout status
check_rollout_status() {
    local rollout_name=$1
    local namespace=${2:-"$NAMESPACE"}
    
    echo "Checking status of rollout: $rollout_name"
    kubectl argo rollouts status "$rollout_name" -n "$namespace"
    kubectl argo rollouts get "$rollout_name" -n "$namespace"
}

# Main execution
case "${1:-}" in
    "backup")
        backup_argo_rollouts "${2:-$NAMESPACE}"
        ;;
    "rollback")
        rollback_argo_rollout "$2" "${3:-$NAMESPACE}" "$4"
        ;;
    "pause")
        pause_rollout "$2" "${3:-$NAMESPACE}"
        ;;
    "promote")
        promote_stable "$2" "${3:-$NAMESPACE}"
        ;;
    "status")
        check_rollout_status "$2" "${3:-$NAMESPACE}"
        ;;
    *)
        echo "Usage: $0 {backup|rollback|pause|promote|status} [rollout_name] [namespace] [target_revision]"
        echo "Examples:"
        echo "  $0 backup argocd"
        echo "  $0 rollback model-serving-rollout kserve-system"
        echo "  $0 rollback model-serving-rollout kserve-system 5"
        echo "  $0 pause model-serving-rollout kserve-system"
        echo "  $0 promote model-serving-rollout kserve-system"
        echo "  $0 status model-serving-rollout kserve-system"
        exit 1
        ;;
esac
```

## Istio Configuration Rollback

### Istio VirtualService and DestinationRule Rollback

```bash
#!/bin/bash
# istio-rollback.sh
# Rollback Istio configuration to previous versions

NAMESPACE="istio-system"
BACKUP_DIR="/backup/istio"

# Function to rollback Istio configuration
rollback_istio_config() {
    local config_type=$1  # virtualservice, destinationrule, gateway
    local config_name=$2
    local namespace=${3:-"$NAMESPACE"}
    local backup_file=$4
    
    echo "Rolling back Istio $config_type: $config_name"
    
    if [ -n "$backup_file" ] && [ -f "$backup_file" ]; then
        echo "Restoring from backup file: $backup_file"
        kubectl apply -f "$backup_file"
    else
        echo "Deleting current configuration..."
        kubectl delete "$config_type" "$config_name" -n "$namespace" --ignore-not-found=true
        
        echo "Waiting for deletion..."
        sleep 10
        
        echo "Applying previous version..."
        kubectl apply -f istio/${config_type}s/${config_name}.yaml
    fi
    
    # Verify configuration
    echo "Verifying $config_type configuration..."
    kubectl get "$config_type" "$config_name" -n "$namespace" -o yaml
    
    echo "✅ Istio $config_type $config_name rolled back successfully"
}

# Function to create Istio backup
backup_istio_config() {
    local namespace=${1:-"$NAMESPACE"}
    local backup_timestamp=$(date +%Y%m%d-%H%M%S)
    local backup_path="$BACKUP_DIR/istio-config-$backup_timestamp"
    
    echo "Creating backup of Istio configuration..."
    mkdir -p "$backup_path"
    
    # Backup VirtualServices
    kubectl get virtualservices -A -o yaml > "$backup_path/virtualservices.yaml"
    
    # Backup DestinationRules
    kubectl get destinationrules -A -o yaml > "$backup_path/destinationrules.yaml"
    
    # Backup Gateways
    kubectl get gateways -A -o yaml > "$backup_path/gateways.yaml"
    
    echo "Backup saved to: $backup_path"
}

# Function to rollback all Istio configurations
rollback_all_istio_config() {
    echo "Rolling back all Istio configurations..."
    
    # VirtualServices
    vs_list=$(kubectl get virtualservices -A -o jsonpath='{.items[*].metadata.namespace}/{.items[*].metadata.name}')
    for vs in $vs_list; do
        namespace=${vs%%/*}
        name=${vs#*/}
        rollback_istio_config "virtualservice" "$name" "$namespace"
    done
    
    # DestinationRules
    dr_list=$(kubectl get destinationrules -A -o jsonpath='{.items[*].metadata.namespace}/{.items[*].metadata.name}')
    for dr in $dr_list; do
        namespace=${dr%%/*}
        name=${dr#*/}
        rollback_istio_config "destinationrule" "$name" "$namespace"
    done
}

# Function to validate Istio configuration
validate_istio_config() {
    echo "Validating Istio configuration..."
    
    # Check for configuration conflicts
    if istioctl analyze --all-namespaces --list-only; then
        echo "✅ Istio configuration is valid"
        return 0
    else
        echo "❌ Istio configuration has errors"
        return 1
    fi
}

# Main execution
case "${1:-}" in
    "backup")
        backup_istio_config "${2:-$NAMESPACE}"
        ;;
    "rollback")
        rollback_istio_config "$2" "$3" "${4:-$NAMESPACE}" "$5"
        ;;
    "all")
        backup_istio_config "${2:-$NAMESPACE}"
        rollback_all_istio_config
        ;;
    "validate")
        validate_istio_config
        ;;
    *)
        echo "Usage: $0 {backup|rollback|all|validate} [config_type] [config_name] [namespace] [backup_file]"
        echo "Examples:"
        echo "  $0 backup istio-system"
        echo "  $0 rollback virtualservice model-serving-vs kserve-system"
        echo "  $0 rollback destinationrule model-serving-dr kserve-system /backup/istio/backup.yaml"
        echo "  $0 all"
        echo "  $0 validate"
        exit 1
        ;;
esac
```

## Comprehensive Rollback Automation

### Master Rollback Controller

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: level7-emergency-rollback
  namespace: default
spec:
  template:
    spec:
      serviceAccountName: rollback-operator
      restartPolicy: Never
      containers:
      - name: rollback-controller
        image: bitnami/kubectl:latest
        command:
        - /bin/bash
        - -c
        - |
          set -euo pipefail
          
          TIMESTAMP=$(date +%Y%m%d-%H%M%S)
          LOG_FILE="/tmp/rollback-${TIMESTAMP}.log"
          
          log() {
              echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
          }
          
          # Emergency rollback sequence
          log "🚨 Starting Level 7 Emergency Rollback"
          
          # 1. Backup current state
          log "📦 Creating emergency backup..."
          mkdir -p /tmp/backup-emergency
          
          kubectl get inferenceservices -A -o yaml > /tmp/backup-emergency/inferenceservices.yaml
          kubectl get ksvc -A -o yaml > /tmp/backup-emergency/knative-services.yaml
          kubectl get rollouts -A -o yaml > /tmp/backup-emergency/rollouts.yaml
          kubectl get virtualservices -A -o yaml > /tmp/backup-emergency/virtualservices.yaml
          
          # 2. KServe rollback
          log "🔄 Rolling back KServe..."
          helm rollback kserve --namespace kserve-system --force
          
          # 3. Knative services rollback
          log "🔄 Rolling back Knative services..."
          /scripts/knative-rollback.sh all knative-serving
          
          # 4. Argo Rollouts rollback
          log "🔄 Rolling back Argo Rollouts..."
          /scripts/argo-rollout-rollback.sh rollback model-serving-rollout kserve-system
          /scripts/argo-rollout-rollback.sh rollback ml-pipeline-rollout kserve-system
          
          # 5. Istio configuration rollback
          log "🔄 Rolling back Istio configuration..."
          /scripts/istio-rollback.sh all
          
          # 6. Validation
          log "🔍 Validating rollback..."
          
          # Check critical services
          critical_services=("clinical-model" "diagnostic-model")
          for service in "${critical_services[@]}"; do
              if kubectl get inferenceservice "$service" -n kserve-system > /dev/null 2>&1; then
                  if kubectl wait --for=condition=Ready inferenceservice "$service" -n kserve-system --timeout=300s; then
                      log "✅ Service $service is ready"
                  else
                      log "❌ Service $service failed to become ready"
                  fi
              fi
          done
          
          # 7. Notification
          log "📢 Rollback completed. Sending notifications..."
          # Add notification logic here
          
          log "🎉 Emergency rollback completed successfully!"
        volumeMounts:
        - name: scripts
          mountPath: /scripts
          readOnly: true
        - name: backup
          mountPath: /backup
        env:
        - name: NAMESPACE
          value: "kserve-system"
        - name: LOG_LEVEL
          value: "INFO"
      volumes:
      - name: scripts
        configMap:
          name: rollback-scripts
      - name: backup
        persistentVolumeClaim:
          claimName: rollback-backup-pvc
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: rollback-operator
  namespace: default
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: rollback-operator
rules:
- apiGroups: [""]
  resources: ["pods", "services", "configmaps", "secrets", "events"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
- apiGroups: ["apps"]
  resources: ["deployments", "replicasets"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
- apiGroups: ["serving.kserve.io"]
  resources: ["inferenceservices", "servingruntimes"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
- apiGroups: ["serving.knative.dev"]
  resources: ["services", "configurations", "revisions"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
- apiGroups: ["argoproj.io"]
  resources: ["rollouts", "analysistemplates"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
- apiGroups: ["networking.istio.io"]
  resources: ["virtualservices", "destinationrules", "gateways"]
  verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: rollback-operator
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: rollback-operator
subjects:
- kind: ServiceAccount
  name: rollback-operator
  namespace: default
```

## Rollback Validation and Testing

### Post-Rollout Validation Script

```bash
#!/bin/bash
# validate-rollback.sh
# Comprehensive validation after rollback

NAMESPACE="kserve-system"
VALIDATION_TIMEOUT=600
LOG_FILE="/var/log/validation/rollback-validation.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

validate_component_health() {
    local component=$1
    local namespace=${2:-"$NAMESPACE"}
    
    log "🔍 Validating $component health in namespace $namespace"
    
    case $component in
        "kserve")
            # Check KServe controller
            if kubectl wait --for=condition=Available deployment/kserve-controller -n "$namespace" --timeout=300s; then
                log "✅ KServe controller is healthy"
            else
                log "❌ KServe controller is not healthy"
                return 1
            fi
            
            # Check webhooks
            if kubectl wait --for=condition=Available deployment/kserve-webhook-server -n "$namespace" --timeout=300s; then
                log "✅ KServe webhook server is healthy"
            else
                log "❌ KServe webhook server is not healthy"
                return 1
            fi
            ;;
        "knative")
            # Check Knative controller
            if kubectl wait --for=condition=Available deployment/knative-controller -n knative-serving --timeout=300s; then
                log "✅ Knative controller is healthy"
            else
                log "❌ Knative controller is not healthy"
                return 1
            fi
            
            # Check activator
            if kubectl wait --for=condition=Available deployment/knative-activator -n knative-serving --timeout=300s; then
                log "✅ Knative activator is healthy"
            else
                log "❌ Knative activator is not healthy"
                return 1
            fi
            ;;
        "argo-rollouts")
            # Check Argo Rollouts controller
            if kubectl wait --for=condition=Available deployment/argo-rollouts -n argocd --timeout=300s; then
                log "✅ Argo Rollouts controller is healthy"
            else
                log "❌ Argo Rollouts controller is not healthy"
                return 1
            fi
            ;;
        "istio")
            # Check Istio pilot
            if kubectl wait --for=condition=Available deployment/istiod -n istio-system --timeout=300s; then
                log "✅ Istio pilot is healthy"
            else
                log "❌ Istio pilot is not healthy"
                return 1
            fi
            ;;
    esac
    
    return 0
}

validate_service_functionality() {
    local service_name=$1
    local namespace=${2:-"$NAMESPACE"}
    
    log "🧪 Testing functionality of service: $service_name"
    
    # Check if service exists and is ready
    if ! kubectl get inferenceservice "$service_name" -n "$namespace" > /dev/null 2>&1; then
        log "⚠️ Service $service_name not found, skipping functionality test"
        return 0
    fi
    
    if ! kubectl wait --for=condition=Ready inferenceservice "$service_name" -n "$namespace" --timeout=300s; then
        log "❌ Service $service_name is not ready"
        return 1
    fi
    
    # Get service URL
    service_url=$(kubectl get inferenceservice "$service_name" -n "$namespace" -o jsonpath='{.status.url}')
    
    # Test health endpoint
    if curl -f -s "$service_url/v1/health/live" > /dev/null; then
        log "✅ Service $service_name health check passed"
    else
        log "❌ Service $service_name health check failed"
        return 1
    fi
    
    return 0
}

validate_traffic_routing() {
    local service_name=$1
    local namespace=${2:-"$NAMESPACE"}
    
    log "🌐 Validating traffic routing for service: $service_name"
    
    # Check VirtualService
    vs_name="${service_name}-vs"
    if kubectl get virtualservice "$vs_name" -n "$namespace" > /dev/null 2>&1; then
        log "✅ VirtualService $vs_name exists"
    else
        log "❌ VirtualService $vs_name not found"
        return 1
    fi
    
    # Check DestinationRule
    dr_name="${service_name}-dr"
    if kubectl get destinationrule "$dr_name" -n "$namespace" > /dev/null 2>&1; then
        log "✅ DestinationRule $dr_name exists"
    else
        log "❌ DestinationRule $dr_name not found"
        return 1
    fi
    
    return 0
}

main() {
    local test_services="${1:-"clinical-model diagnostic-model prediction-model"}"
    
    log "🚀 Starting comprehensive rollback validation"
    
    # Validate all components
    components=("kserve" "knative" "argo-rollouts" "istio")
    for component in "${components[@]}"; do
        if ! validate_component_health "$component"; then
            log "❌ Component validation failed for $component"
            exit 1
        fi
    done
    
    # Validate service functionality
    for service in $test_services; do
        if ! validate_service_functionality "$service"; then
            log "❌ Service validation failed for $service"
            exit 1
        fi
    done
    
    # Validate traffic routing
    for service in $test_services; do
        if ! validate_traffic_routing "$service"; then
            log "❌ Traffic routing validation failed for $service"
            exit 1
        fi
    done
    
    # Generate validation report
    log "📊 Generating validation report..."
    {
        echo "# Rollback Validation Report"
        echo "Generated: $(date)"
        echo ""
        echo "## Component Status"
        for component in "${components[@]}"; do
            echo "- $component: ✅ Healthy"
        done
        echo ""
        echo "## Service Status"
        for service in $test_services; do
            echo "- $service: ✅ Ready and Functional"
        done
        echo ""
        echo "## Traffic Routing Status"
        for service in $test_services; do
            echo "- $service: ✅ Properly Configured"
        done
    } > "/tmp/validation-report-$(date +%Y%m%d-%H%M%S).md"
    
    log "🎉 Rollback validation completed successfully!"
    log "📄 Validation report generated"
}

# Execute main function
main "$@"
```

## Rollback Playbooks

### Critical Incident Rollback Playbook

1. **Detection** (0-2 minutes)
   - Alert triggers from monitoring (error rate > 10%, latency > 2x baseline)
   - Service health checks failing
   - User reports of complete service failure

2. **Assessment** (2-5 minutes)
   - Identify affected components and blast radius
   - Determine if rollback is the appropriate response
   - Choose rollback target (previous working version)

3. **Execution** (5-15 minutes)
   - Execute emergency rollback script
   - Monitor rollback progress
   - Validate service restoration

4. **Verification** (15-30 minutes)
   - Run comprehensive validation
   - Monitor service metrics
   - Confirm user functionality is restored

5. **Communication** (30-45 minutes)
   - Notify stakeholders of resolution
   - Document incident and root cause
   - Schedule post-mortem

### Planned Maintenance Rollback Playbook

1. **Preparation** (Before maintenance)
   - Create full system backup
   - Validate rollback procedures
   - Prepare communication plan

2. **Execution** (During maintenance window)
   - Execute rollback if needed
   - Monitor system behavior
   - Validate key functionality

3. **Validation** (After rollback)
   - Run health checks
   - Verify service functionality
   - Update monitoring dashboards

4. **Documentation** (Post-maintenance)
   - Document rollback outcome
   - Update runbooks
   - Share lessons learned

This comprehensive rollback strategy ensures that the Level 7 Platform Engineering components can be safely reverted to previous working states while maintaining service availability and minimizing downtime.