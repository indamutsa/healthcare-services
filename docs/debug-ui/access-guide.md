# Access Guide for Dashboards

Follow these steps to access observability dashboards without triggering automatic browser launches.

## MinIO Console
```bash
kubectl port-forward svc/minio-console -n data-plane 9001:9001
open http://localhost:9001    # optional, run manually when ready
```
Credentials: `minioadmin / minioadmin`

## Spark Master UI
- Ensure Level 2 is running: `./pipeline-manager.sh --start --level 2`
- Visit `http://localhost:8080` manually in your browser if you need the UI.

## Grafana
```bash
./pipeline-manager.sh --start --level 6
kubectl port-forward svc/grafana -n observability 3000:3000
```
Credentials: `admin / admin`

## EvidentlyAI
- Endpoint: `http://localhost:8086`
- Dashboards list monitored models and drift reports used by Airflow/Kubeflow automation.

## ArgoCD
```bash
kubectl port-forward svc/argocd-server -n argocd 8080:443
```
- Access manually at `https://localhost:8080`
- Login with SSO or admin credentials stored in the platform secret store.

Always close port-forward sessions when you finish, especially in shared environments.
