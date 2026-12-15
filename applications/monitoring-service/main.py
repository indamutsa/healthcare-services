"""Monitoring service.

Real metrics: it probes the model-serving health endpoint every CHECK_INTERVAL_SECONDS
and records whether the probe succeeded, which model version answered and when. It does
not compute drift, data quality, prediction or cache figures; model-serving exports its
own prediction and cache counters at its /metrics endpoint.

DEMO_MODE=true additionally publishes fixed example values under demo_* metric names.
They are fixtures for dashboard development and do not describe any real model or data.
"""

import asyncio
import logging
import os
import time
from datetime import datetime, timezone

import requests
from fastapi import FastAPI
from prometheus_client import Counter, Gauge, make_asgi_app

logger = logging.getLogger("monitoring-service")

MODEL_SERVING_URL = os.getenv("MODEL_SERVING_URL", "http://model-serving:8000")
CHECK_INTERVAL_SECONDS = float(os.getenv("CHECK_INTERVAL_SECONDS", "60"))
PROBE_TIMEOUT_SECONDS = float(os.getenv("PROBE_TIMEOUT_SECONDS", "5"))
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"

app = FastAPI(title="Monitoring Service")

# Real metrics
serving_up = Gauge("model_serving_up", "1 when the last model-serving health probe succeeded")
serving_model_version = Gauge(
    "model_serving_model_version_info", "Model version reported by the last successful probe",
    ["version"],
)
serving_last_success = Gauge(
    "model_serving_last_success_timestamp_seconds", "Unix time of the last successful probe"
)
probes_total = Counter("monitoring_probes_total", "Model-serving health probes", ["outcome"])

# Demo fixtures: distinct names so they cannot be mistaken for measurements
if DEMO_MODE:
    demo_drift_score = Gauge("demo_model_drift_score", "Fixed example drift score", ["model"])
    demo_data_quality = Gauge("demo_data_quality_score", "Fixed example quality score", ["source"])
    demo_predictions_total = Counter(
        "demo_predictions_total", "Fixed example prediction count", ["model", "status"]
    )
    demo_cache_hits_total = Counter("demo_cache_hits_total", "Fixed example cache hits", ["model"])

app.mount("/metrics", make_asgi_app())


@app.get("/")
async def root():
    return {"message": "Monitoring Service", "demo_mode": DEMO_MODE}


@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


def probe_model_serving() -> None:
    """Call model-serving /health once and record the outcome."""
    try:
        response = requests.get(f"{MODEL_SERVING_URL}/health", timeout=PROBE_TIMEOUT_SECONDS)
        response.raise_for_status()
        version = str(response.json()["model"]["version"])
    except (requests.RequestException, ValueError, KeyError) as exc:
        serving_up.set(0)
        probes_total.labels(outcome="failure").inc()
        logger.warning("model-serving probe failed (%s)", type(exc).__name__)
        return

    serving_up.set(1)
    serving_model_version.clear()
    serving_model_version.labels(version=version).set(1)
    serving_last_success.set(time.time())
    probes_total.labels(outcome="success").inc()


def record_demo_values() -> None:
    demo_drift_score.labels(model="demo_model").set(0.05)
    demo_data_quality.labels(source="demo_clinical_data").set(0.95)
    demo_predictions_total.labels(model="demo_model", status="success").inc(10)
    demo_cache_hits_total.labels(model="demo_model").inc(7)


async def monitor_loop():
    while True:
        await asyncio.to_thread(probe_model_serving)
        if DEMO_MODE:
            record_demo_values()
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


@app.on_event("startup")
async def startup():
    if DEMO_MODE:
        logger.warning("DEMO_MODE is on: demo_* metrics are fixed example values")
    asyncio.create_task(monitor_loop())
