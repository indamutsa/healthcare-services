"""
Kubeflow Pipeline Component: KServe Progressive Deployment
Deploys models to KServe with Argo Rollouts for progressive delivery
"""

from typing import NamedTuple


def kserve_progressive_deploy(
    model_uri: str,
    deployment_name: str,
    model_version: str,
    canary_percentage: int = 10,
    analysis_interval: str = "60s",
    kserve_namespace: str = "kserve-system",
    rollout_namespace: str = "clinical-mlops",
):
    """
    Deploy model to KServe with progressive delivery using Argo Rollouts

    Args:
        model_uri: URI of the model to deploy
        deployment_name: Name for the deployment
        model_version: Version of the model
        canary_percentage: Initial traffic percentage for canary
        analysis_interval: Interval for analysis
        kserve_namespace: KServe namespace
        rollout_namespace: Argo Rollouts namespace

    Returns:
        Tuple of (endpoint_url, rollout_status, canary_url)
    """
    import json
    import yaml
    import subprocess
    from collections import namedtuple

    print(f"Starting progressive deployment for: {deployment_name}")
    print(f"Model URI: {model_uri}")
    print(f"Model Version: {model_version}")
    print(f"Canary Percentage: {canary_percentage}%")

    # Create KServe InferenceService for canary
    canary_service = {
        "apiVersion": "serving.kserve.io/v1beta1",
        "kind": "InferenceService",
        "metadata": {
            "name": f"{deployment_name}-canary",
            "namespace": kserve_namespace,
            "labels": {
                "model-version": model_version,
                "deployed-by": "kubeflow-pipeline",
                "deployment-type": "canary"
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
                "resources": {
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
                "maxReplicas": 2
            }
        }
    }

    # Create Argo Rollout for progressive delivery
    rollout_manifest = {
        "apiVersion": "argoproj.io/v1alpha1",
        "kind": "Rollout",
        "metadata": {
            "name": f"{deployment_name}-rollout",
            "namespace": rollout_namespace,
            "labels": {
                "model-name": deployment_name,
                "model-version": model_version
            }
        },
        "spec": {
            "replicas": 3,
            "strategy": {
                "canary": {
                    "steps": [
                        {
                            "setWeight": canary_percentage
                        },
                        {
                            "pause": {
                                "duration": analysis_interval
                            }
                        },
                        {
                            "setWeight": 50
                        },
                        {
                            "pause": {
                                "duration": analysis_interval
                            }
                        },
                        {
                            "setWeight": 100
                        }
                    ]
                }
            },
            "selector": {
                "matchLabels": {
                    "app": deployment_name
                }
            },
            "template": {
                "metadata": {
                    "labels": {
                        "app": deployment_name,
                        "model-version": model_version
                    }
                },
                "spec": {
                    "containers": [
                        {
                            "name": "model-predictor",
                            "image": "kserve/sklearnserver:v0.10.0",
                            "env": [
                                {
                                    "name": "STORAGE_URI",
                                    "value": model_uri
                                },
                                {
                                    "name": "MODEL_NAME",
                                    "value": deployment_name
                                }
                            ],
                            "resources": {
                                "requests": {
                                    "cpu": "200m",
                                    "memory": "512Mi"
                                },
                                "limits": {
                                    "cpu": "1000m",
                                    "memory": "2Gi"
                                }
                            }
                        }
                    ]
                }
            }
        }
    }

    try:
        # Deploy canary service
        canary_yaml = yaml.dump(canary_service)
        print(f"Deploying canary service...")
        
        result = subprocess.run(
            ["kubectl", "apply", "-f", "-", "-n", kserve_namespace],
            input=canary_yaml.encode(),
            capture_output=True,
            check=True
        )
        print(f"Canary deployment successful: {result.stdout.decode()}")

        # Deploy Argo Rollout
        rollout_yaml = yaml.dump(rollout_manifest)
        print(f"Deploying Argo Rollout...")
        
        result = subprocess.run(
            ["kubectl", "apply", "-f", "-", "-n", rollout_namespace],
            input=rollout_yaml.encode(),
            capture_output=True,
            check=True
        )
        print(f"Rollout deployment successful: {result.stdout.decode()}")

        # Get endpoints
        canary_endpoint = f"http://{deployment_name}-canary.{kserve_namespace}.svc.cluster.local"
        rollout_endpoint = f"http://{deployment_name}-rollout.{rollout_namespace}.svc.cluster.local"
        
        print(f"Canary endpoint: {canary_endpoint}")
        print(f"Rollout endpoint: {rollout_endpoint}")
        
        rollout_status = "in_progress"
        
    except subprocess.CalledProcessError as e:
        print(f"Progressive deployment failed: {e.stderr.decode()}")
        canary_endpoint = f"http://model-serving:8000/v1/models/{deployment_name}/predict"
        rollout_endpoint = canary_endpoint
        rollout_status = "failed"
        print(f"Falling back to FastAPI endpoint: {canary_endpoint}")

    print(f"Progressive deployment completed")
    print(f"Canary Endpoint: {canary_endpoint}")
    print(f"Rollout Endpoint: {rollout_endpoint}")
    print(f"Status: {rollout_status}")

    outputs = namedtuple('Outputs', ['endpoint_url', 'rollout_status', 'canary_url'])
    return outputs(rollout_endpoint, rollout_status, canary_endpoint)


if __name__ == '__main__':
    result = kserve_progressive_deploy(
        model_uri="models:/clinical_trial_predictor/1",
        deployment_name="clinical-predictor",
        model_version="v1"
    )
    print(f"Progressive deployment complete: {result}")