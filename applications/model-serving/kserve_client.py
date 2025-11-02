"""
KServe client wrapper with fallback to FastAPI serving.
Provides unified interface for model inference with automatic failover.
"""

import logging
import time
from typing import Dict, Any, Optional

import requests
from fastapi import HTTPException

logger = logging.getLogger("model-serving")


class KServeClient:
    """Client for KServe inference service with FastAPI fallback."""
    
    def __init__(self, kserve_url: str, fastapi_url: str, timeout: int = 30):
        self.kserve_url = kserve_url
        self.fastapi_url = fastapi_url
        self.timeout = timeout
        self.kserve_healthy = True
        self.last_health_check = 0
        self.health_check_interval = 60  # Check health every 60 seconds
    
    def _check_kserve_health(self) -> bool:
        """Check if KServe service is healthy."""
        current_time = time.time()
        if current_time - self.last_health_check < self.health_check_interval:
            return self.kserve_healthy
        
        try:
            response = requests.get(
                f"{self.kserve_url}/v1/models/clinical-risk-model",
                timeout=5
            )
            self.kserve_healthy = response.status_code == 200
        except (requests.RequestException, ConnectionError):
            self.kserve_healthy = False
            logger.warning("KServe health check failed, marking as unhealthy")
        
        self.last_health_check = current_time
        return self.kserve_healthy
    
    def predict(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make prediction using KServe as primary, FastAPI as fallback.
        
        Args:
            payload: Prediction request payload
            
        Returns:
            Prediction response
            
        Raises:
            HTTPException: If both services fail
        """
        # Try KServe first if healthy
        if self._check_kserve_health():
            try:
                return self._predict_kserve(payload)
            except Exception as e:
                logger.warning(f"KServe prediction failed: {e}, falling back to FastAPI")
                self.kserve_healthy = False
        
        # Fallback to FastAPI
        try:
            return self._predict_fastapi(payload)
        except Exception as e:
            logger.error(f"FastAPI fallback also failed: {e}")
            raise HTTPException(
                status_code=503,
                detail="Both KServe and FastAPI serving unavailable"
            )
    
    def _predict_kserve(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Make prediction using KServe service."""
        response = requests.post(
            f"{self.kserve_url}/v1/models/clinical-risk-model:predict",
            json=payload,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        result = response.json()
        
        # Transform KServe response to match our standard format
        return {
            "model": {
                "name": "clinical-risk-model",
                "version": result.get("model_version", "unknown"),
                "serving_platform": "kserve"
            },
            "results": result.get("predictions", []),
            "cached": False,
            "serving_platform": "kserve"
        }
    
    def _predict_fastapi(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Make prediction using FastAPI fallback service."""
        response = requests.post(
            f"{self.fastapi_url}/v1/predict",
            json=payload,
            timeout=self.timeout
        )
        response.raise_for_status()
        
        result = response.json()
        result["serving_platform"] = "fastapi"
        return result
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get health status of both serving platforms."""
        kserve_status = "healthy" if self.kserve_healthy else "unhealthy"
        
        # Check FastAPI health
        fastapi_healthy = False
        try:
            response = requests.get(f"{self.fastapi_url}/health", timeout=5)
            fastapi_healthy = response.status_code == 200
        except:
            pass
        
        return {
            "kserve": {
                "status": kserve_status,
                "url": self.kserve_url
            },
            "fastapi": {
                "status": "healthy" if fastapi_healthy else "unhealthy",
                "url": self.fastapi_url
            },
            "primary_platform": "kserve" if self.kserve_healthy else "fastapi"
        }