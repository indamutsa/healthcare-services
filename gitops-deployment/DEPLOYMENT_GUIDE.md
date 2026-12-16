# Deployment guide

One route is supported: the Kustomize overlays under `kubernetes-manifests/overlays/`. [README.md](README.md) has the steps for kind, including creating the Secrets. This guide covers checks before applying, Argo CD, and troubleshooting. Nothing here records a test result; run each check yourself.

## Before applying

Render the overlay and read the output:

```bash
kubectl kustomize kubernetes-manifests/overlays/development
```

Check that:

- every object lands in the overlay's namespace (`clinical-mlops-dev`, `-staging` or `-production`);
- no `Secret` object appears (secrets come from `kubectl create secret` in development and from ExternalSecret resources in staging and production);
- each Deployment and Job has `runAsNonRoot`, `allowPrivilegeEscalation: false` and resource limits;
- object names are unique per kind (there is one `model-serving` and one `mlflow`).

Optional schema validation, if `kubeconform` is installed: `kubectl kustomize <overlay> | kubeconform -ignore-missing-schemas -`.

## After applying (development)

```bash
kubectl -n clinical-mlops-dev get pods
kubectl -n clinical-mlops-dev rollout status deployment/model-serving
kubectl -n clinical-mlops-dev port-forward svc/model-serving 8000:8000
curl http://localhost:8000/ready
```

`/ready` succeeds only after a model named `adverse-event-predictor` is registered in MLflow at stage `Production` (see `applications/model-serving/config.py`).

## Argo CD

Install Argo CD with the manifest for the version you choose, then apply the projects and one Application:

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f <argo-cd install manifest for your chosen version>
kubectl apply -f argocd/projects/projects.yaml
kubectl apply -f argocd/applications/development.yaml
```

Read the initial admin credential from the `argocd-initial-admin-secret` Secret in the `argocd` namespace and change it after the first login. Applications sync manually; sync from the Argo CD UI or CLI after reviewing the diff.

Each Application path must exist on the branch Argo CD tracks (`main`), so the overlay directories need to be merged first.

## Staging and production

- Install the External Secrets Operator and a `ClusterSecretStore` named `healthcare-aws`; the ExternalSecret resources in `kubernetes-manifests/infrastructure/external-secrets/secrets.yaml` document the keys each remote secret must hold.
- Set image names for the registry you use with `kustomize edit set image` in the overlay directory.
- The `clinical-ebs` StorageClass needs the EBS CSI driver in the cluster.

## Examples (not supported routes)

The following are reference material and are not applied by any script here: `examples/manifests/` (Kafka, Spark, Airflow, feature store, HPA, PDB, ingress, backups), `examples/helm-charts/`, `examples/scripts/`, `examples/workflows/`, `istio/`, `argo-rollouts/`. The Istio and rollout files target the Java clinical-data-gateway (`/api/clinical`, `/actuator/health`) and are not wired to the canonical stack. Validate any of them in a disposable cluster before adopting them.

## Troubleshooting

| Symptom | Check |
|---------|-------|
| Pods stay in `CreateContainerConfigError` | A required Secret is missing: `kubectl -n <ns> get secret`. |
| `ImagePullBackOff` or `ErrImageNeverPull` | On kind, run `scripts/deploy-all-layers.sh` to build and load the two local images. Elsewhere, set registry images. |
| PVC stays `Pending` | `kubectl get storageclass`; development uses kind's `standard`, staging and production use `clinical-ebs`. |
| Namespace rejects pods | The namespace enforces Pod Security `restricted`; read the event for the violated field. |
| `model-serving` never becomes ready | No model is registered in MLflow yet, or `MODEL_NAME` does not match the registered name. |

```bash
kubectl -n <namespace> get events --sort-by='.lastTimestamp'
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> logs deployment/model-serving
```
