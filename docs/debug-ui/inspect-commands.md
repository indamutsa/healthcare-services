# Inspecting Services Without Auto-Opening Browsers

All inspection commands avoid launching browser windows by design. Use the following CLI snippets to check system health.

## Docker Compose
```bash
# List running services with associated levels
./pipeline-manager.sh --summary --level all
```

## Port-Forward Examples
```bash
# Kubeflow Pipelines (manual port-forward)
kubectl port-forward svc/ml-pipelines-ui -n kubeflow 8080:80

# ArgoCD HTTPS console
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

## Curl Checks
```bash
# Clinical Gateway health
curl -s http://localhost:8001/health | jq

# Prometheus query without opening UI
curl -s 'http://localhost:9090/api/v1/query?query=up' | jq
```

## Logs & Metrics
```bash
# Tail Spark logs
./pipeline-manager.sh --logs --level 2

# Stream EvidentlyAI drift events
kubectl logs deploy/evidently-service -n observability -f
```

Document new inspection commands here as the platform evolves.
