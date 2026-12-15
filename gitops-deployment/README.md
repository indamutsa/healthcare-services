# Level 7: Kubernetes and GitOps

This directory deploys one stack to Kubernetes with Kustomize: the model-serving path (MLflow, model serving, Redis, PostgreSQL, MinIO). Everything else here is either supporting configuration for that route or an example kept for reference.

Status: the manifests were written to render with `kubectl kustomize`, and no render or cluster run is recorded in this repository. Render an overlay and review the output before applying it. Terraform and the examples have not been validated.

## Canonical route

```text
kubernetes-manifests/
  infrastructure/            MinIO (+ bucket Job), PostgreSQL for MLflow, Redis
    external-secrets/        ExternalSecret resources (staging and production only)
  ml-pipeline/               MLflow server, model-serving Deployment and Services
  base/                      infrastructure + ml-pipeline + network policies
  overlays/
    development/             kind: namespace with Pod Security labels, kind "standard" storage
    staging/                 + ExternalSecrets, gp3 StorageClass, registry images
    production/              same shape as staging, own namespace
  storage/
    local/                   kind profile (uses the built-in "standard" class)
    aws/                     EBS gp3 StorageClass "clinical-ebs"
security/network-policies/   default deny, DNS, and the allowed service paths
argocd/                      one AppProject and one Application per overlay
kind-cluster/                kind config and setup script
terraform/                   AWS VPC, EKS, RDS, ElastiCache, S3 (sketch, see below)
```

What the overlays render:

| Overlay | Namespace | Secrets | Storage |
|---------|-----------|---------|---------|
| development | `clinical-mlops-dev` | created by hand with `kubectl` (below) | kind `standard` |
| staging | `clinical-mlops-staging` | ExternalSecret resources | `clinical-ebs` (gp3) |
| production | `clinical-mlops-production` | ExternalSecret resources | `clinical-ebs` (gp3) |

Every namespace carries Pod Security Admission labels (`restricted`, enforce, audit and warn). Every workload runs as non-root, with `allowPrivilegeEscalation: false`, all capabilities dropped, a read-only root filesystem, a `RuntimeDefault` seccomp profile and resource limits. Network policies deny all traffic and allow only DNS, MLflow to PostgreSQL and MinIO, model serving to MLflow and Redis, and clients labelled `model-serving-client: "true"` to model serving. The namespace comes from each overlay, so the policies apply in the namespace being deployed.

Model serving reads `MODEL_NAME`, `MLFLOW_TRACKING_URI`, `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD` and `MODEL_API_KEY`, as defined in `applications/model-serving/config.py`. It needs a registered model named `adverse-event-predictor` in the MLflow registry; until training has registered one, its startup probe keeps failing.

## Local deployment on kind

Prerequisites: Docker, `kind`, `kubectl`, `openssl`.

```bash
cd gitops-deployment

# 1. Create the cluster
./kind-cluster/setup-kind.sh

# 2. Generate random credentials into .secrets/ (git-ignored, values are not printed)
./scripts/generate-secrets.sh

# 3. Create the namespace and the four Secrets (names only below; values come from the files)
kubectl apply -f kubernetes-manifests/overlays/development/namespace.yaml
kubectl -n clinical-mlops-dev create secret generic minio-credentials \
  --from-env-file=.secrets/minio-credentials.env
kubectl -n clinical-mlops-dev create secret generic postgres-mlflow-credentials \
  --from-env-file=.secrets/postgres-mlflow-credentials.env
kubectl -n clinical-mlops-dev create secret generic redis-credentials \
  --from-env-file=.secrets/redis-credentials.env
kubectl -n clinical-mlops-dev create secret generic model-serving-credentials \
  --from-env-file=.secrets/model-serving-credentials.env

# 4. Build the two local images, load them into kind and apply the development overlay
./scripts/deploy-all-layers.sh
```

Secret keys the workloads expect:

| Secret | Keys |
|--------|------|
| `minio-credentials` | `accessKey`, `secretKey` |
| `postgres-mlflow-credentials` | `username`, `password`, `database`, `connection-string` |
| `redis-credentials` | `password` (lowercase hex) |
| `model-serving-credentials` | `api-key`, `admin-api-key` (optional; enables model reload) |

To render without a cluster: `kubectl kustomize kubernetes-manifests/overlays/development`.

## Staging and production

The overlays reference ExternalSecret resources (`external-secrets.io/v1beta1`) that read the keys `clinical-mlops/<secret-name>` through a `ClusterSecretStore` named `healthcare-aws`. Install the External Secrets Operator and create that store first. The base images are the local `:local` builds with `imagePullPolicy: Never`; the staging and production overlays switch the pull policy to `IfNotPresent`, and you set registry image names with `kustomize edit set image` before syncing.

## Argo CD

`argocd/projects/projects.yaml` defines three AppProjects (`clinical-mlops-dev`, `-staging`, `-production`), each limited to its own namespace and to the resource kinds the overlay renders. `argocd/applications/` has one Application per overlay, pointing at `https://github.com/indamutsa/healthcare-services.git`, branch `main`. Applications have no automated sync.

```bash
kubectl apply -f argocd/projects/projects.yaml
kubectl apply -f argocd/applications/development.yaml
```

## Terraform

`terraform/` describes an AWS VPC, EKS cluster and node group, RDS PostgreSQL, ElastiCache Redis and an S3 bucket. It is a sketch and has not been validated:

- The EKS endpoint is private by default. To enable the public endpoint set `cluster_endpoint_public_access = true` and list explicit CIDRs in `public_access_cidrs`; `0.0.0.0/0` is rejected.
- The RDS master credential is managed by RDS in Secrets Manager. The Redis auth token has no default; pass it with `TF_VAR_redis_auth_token`.
- Route tables and NAT are not defined, so private nodes cannot reach the internet or the EKS API until they are added. Provide `kubernetes_version` explicitly.
- Backend settings come from `terraform init -backend-config=...`.

## Examples and archive

These are kept for reference and are not part of the route above. Each file starts with a one-line note.

| Path | Content |
|------|---------|
| `examples/manifests/` | Kafka, Spark, Airflow, feature store, S3 variants, HPA, PDB, ingress, backups, LocalStack |
| `examples/helm-charts/` | Umbrella chart; the layer charts have values but few templates |
| `examples/scripts/` | Earlier setup and deployment scripts |
| `examples/workflows/` | Earlier GitHub Actions workflows (not executed by GitHub from here) |
| `examples/docs/` | Storage design notes |
| `istio/`, `argo-rollouts/` | Mesh and rollout examples for the Java clinical-data-gateway and model serving |
| `security/snyk-config/`, `security/trivy-config/` | Scanner configuration examples |
| `kubernetes-manifests/orchestration/airflow-secrets.yaml` | ExternalSecret example for Airflow |
| `archive/` | Retired per-layer Argo CD Applications |
| `localstack/` | LocalStack integration (see its own document) |

## Checks

Without a cluster, these are the useful checks: render each overlay with `kubectl kustomize`, review the output, and validate it with a schema validator such as `kubeconform`. A disposable kind cluster is the next step before any shared environment. Record outcomes where you run them; this repository does not claim any.
