"""Prometheus metrics for the serving process, exposed at /metrics.

Every series is incremented by a real request or cache event in this process.
"""

from prometheus_client import Counter, Histogram

PREDICTIONS = Counter(
    "predictions_total", "Records scored, by model and outcome", ["model", "status"]
)
CACHE_HITS = Counter(
    "prediction_cache_hits_total", "Records answered from the score cache", ["model"]
)
CACHE_MISSES = Counter(
    "prediction_cache_misses_total", "Records that needed the model", ["model"]
)
REQUESTS = Counter("model_requests_total", "Prediction requests received")
FAILURES = Counter("model_failures_total", "Prediction requests that failed")
PREDICTION_SECONDS = Histogram(
    "prediction_duration_seconds", "Time spent in model.predict per scored batch"
)
