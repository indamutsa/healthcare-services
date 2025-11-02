"""
FastAPI application exposing the clinical model serving endpoints.
"""

import logging
import time
import uuid
from typing import Any, Dict

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

from config import get_settings
from kserve_client import KServeClient
from middleware.auth import APIKeyAuthenticator
from middleware.logging import configure_logging, set_request_context
from models.model_loader import ModelLoader
from predictor import Predictor
from schemas.request import PredictionRequest
from schemas.response import PredictionResponse
from drift_detector import DriftDetector, create_sample_reference_data

# Prometheus metrics for model serving
PREDICTION_REQUESTS = Counter(
    'model_serving_requests_total',
    'Total number of prediction requests',
    ['model_name', 'status']
)

PREDICTION_LATENCY = Histogram(
    'model_serving_latency_seconds',
    'Prediction request latency',
    ['model_name'],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0]
)

PREDICTION_ERRORS = Counter(
    'model_serving_errors_total',
    'Total number of prediction errors',
    ['error_type']
)

MODEL_DRIFT_SCORE = Gauge(
    'model_drift_score',
    'Current model drift score',
    ['model_name']
)

DATA_DRIFT_SCORE = Gauge(
    'data_drift_score',
    'Current data drift score',
    ['model_name']
)

CONCEPT_DRIFT_SCORE = Gauge(
    'concept_drift_score',
    'Current concept drift score',
    ['model_name']
)

settings = get_settings()
configure_logging(settings.log_level)

app = FastAPI(
    title="Clinical Model Serving API",
    description="Real-time adverse event risk scoring with KServe primary and FastAPI fallback.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add metrics endpoint
@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

logger = logging.getLogger("model-serving")

# Initialize KServe client with FastAPI fallback
kserve_client = KServeClient(
    kserve_url=settings.kserve_url,
    fastapi_url=settings.fastapi_fallback_url,
    timeout=settings.kserve_timeout
)

# Keep FastAPI predictor for fallback and legacy support
model_loader = ModelLoader(settings)
predictor = Predictor(model_loader, settings)
auth_dependency = APIKeyAuthenticator(settings.api_key)


@app.middleware("http")
async def inject_trace_context(request: Request, call_next):
    trace_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    set_request_context(trace_id)
    start_time = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        "request completed",
        extra={
            "trace_id": trace_id,
            "span_id": "-",
            "path": request.url.path,
            "method": request.method,
            "status": response.status_code,
            "duration_ms": round(duration_ms, 2),
        },
    )
    return response


@app.on_event("startup")
def warm_model() -> None:
    """Load the model into memory on startup for faster first predictions."""
    try:
        bundle = model_loader.get_model()
        logger.info(
            "model cached",
            extra={
                "trace_id": "-",
                "span_id": "-",
                "model_name": settings.model_name,
                "version": bundle.version,
                "stage": settings.model_stage,
            },
        )
    except Exception as e:
        logger.warning(
            "model not available on startup - will load on first prediction",
            extra={
                "trace_id": "-",
                "span_id": "-",
                "model_name": settings.model_name,
                "stage": settings.model_stage,
                "error": str(e),
            },
        )


@app.get("/health")
def health_check():
    """Lightweight health probe for container orchestrators."""
    cache = predictor.cache_status()

    # Try to get model info, but don't fail if model doesn't exist yet
    try:
        bundle = model_loader.get_model()
        model_info = {
            "name": settings.model_name,
            "version": bundle.version,
            "stage": settings.model_stage,
            "run_id": bundle.run_id,
            "loaded": True,
    }


# Initialize drift detector with sample reference data
# In production, this would load from a stored reference dataset
reference_data = create_sample_reference_data()
drift_detector = DriftDetector(
    model_name=settings.model_name,
    reference_data=reference_data
)


@app.get("/monitoring/drift")
async def get_drift_status():
    """Get current drift detection status."""
    return {
        "drift_detection_available": True,
        "model_name": settings.model_name,
        "drift_threshold": drift_detector.drift_threshold,
        "reference_data_samples": len(reference_data)
    }


@app.post("/monitoring/drift/detect")
async def detect_drift(payload: Dict[str, Any]):
    """
    Detect drift in incoming data.
    
    Expects a JSON payload with 'data' field containing features.
    """
    try:
        import pandas as pd
        
        # Convert incoming data to DataFrame
        current_data = pd.DataFrame(payload.get('data', []))
        
        if current_data.empty:
            return {
                "error": "No data provided for drift detection",
                "drift_detected": False,
                "drift_score": 0.0
            }
        
        # Detect data drift
        drift_result = drift_detector.detect_data_drift(current_data)
        
        return {
            "drift_detected": drift_result["drift_detected"],
            "drift_score": drift_result["drift_score"],
            "alert": drift_result["alert"],
            "message": drift_result["message"],
            "data_samples": len(current_data)
        }
        
    except Exception as e:
        logger.error(f"Error in drift detection: {str(e)}")
        return {
            "error": str(e),
            "drift_detected": False,
            "drift_score": 0.0
        }


@app.get("/monitoring/drift/history")
async def get_drift_history():
    """Get drift detection history (stub implementation)."""
    # In production, this would query a database for historical drift data
    return {
        "drift_history": [
            {
                "timestamp": "2025-01-01T10:00:00Z",
                "drift_score": 0.05,
                "drift_detected": False,
                "data_samples": 100
            },
            {
                "timestamp": "2025-01-01T11:00:00Z", 
                "drift_score": 0.12,
                "drift_detected": True,
                "data_samples": 150
            }
        ]
    }


    payload = {
        "status": "ok",
        "model": model_info,
        "cache": cache,
    }

    return JSONResponse(content=payload, status_code=status.HTTP_200_OK)


@app.get("/ready")
def readiness_check() -> Dict[str, Any]:
    """Readiness probe ensuring the model is available."""
    bundle = model_loader.get_model()
    cache = predictor.cache_status()
    return {
        "status": "ready",
        "model_version": bundle.version,
        "cache": cache,
    }


@app.post("/v1/predict", response_model=PredictionResponse)
async def predict(
    payload: PredictionRequest, _: None = Depends(auth_dependency)
) -> PredictionResponse:
    """Score one or more records using KServe primary with FastAPI fallback."""
    # Convert to dict for KServe client
    payload_dict = payload.dict()
    
    # Use KServe client for prediction
    result = kserve_client.predict(payload_dict)
    
    # Convert back to PredictionResponse format
    return PredictionResponse(
        model=result["model"],
        results=result["results"],
        cached=result["cached"],
        serving_platform=result["serving_platform"]
    )


@app.post("/model/reload")
async def reload_model(_: None = Depends(auth_dependency)) -> Dict[str, str]:
    """Force a reload from MLflow, bypassing the cache."""
    bundle = model_loader.get_model(force_refresh=True)
    return {
        "status": "reloaded",
        "version": bundle.version,
        "run_id": bundle.run_id,
    }
