# LocalStack Integration Guide

## Overview

This setup pairs MinIO with LocalStack for local development and testing of AWS-compatible services:

- **MinIO** (port `9000`): Provides S3-compatible object storage.
- **LocalStack** (port `4566`): Emulates non-S3 AWS services locally (SQS, SNS, DynamoDB, Secrets Manager, CloudWatch Logs, Kinesis, EventBridge, SSM, IAM/STS, KMS, ECR, Step Functions). Lambda is not enabled because it needs host Docker access.

## Architecture

```text
+-------------------------------------------------------------------+
|                     CLINICAL MLOPS PLATFORM                       |
|                   Local AWS-Compatible Stack                      |
+-------------------------------------------------------------------+

+-------------------------+       +---------------------------------+
| MinIO (Port 9000)       |       | LocalStack (Port 4566)          |
+-------------------------+       +---------------------------------+
| S3 Buckets:             |       | SQS:         event/work queues  |
|  - mlflow-artifacts     |       | SNS:         alert topics       |
|  - model-artifacts      |       | DynamoDB:    metadata tables    |
|  - feature-store        |       | Secrets Mgr: API keys, creds    |
|  - airflow-logs         |       | CloudWatch:  log groups         |
|  - training-data        |       | Kinesis:     event streams      |
|  - backups              |       | EventBridge: scheduled events   |
|  - kubernetes-volumes   |       | SSM:         parameter store    |
|                         |       | IAM / STS / KMS / ECR           |
+-------------------------+       +---------------------------------+
```

## Services Enabled

Configured in `localstack/docker-compose.yml` (`SERVICES=sqs,sns,dynamodb,secretsmanager,ssm,cloudwatch,logs,events,kinesis,stepfunctions,iam,sts,kms,ecr`):

| Service | Purpose |
|---------|---------|
| SQS | Event and async processing queues |
| SNS | Pub/sub notifications and model alerts |
| DynamoDB | Model metadata, feature registry, prediction cache, experiment tracking |
| Secrets Manager | Local API keys and database secret storage |
| CloudWatch / Logs | Application and audit log groups |
| Kinesis | Event and prediction streams |
| EventBridge | Event routing and scheduled rules |
| SSM | Configuration parameters |
| IAM / STS | Local role and policy testing |
| KMS | Encryption key emulation |
| ECR | Local container registry emulation |

S3 is handled by MinIO rather than LocalStack.

## Quick Start

### 1. Start LocalStack with Docker Compose

```bash
cd gitops-deployment/localstack
docker compose up -d

# Check container status and logs
docker compose ps
docker compose logs -f localstack
```

### 2. Deploy LocalStack in Kubernetes

```bash
kubectl apply -f examples/manifests/localstack.yaml
kubectl wait --for=condition=ready pod -l app=localstack -n clinical-mlops --timeout=300s
kubectl logs -f deployment/localstack -n clinical-mlops

# Forward port for local CLI access
kubectl port-forward -n clinical-mlops svc/localstack 4566:4566
```

### 3. Initialize Local Resources

```bash
cd gitops-deployment/localstack
bash init-scripts/01-create-resources.sh
```

### 4. Verify Resources

```bash
export AWS_ACCESS_KEY_ID=<any-non-empty-value>
export AWS_SECRET_ACCESS_KEY=<any-non-empty-value>
export AWS_DEFAULT_REGION=us-east-1
export AWS_ENDPOINT_URL=http://localhost:4566

aws sqs list-queues --endpoint-url="$AWS_ENDPOINT_URL"
aws dynamodb list-tables --endpoint-url="$AWS_ENDPOINT_URL"
aws secretsmanager list-secrets --endpoint-url="$AWS_ENDPOINT_URL"
```

## Integration Examples

### 1. Send a Message to SQS

```python
import os

import boto3

sqs = boto3.client(
    "sqs",
    endpoint_url="http://localstack:4566",
    region_name="us-east-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)

queue_url = "http://localstack:4566/000000000000/clinical-events-queue"
response = sqs.send_message(
    QueueUrl=queue_url,
    MessageBody='{"patient_id": "12345", "event": "new_visit"}',
)

print(f"Message ID: {response['MessageId']}")
```

### 2. Store Model Metadata in DynamoDB

```python
from datetime import datetime
import os

import boto3

dynamodb = boto3.resource(
    "dynamodb",
    endpoint_url="http://localstack:4566",
    region_name="us-east-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)

table = dynamodb.Table("model-metadata")
table.put_item(
    Item={
        "model_id": "clinical-risk-model",
        "version": "v1.2.3",
        "timestamp": int(datetime.now().timestamp()),
        "accuracy": 0.95,
        "s3_path": "s3://model-artifacts/production/v1.2.3/",
        "status": "production",
    }
)

print("Model metadata stored")
```

### 3. Retrieve a Secret from Secrets Manager

```python
import json
import os

import boto3

secretsmanager = boto3.client(
    "secretsmanager",
    endpoint_url="http://localstack:4566",
    region_name="us-east-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)

response = secretsmanager.get_secret_value(SecretId="clinical-mlops/api-keys")
secret = json.loads(response["SecretString"])
api_key = secret["api_key"]
```

### 4. Publish to an SNS Topic

```python
import os

import boto3

sns = boto3.client(
    "sns",
    endpoint_url="http://localstack:4566",
    region_name="us-east-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)

topics = sns.list_topics()
topic_arn = [t["TopicArn"] for t in topics["Topics"] if "model-drift-alerts" in t["TopicArn"]][0]

response = sns.publish(
    TopicArn=topic_arn,
    Subject="Model Drift Detected",
    Message="Model accuracy dropped below threshold: 0.85",
)

print(f"Message published: {response['MessageId']}")
```

