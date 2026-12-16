"""
Prediction service orchestrating model inference and caching.
"""

import logging
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd
import redis
from redis.exceptions import RedisError

from config import ServiceSettings
from models.model_loader import ModelLoader
from schemas.request import PredictionInstance, PredictionRequest
from schemas.response import ModelMetadata, PredictionResult
from metrics import CACHE_HITS, CACHE_MISSES, PREDICTION_SECONDS, PREDICTIONS
from scoring import (
    build_result_fields,
    cache_key,
    coerce_probabilities,
    decode_score,
    encode_score,
    missing_features,
    plan_scoring,
)

_LOGGER = logging.getLogger(__name__)


class InvalidFeatures(ValueError):
    """The request cannot be scored: required model features are missing or malformed."""


class Predictor:
    """High-level predictor that handles caching and post-processing."""

    def __init__(self, loader: ModelLoader, settings: ServiceSettings):
        self._loader = loader
        self._settings = settings
        self._redis = self._init_redis(settings)

    def predict(self, request: PredictionRequest) -> Tuple[List[PredictionResult], bool, ModelMetadata]:
        """
        Execute predictions for the provided request.

        Only the model score is cached, under a key that holds the model version and
        the feature values. Patient id and metadata are taken from the current request
        for every record, whether its score came from the cache or the model.

        Returns:
            Tuple of (results, cached_flag, model_metadata)
        """
        bundle = self._loader.get_model()
        threshold = self._settings.prediction_threshold
        use_cache = request.use_cache and self._redis is not None
        model_name = self._settings.model_name

        for record in request.records:
            absent = missing_features(bundle.feature_names, record.features)
            if absent:
                raise InvalidFeatures(f"Missing required features: {', '.join(absent)}")

        cache_keys = tuple(
            cache_key(model_name, bundle.version, record.features, bundle.feature_names)
            for record in request.records
        )
        cached_scores = (
            self._read_from_cache(cache_keys)
            if use_cache
            else [None] * len(request.records)
        )
        hits, to_score = plan_scoring(cached_scores)
        scores: Dict[int, float] = dict(hits)

        if to_score:
            fresh_df = self._to_dataframe(request.records[position] for position in to_score)
            try:
                with PREDICTION_SECONDS.time():
                    raw_output = bundle.model.predict(fresh_df)
                probabilities = coerce_probabilities(raw_output, len(to_score))
            except Exception:
                PREDICTIONS.labels(model=model_name, status="error").inc(len(to_score))
                raise
            for position, probability in zip(to_score, probabilities):
                scores[position] = float(probability)
            if use_cache:
                self._write_to_cache({cache_keys[position]: scores[position] for position in to_score})

        if use_cache:
            CACHE_HITS.labels(model=model_name).inc(len(hits))
            CACHE_MISSES.labels(model=model_name).inc(len(to_score))
        PREDICTIONS.labels(model=model_name, status="success").inc(len(request.records))

        ordered_results = [
            PredictionResult(
                **build_result_fields(record.patient_id, record.metadata, scores[idx], threshold)
            )
            for idx, record in enumerate(request.records)
        ]
        metadata = ModelMetadata(
            name=model_name,
            version=bundle.version,
            stage=self._settings.model_stage,
            run_id=bundle.run_id,
            loaded_at=datetime.fromtimestamp(bundle.loaded_at),
        )

        return ordered_results, len(hits) == len(request.records), metadata

    def cache_status(self) -> Dict[str, bool]:
        """Return runtime cache diagnostics."""
        enabled = self._redis is not None
        if not enabled:
            return {"enabled": False, "reachable": False}

        try:
            self._redis.ping()
            return {"enabled": True, "reachable": True}
        except RedisError:
            return {"enabled": True, "reachable": False}

    def current_model_metadata(self) -> ModelMetadata:
        """Expose metadata for the active model."""
        bundle = self._loader.get_model()
        return ModelMetadata(
            name=self._settings.model_name,
            version=bundle.version,
            stage=self._settings.model_stage,
            run_id=bundle.run_id,
            loaded_at=datetime.fromtimestamp(bundle.loaded_at),
        )

    def _init_redis(self, settings: ServiceSettings):
        try:
            connection_kwargs = {
                "host": settings.redis_host,
                "port": settings.redis_port,
                "db": settings.redis_db,
                "username": settings.redis_username,
                "password": settings.redis_password,
                "decode_responses": False,
                "socket_timeout": 2.0,
                "socket_connect_timeout": 2.0,
            }
            
            if settings.redis_tls:
                connection_kwargs["ssl"] = True
                connection_kwargs["ssl_cert_reqs"] = "required"
            
            pool = redis.ConnectionPool(**connection_kwargs)
            return redis.Redis(connection_pool=pool)
        except RedisError as exc:
            _LOGGER.warning("Failed to establish Redis connection (%s)", type(exc).__name__)
            return None

    @staticmethod
    def _to_dataframe(records: Iterable[PredictionInstance]) -> pd.DataFrame:
        """Convert batch of instances to DataFrame using vectorized construction."""
        payload = [record.features for record in records]
        return pd.DataFrame.from_records(payload)

    def _read_from_cache(self, keys: Tuple[str, ...]) -> List[Optional[float]]:
        """Return one cached score (or None) per key; a Redis error is a miss, not a failure."""
        if not self._redis:
            return [None] * len(keys)

        try:
            cached_entries = self._redis.mget(keys)
        except RedisError as exc:
            _LOGGER.warning("Prediction cache read failed (%s)", type(exc).__name__)
            return [None] * len(keys)
        return [decode_score(item) for item in cached_entries]

    def _write_to_cache(self, scores: Dict[str, float]) -> None:
        if not self._redis or not scores:
            return

        try:
            with self._redis.pipeline(transaction=False) as pipe:
                for key, score in scores.items():
                    pipe.setex(key, self._settings.redis_ttl_seconds, encode_score(score))
                pipe.execute()
        except RedisError as exc:
            _LOGGER.warning("Prediction cache write failed (%s)", type(exc).__name__)
