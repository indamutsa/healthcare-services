# Drift Detection & Retraining Runbook

## Overview
This runbook covers the operational procedures for managing data drift detection and automated model retraining in the Clinical MLOps platform.

## Drift Detection System

### Components
- **Airflow DAGs**: Orchestrate drift detection workflows
- **Evidently AI**: Statistical drift detection
- **Prometheus**: Metrics collection and alerting
- **MLflow**: Model tracking and versioning
- **KServe**: Model serving and deployment

### Drift Types Monitored
- **Data Drift**: Changes in feature distributions
- **Concept Drift**: Changes in relationship between features and target
- **Model Performance Drift**: Degradation in model metrics
- **Data Quality Drift**: Changes in data completeness and validity

## Drift Detection Procedures

### Automated Detection Schedule
- **Frequency**: Hourly for critical models, daily for others
- **Window**: Compare current data vs. 7-day baseline
- **Thresholds**: Configurable per model and feature

### Manual Drift Analysis

#### Run Ad-hoc Drift Detection
```python
# Using the enhanced drift detection DAG
from airflow.models import DagRun
from airflow.utils.state import State

def trigger_drift_detection():
    dag_run = DagRun(
        dag_id="enhanced_drift_retraining",
        execution_date=datetime.now(),
        state=State.RUNNING,
        conf={
            "model_name": "clinical-risk-model",
            "drift_threshold": 0.25,
            "trigger_retraining": True
        }
    )
    session.add(dag_run)
    session.commit()
```

#### Check Drift Metrics
```bash
# Query drift metrics from Prometheus
curl -s "http://prometheus:9090/api/v1/query?query=data_drift_psi{model=\"clinical-risk-model\"}"
curl -s "http://prometheus:9090/api/v1/query?query=data_drift_ks{model=\"clinical-risk-model\"}"

# Check model performance metrics
curl -s "http://prometheus:9090/api/v1/query?query=model_accuracy{model=\"clinical-risk-model\"}"
```

### Drift Alert Response

#### Step 1: Alert Assessment
1. **Check Alert Details**: Review drift metrics and thresholds
2. **Identify Affected Models**: Determine which models are impacted
3. **Assess Severity**: Evaluate business impact of drift

#### Step 2: Investigation
1. **Review Feature Drift**: Check individual feature PSI/KS scores
2. **Analyze Data Patterns**: Look for seasonal or systematic changes
3. **Check Data Quality**: Verify data completeness and validity

#### Step 3: Decision Making
1. **Threshold Evaluation**: Compare drift scores against configured thresholds
2. **Business Impact**: Assess impact on model predictions
3. **Retraining Decision**: Determine if retraining is required

## Automated Retraining Procedures

### Retraining Triggers
- **Data Drift**: PSI > 0.25 or KS > 0.15
- **Performance Drift**: Accuracy drop > 5%
- **Scheduled**: Weekly maintenance retraining
- **Manual**: On-demand via API or UI

### Retraining Workflow

#### 1. Data Preparation
```python
# Extract training data
current_data = get_current_training_data()
baseline_data = get_baseline_data()

# Validate data quality
validate_data_quality(current_data)
validate_feature_consistency(current_data, baseline_data)
```

#### 2. Model Training
```python
# Train new model
new_model = train_model(
    training_data=current_data,
    model_config=model_config,
    hyperparameters=optimized_hyperparams
)

# Evaluate performance
evaluation_metrics = evaluate_model(new_model, validation_data)
```

#### 3. Model Validation
```python
# Compare with current model
performance_improvement = compare_models(new_model, current_model)

# Business validation
business_metrics = validate_business_impact(new_model)

# Drift validation
drift_improvement = validate_drift_reduction(new_model)
```

#### 4. Deployment
```python
# Register in MLflow
mlflow.sklearn.log_model(new_model, "clinical-risk-model")

# Deploy to KServe
kserve_client = KServeClient()
kserve_client.deploy(
    model_name="clinical-risk-model-v2",
    model_uri=model_uri,
    service_account="kserve-service-account"
)
```

## Operational Commands

### Airflow DAG Operations

#### Check DAG Status
```bash
# List all DAGs
airflow dags list

# Check specific DAG
airflow dags list-runs -d enhanced_drift_retraining

# Trigger DAG manually
airflow dags trigger enhanced_drift_retraining --conf '{"model_name": "clinical-risk-model"}'
```

