"""
Kubeflow Pipeline Component: Model Deployment
Deploys models to KServe serving infrastructure with progressive delivery
"""

from typing import NamedTuple


def deploy_model(
    model_uri: str,
    deployment_name: str,
    deployment_target: str = "production",
    replicas: int = 2,
    resources = None,
    kserve_namespace: str = "kserve-system",
):
    """
    Deploy a model to KServe serving infrastructure

    Args:
        model_uri: URI of the model to deploy
        deployment_name: Name for the deployment
        deployment_target: Target environment (staging/production)
        replicas: Number of replicas
        resources: Resource requests/limits
        kserve_namespace: KServe namespace

    Returns:
        Tuple of (endpoint_url, deployment_status)
    """
    import json
    import yaml
    import subprocess
    from collections import namedtuple

    print(f"Deploying model to KServe: {deployment_name}")
    print(f"Model URI: {model_uri}")
    print(f"Target: {deployment_target}")
    print(f"Replicas: {replicas}")
    print(f"KServe Namespace: {kserve_namespace}")
    print(f"Resources: {json.dumps(resources or {}, indent=2)}")

    # Create KServe InferenceService manifest
    inference_service = {
        "apiVersion": "serving.kserve.io/v1beta1",
        "kind": "InferenceService",
        "metadata": {
            "name": deployment_name,
            "namespace": kserve_namespace,
            "labels": {
                "model-version": "latest",
                "deployed-by": "kubeflow-pipeline",
                "deployment-target": deployment_target
            }
        },
        "spec": {
            "predictor": {
                "model": {
                    "modelFormat": {
                        "name": "sklearn"
                    },
                    "runtime": "kserve-mlflow",
                    "protocolVersion": "v1",
                    "storageUri": model_uri
                },
                "resources": resources or {
                    "requests": {
                        "cpu": "200m",
                        "memory": "512Mi"
                    },
                    "limits": {
                        "cpu": "1000m",
                        "memory": "2Gi"
                    }
                },
                "minReplicas": 1,
                "maxReplicas": replicas
            }
        }
    }

    # Convert to YAML and apply
    manifest_yaml = yaml.dump(inference_service)
    print(f"KServe InferenceService manifest:\n{manifest_yaml}")

    try:
        # Apply KServe InferenceService
        result = subprocess.run(
            ["kubectl", "apply", "-f", "-", "-n", kserve_namespace],
            input=manifest_yaml.encode(),
            capture_output=True,
            check=True
        )
        print(f"KServe deployment successful: {result.stdout.decode()}")
        
        # Wait for deployment to be ready
        wait_result = subprocess.run(
            ["kubectl", "wait", "--for=condition=ready", 
             f"inferenceservice/{deployment_name}", "-n", kserve_namespace,
             "--timeout=300s"],
            capture_output=True
        )
        
        if wait_result.returncode == 0:
            deployment_status = "ready"
            # Get the endpoint URL
            endpoint_result = subprocess.run(
                ["kubectl", "get", "inferenceservice", deployment_name, 
                 "-n", kserve_namespace, "-o", "jsonpath={.status.url}"],
                capture_output=True,
                text=True
            )
            endpoint_url = endpoint_result.stdout.strip()
            print(f"KServe endpoint ready: {endpoint_url}")
        else:
            deployment_status = "pending"
            endpoint_url = f"http://{deployment_name}.{kserve_namespace}.svc.cluster.local"
            print(f"KServe deployment pending, fallback URL: {endpoint_url}")
            
    except subprocess.CalledProcessError as e:
        print(f"KServe deployment failed: {e.stderr.decode()}")
        deployment_status = "failed"
        endpoint_url = f"http://model-serving:8000/v1/models/{deployment_name}/predict"
        print(f"Falling back to FastAPI endpoint: {endpoint_url}")

    print(f"Model deployment completed")
    print(f"Endpoint: {endpoint_url}")
    print(f"Status: {deployment_status}")

    outputs = namedtuple('Outputs', ['endpoint_url', 'deployment_status'])
    return outputs(endpoint_url, deployment_status)


if __name__ == '__main__':
    result = deploy_model(
        model_uri="models:/clinical_trial_predictor/1",
        deployment_name="clinical-predictor-v1"
    )
    print(f"Deployment complete: {result}")