### 5. Write to CloudWatch Logs

```python
import time
import os

import boto3

logs = boto3.client(
    "logs",
    endpoint_url="http://localstack:4566",
    region_name="us-east-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)

log_group = "/clinical-mlops/application"
log_stream = f"prediction-service-{int(time.time())}"

logs.create_log_stream(logGroupName=log_group, logStreamName=log_stream)
logs.put_log_events(
    logGroupName=log_group,
    logStreamName=log_stream,
    logEvents=[
        {
            "timestamp": int(time.time() * 1000),
            "message": "Prediction request received for patient_id=12345",
        }
    ],
)

print("Logs written")
```

## Environment Variables

### LocalStack Endpoints

```bash
export AWS_ENDPOINT_URL=http://localstack:4566

# Service-specific DNS names inside Kubernetes
export SQS_ENDPOINT=http://localstack.clinical-mlops.svc.cluster.local:4566
export SNS_ENDPOINT=http://localstack.clinical-mlops.svc.cluster.local:4566
export DYNAMODB_ENDPOINT=http://localstack.clinical-mlops.svc.cluster.local:4566
export SECRETSMANAGER_ENDPOINT=http://localstack.clinical-mlops.svc.cluster.local:4566
```

### MinIO (S3) Endpoints

```bash
export S3_ENDPOINT=http://minio:9000
export AWS_S3_ENDPOINT=http://minio:9000
export AWS_ACCESS_KEY_ID=<from-secret>
export AWS_SECRET_ACCESS_KEY=<from-secret>
```

## Resources Created by `01-create-resources.sh`

- **SQS Queues**: `clinical-events-queue`, `model-training-queue`, `feature-processing-queue`, `prediction-requests-queue`, `deadletter-queue`
- **SNS Topics**: `clinical-events`, `model-training-notifications`, `feature-processing-notifications`, `system-alerts`, `model-drift-alerts`
- **DynamoDB Tables**: `model-metadata` (`model_id`, `version`), `feature-registry` (`feature_id`, `timestamp`), `prediction-cache` (`patient_id`, TTL enabled), `experiment-tracking` (`experiment_id`, `run_id`)
- **Secrets**: `clinical-mlops/api-keys`, `clinical-mlops/database`, `clinical-mlops/external-services`
- **CloudWatch Log Groups**: `/aws/lambda/model-training`, `/aws/lambda/feature-processing`, `/aws/lambda/prediction-service`, `/clinical-mlops/application`, `/clinical-mlops/audit`
- **Kinesis Streams**: `clinical-events-stream` (2 shards), `model-predictions-stream` (1 shard), `feature-updates-stream` (1 shard)

## Example Workflows

### Event Processing (SNS -> SQS -> DynamoDB)

```python
# 1. Publish event to SNS
sns.publish(
    TopicArn="arn:aws:sns:us-east-1:000000000000:clinical-events",
    Message='{"event": "new_patient_data"}',
)

# 2. Poll subscribed SQS queue
queue_url = "http://localstack:4566/000000000000/clinical-events-queue"
messages = sqs.receive_message(QueueUrl=queue_url)

# 3. Process and acknowledge messages
for message in messages.get("Messages", []):
    dynamodb.put_item(...)
    sqs.delete_message(
        QueueUrl=queue_url,
        ReceiptHandle=message["ReceiptHandle"],
    )
```

### Model Training with Metadata Tracking (MinIO + DynamoDB + SNS)

```python
s3 = boto3.client("s3", endpoint_url="http://minio:9000")
s3.upload_file("model.pkl", "model-artifacts", "v1.2.3/model.pkl")

dynamodb.put_item(
    TableName="model-metadata",
    Item={
        "model_id": "clinical-risk-model",
        "version": "v1.2.3",
        "s3_path": "s3://model-artifacts/v1.2.3/",
        "metrics": {"accuracy": 0.95, "precision": 0.93},
    },
)

sns.publish(
    TopicArn="arn:aws:sns:us-east-1:000000000000:model-training-notifications",
    Message="Model v1.2.3 training complete",
)
```

## Moving from LocalStack to AWS

Configure endpoints through environment variables so services can switch from local endpoints to AWS without changing SDK calls:

```python
# Local
s3_endpoint = "http://minio:9000"
sqs_endpoint = "http://localstack:4566"

# AWS (use default regional endpoints and IAM credentials)
s3_endpoint = None
sqs_endpoint = None
```

## Health and Resource Checks

```bash
# Check LocalStack service health
curl http://localhost:4566/_localstack/health

# Count created resources
aws sqs list-queues --endpoint-url=http://localhost:4566 | grep -c "http"
aws dynamodb list-tables --endpoint-url=http://localhost:4566 | grep -c "Table"
aws secretsmanager list-secrets --endpoint-url=http://localhost:4566 | grep -c "Name"
```

## Guidelines

- Use LocalStack only for local development and integration testing, not for persistent or production workloads.
- Use MinIO for S3 rather than enabling S3 in LocalStack.
- Load endpoints from environment variables rather than hardcoding `http://localstack:4566` or `http://minio:9000`.

## Troubleshooting

### LocalStack Fails to Start

```bash
docker compose logs localstack
lsof -i :4566 | grep LISTEN
docker stats localstack
```

### Resources Missing

```bash
bash init-scripts/01-create-resources.sh
# Or create a single resource directly
awslocal sqs create-queue --queue-name my-queue
```

### Connection Refused

```bash
curl http://localhost:4566/_localstack/health
kubectl get svc localstack -n clinical-mlops
```