#### Monitor DAG Execution
```bash
# Check task status
airflow tasks list enhanced_drift_retraining

# View task logs
airflow tasks logs enhanced_drift_retraining detect_drift

# Clear failed tasks
airflow tasks clear enhanced_drift_retraining --task-regex detect_drift
```

### MLflow Operations

#### Model Registry Management
```bash
# List registered models
mlflow models list

# Check model versions
mlflow models describe clinical-risk-model

# Transition model stage
mlflow models transition-stage clinical-risk-model version-2 Production
```

#### Model Deployment
```bash
# Check KServe deployment status
kubectl get inferenceservices -n kserve-system

# Update model deployment
kubectl patch inferenceservice clinical-risk-model -n kserve-system --type=merge -p '{"spec":{"predictor":{"model":{"storageUri":"s3://models/clinical-risk-model/v2"}}}}'
```

### Monitoring and Alerting

#### Drift Metrics Queries
```promql
# PSI drift scores
data_drift_psi{model="clinical-risk-model"}

# KS drift scores  
data_drift_ks{model="clinical-risk-model"}

# Model performance trends
model_accuracy{model="clinical-risk-model"}
model_precision{model="clinical-risk-model"}
model_recall{model="clinical-risk-model"}
```

#### Custom Alert Rules
```yaml
- alert: HighDataDrift
  expr: data_drift_psi > 0.25
  for: 1h
  labels:
    severity: warning
    team: ml-team
  annotations:
    summary: "High data drift detected"
    description: "PSI score {{ $value }} exceeds threshold for model {{ $labels.model }}"
```

## Troubleshooting

### Common Issues

#### Drift Detection Failures
1. **Data Availability**: Check if current data is available
2. **Baseline Data**: Verify baseline dataset integrity
3. **Feature Consistency**: Ensure feature names and types match
4. **Calculation Errors**: Check for numerical stability issues

#### Retraining Failures
1. **Data Quality**: Validate training data completeness
2. **Resource Constraints**: Check CPU/memory availability
3. **Model Convergence**: Monitor training loss and metrics
4. **Dependency Issues**: Verify library versions and compatibility

#### Deployment Failures
1. **Model Format**: Check model serialization format
2. **Storage Access**: Verify model storage permissions
3. **KServe Configuration**: Validate inference service specs
4. **Network Connectivity**: Check service mesh routing

### Performance Optimization

#### Drift Detection Optimization
- Use sampling for large datasets
- Implement incremental drift calculation
- Cache baseline statistics
- Parallelize feature-level calculations

#### Retraining Optimization
- Implement feature store for efficient data access
- Use distributed training for large models
- Implement model compression techniques
- Optimize hyperparameter search space

## Emergency Procedures

### Immediate Rollback
```bash
# Revert to previous model version
mlflow models transition-stage clinical-risk-model version-1 Production

# Update KServe deployment
kubectl patch inferenceservice clinical-risk-model -n kserve-system --type=merge -p '{"spec":{"predictor":{"model":{"storageUri":"s3://models/clinical-risk-model/v1"}}}}'

# Stop retraining workflows
airflow dags pause enhanced_drift_retraining
```

### Data Quality Issues
1. **Pause Drift Detection**: Temporarily disable automated detection
2. **Investigate Source**: Identify root cause of data issues
3. **Data Correction**: Apply data cleaning and validation
4. **Baseline Update**: Refresh baseline with corrected data

## Best Practices

### Drift Detection
1. **Set Appropriate Thresholds**: Balance sensitivity and false positives
2. **Monitor Feature Importance**: Focus on high-impact features
3. **Track Historical Trends**: Maintain drift history for analysis
4. **Validate Business Impact**: Correlate drift with business metrics

### Retraining Strategy
1. **Incremental Updates**: Use transfer learning where possible
2. **A/B Testing**: Validate new models before full deployment
3. **Version Control**: Maintain model lineage and metadata
4. **Performance Monitoring**: Track model performance post-deployment

### Operational Excellence
1. **Automated Testing**: Implement model validation tests
2. **Documentation**: Maintain model cards and documentation
3. **Capacity Planning**: Monitor resource usage and plan scaling
4. **Disaster Recovery**: Implement backup and recovery procedures

## References
- [Evidently AI Documentation](https://docs.evidentlyai.com/)
- [MLflow Model Registry](https://mlflow.org/docs/latest/model-registry.html)
- [KServe Deployment Guide](https://kserve.github.io/website/)
- [Airflow DAG Documentation](https://airflow.apache.org/docs/)