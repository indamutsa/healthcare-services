# EvidentlyAI Drift Detection Integration

## Overview

The monitoring service now includes comprehensive drift detection capabilities using EvidentlyAI. This provides automated monitoring of data drift, concept drift, and data quality issues for clinical ML models.

## Features

### Data Drift Detection
- **Statistical Tests**: Uses KS test, Chi-squared test, and other statistical methods
- **Feature-level Monitoring**: Tracks drift for individual features
- **Alert System**: Automatic alerts for critical drift conditions
- **Historical Tracking**: Maintains drift history for trend analysis

### Concept Drift Detection
- **Prediction Drift**: Monitors changes in model prediction distributions
- **Target Drift**: Detects shifts in target variable distributions
- **Performance Monitoring**: Tracks model performance degradation

### Data Quality Monitoring
- **Missing Values**: Detects changes in missing value patterns
- **Value Ranges**: Monitors feature value distributions
- **Data Integrity**: Ensures data quality standards

## API Endpoints

### Detect Data Drift
```bash
POST /detect-drift
```

**Request Body:**
```json
{
  "data": [
    {
      "age": 45,
      "gender": 1,
      "blood_pressure": 120,
      "heart_rate": 72,
      "temperature": 98.6,
      "lab_result_1": 100,
      "lab_result_2": 50,
      "target": 0
    }
  ]
}
```

**Response:**
```json
{
  "status": "success",
  "drift_detected": false,
  "drift_score": 0.05,
  "drifted_features": [],
  "alerts": [],
  "timestamp": "2025-10-31T11:53:47.158Z"
}
```

### Get Drift Summary
```bash
GET /drift-summary?hours=24
```

**Response:**
```json
{
  "status": "success",
  "summary": {
    "period_hours": 24,
    "total_checks": 24,
    "average_drift_score": 0.05,
    "max_drift_score": 0.12,
    "average_drifted_features": 0.5,
    "critical_alerts": 0,
    "warning_alerts": 2
  }
}
```

### Detect Concept Drift
```bash
POST /detect-concept-drift
```

**Request Body:**
```json
{
  "reference_predictions": [0.1, 0.2, 0.3, 0.4, 0.5],
  "current_predictions": [0.15, 0.25, 0.35, 0.45, 0.55],
  "reference_targets": [0, 1, 0, 1, 0],
  "current_targets": [0, 1, 0, 1, 0]
}
```

## Configuration

### Important Features
By default, the drift detector monitors these clinical features:
- `age`
- `gender` 
- `blood_pressure`
- `heart_rate`
- `temperature`
- `lab_result_1`
- `lab_result_2`

### Alert Thresholds
- **Warning**: Drift score > 0.3 or 30% of features drifted
- **Critical**: Multiple features (>3) showing drift

## Integration with Prometheus

The monitoring service exposes Prometheus metrics for drift detection:

```prometheus
# Drift score gauge
model_drift_score{model="clinical_model"} 0.05

# Data quality scores
data_quality_score{source="clinical_data"} 0.95
data_quality_score{source="lab_results"} 0.92

# Prediction metrics
predictions_total{model="clinical_model", status="success"} 100
cache_hits_total{model="clinical_model"} 70
```

## Usage Examples

### Python Client
```python
from evidently_drift_detector import EvidentlyDriftDetector, create_column_mapping
import pandas as pd

# Initialize detector
reference_data = pd.read_csv("reference_data.csv")
column_mapping = create_column_mapping()
detector = EvidentlyDriftDetector(reference_data, column_mapping)

# Detect drift
current_data = pd.read_csv("current_data.csv")
result = detector.detect_data_drift(current_data)

if result["overall_drift_detected"]:
    print(f"Drift detected! Score: {result['drift_score']:.3f}")
    for alert in result["alerts"]:
        print(f"Alert: {alert['message']}")
```

### Automated Monitoring
```python
# Run drift detection every hour
import schedule
import time

def monitor_drift():
    current_data = get_current_data()
    result = detector.detect_data_drift(current_data)
    
    if result["alerts"]:
        send_alerts(result["alerts"])

schedule.every(1).hours.do(monitor_drift)

while True:
    schedule.run_pending()
    time.sleep(1)
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure EvidentlyAI is installed:
   ```bash
   pip install evidently==0.4.17
   ```

2. **Data Format Issues**: Ensure data matches the expected schema

3. **Memory Issues**: Monitor service has 1GB memory limit

### Performance Tips

- Use appropriate sample sizes (1000+ samples recommended)
- Monitor only important features
- Set reasonable alert thresholds
- Use historical data for baseline comparison

## Next Steps

- [ ] Integrate with Airflow for automated retraining
- [ ] Add custom drift thresholds per feature
- [ ] Implement drift visualization dashboard
- [ ] Add model performance correlation analysis