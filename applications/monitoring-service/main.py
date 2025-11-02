from fastapi import FastAPI
from prometheus_client import make_asgi_app, Gauge, Counter, Histogram
import asyncio
import requests
import json
import time
from datetime import datetime
import pandas as pd

# EvidentlyAI drift detection
from evidently_drift_detector import EvidentlyDriftDetector, create_sample_reference_data, create_column_mapping

app = FastAPI(title="Monitoring Service")

# Custom metrics
drift_score = Gauge('model_drift_score', 'Drift score', ['model'])
data_quality = Gauge('data_quality_score', 'Quality score', ['source'])
prediction_latency = Histogram('prediction_duration_seconds', 'Prediction latency')
predictions_total = Counter('predictions_total', 'Total predictions', ['model', 'status'])
cache_hits_total = Counter('cache_hits_total', 'Cache hits', ['model'])

# Mount Prometheus metrics
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

@app.get("/")
async def root():
    return {"message": "Monitoring Service", "status": "healthy"}

@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

@app.post("/detect-drift")
async def detect_drift(current_data: dict):
    """Detect data drift using current data."""
    try:
        # Convert input data to DataFrame
        current_df = pd.DataFrame(current_data["data"])
        
        # Run drift detection
        drift_result = drift_detector.detect_data_drift(current_df)
        
        return {
            "status": "success",
            "drift_detected": drift_result["overall_drift_detected"],
            "drift_score": drift_result["drift_score"],
            "drifted_features": drift_result["drifted_features"],
            "alerts": drift_result["alerts"],
            "timestamp": drift_result["timestamp"]
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/drift-summary")
async def get_drift_summary(hours: int = 24):
    """Get drift summary for the last N hours."""
    try:
        summary = drift_detector.get_drift_summary(hours)
        return {"status": "success", "summary": summary}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/detect-concept-drift")
async def detect_concept_drift(data: dict):
    """Detect concept drift using prediction and target data."""
    try:
        result = drift_detector.detect_concept_drift(
            reference_predictions=data["reference_predictions"],
            current_predictions=data["current_predictions"],
            reference_targets=data["reference_targets"],
            current_targets=data["current_targets"]
        )
        return {"status": "success", "result": result}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# Initialize drift detector
reference_data = create_sample_reference_data()
column_mapping = create_column_mapping()
drift_detector = EvidentlyDriftDetector(reference_data, column_mapping)

async def monitor_loop():
    while True:
        try:
            # Simulate current data (in production, this would come from actual data sources)
            current_data = create_sample_reference_data()
            
            # Run drift detection
            drift_result = drift_detector.detect_data_drift(current_data)
            
            # Update metrics with actual drift scores
            drift_score.labels(model='clinical_model').set(drift_result["drift_score"])
            data_quality.labels(source='clinical_data').set(0.95)  # 95% quality
            data_quality.labels(source='lab_results').set(0.92)   # 92% quality
            
            # Simulate some predictions
            predictions_total.labels(model='clinical_model', status='success').inc(10)
            cache_hits_total.labels(model='clinical_model').inc(7)
            
            # Log drift alerts
            if drift_result["alerts"]:
                for alert in drift_result["alerts"]:
                    print(f"DRIFT ALERT [{alert['level']}]: {alert['message']}")
            
        except Exception as e:
            print(f"Monitoring error: {e}")
        
        await asyncio.sleep(60)

@app.on_event("startup")
async def startup():
    asyncio.create_task(monitor_loop())