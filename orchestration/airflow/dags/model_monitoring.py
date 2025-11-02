"""
Model Monitoring DAG
Continuous monitoring of model performance and data drift detection
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import requests
from airflow import DAG
from airflow.operators.dummy import DummyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

PERFORMANCE_THRESHOLDS = {
    "accuracy": 0.8,
    "recall": 0.75,
    "precision": 0.75,
}

DRIFT_THRESHOLD = 0.3
ALERTMANAGER_URL = os.getenv("ALERTMANAGER_URL", "http://alertmanager-service.monitoring.svc.cluster.local:9093")


def _artifact_root() -> Path:
    candidates = [
        Path(os.getenv("MONITORING_ARTIFACT_ROOT", "")),
        Path("/opt/airflow/dags/data/artifacts/monitoring"),
        Path("/tmp/clinical_artifacts/monitoring"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except PermissionError:
            continue
    fallback = Path("/tmp/clinical_artifacts/monitoring")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _read_json(path: Path) -> Dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text())
    return {}


def check_model_performance(**_: Dict[str, Any]) -> Dict[str, Any]:
    """Check current model performance metrics from the latest evaluation report."""
    artifacts = _artifact_root()
    evaluation_path = artifacts.parent / "evaluation_report.json"
    metrics_payload = _read_json(evaluation_path)
    metrics = metrics_payload.get("metrics", {})

    status = "healthy"
    for metric, threshold in PERFORMANCE_THRESHOLDS.items():
        if metrics.get(metric, 0) < threshold:
            status = "degraded"
            break

    return {
        "metrics": metrics,
        "status": status,
        "evaluation_report_path": str(evaluation_path) if evaluation_path.exists() else None,
    }


def _load_feature_summary(path: Path) -> pd.DataFrame:
    summary = _read_json(path)
    if not summary:
        return pd.DataFrame()
    numeric_summary = summary.get("numeric_summary", {})
    return pd.DataFrame(numeric_summary)


def detect_data_drift(**_: Dict[str, Any]) -> Dict[str, Any]:
    """Detect data drift by comparing current feature summary to the stored baseline."""
    artifacts = _artifact_root()
    current_summary_path = artifacts.parent / "engineered_features.summary.json"
    baseline_path = Path(os.getenv("BASELINE_FEATURE_SUMMARY", str(current_summary_path)))

    current_summary = _load_feature_summary(current_summary_path)
    baseline_summary = _load_feature_summary(baseline_path)

    if current_summary.empty or baseline_summary.empty:
        return {
            "drift_detected": False,
            "drift_score": 0.0,
            "features_with_drift": [],
            "details_path": None,
        }

    common_columns = baseline_summary.columns.intersection(current_summary.columns)
    drift_scores = {}
    for column in common_columns:
        baseline_mean = baseline_summary[column].get("mean", 0)
        current_mean = current_summary[column].get("mean", 0)
        baseline_std = baseline_summary[column].get("std", 1) or 1
        z_score = abs((current_mean - baseline_mean) / baseline_std)
        drift_scores[column] = float(z_score)

    max_drift = max(drift_scores.values(), default=0.0)
    drift_detected = max_drift > DRIFT_THRESHOLD
    features_with_drift = [feature for feature, score in drift_scores.items() if score > DRIFT_THRESHOLD]

    drift_report_path = _artifact_root() / f"drift_report_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.json"
    drift_report_path.write_text(json.dumps({"scores": drift_scores}, indent=2))

    return {
        "drift_detected": drift_detected,
        "drift_score": max_drift,
        "features_with_drift": features_with_drift,
        "details_path": str(drift_report_path),
    }


def check_concept_drift(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Identify concept drift by reviewing prediction performance trends."""
    ti = context["ti"]
    performance = ti.xcom_pull(task_ids="check_model_performance") or {}
    metrics = performance.get("metrics", {})

    history_path = _artifact_root() / "performance_history.json"
    history = _read_json(history_path).get("history", [])
    history.append(
        {
            "timestamp": datetime.utcnow().isoformat(),
            "metrics": metrics,
        }
    )
    history_path.write_text(json.dumps({"history": history[-20:]}, indent=2))

    if len(history) < 5:
        return {"concept_drift_detected": False, "trend": "insufficient_data"}

    recent_scores = [entry["metrics"].get("accuracy", 0) for entry in history[-5:]]
    trend = np.polyfit(range(len(recent_scores)), recent_scores, deg=1)[0]
    concept_drift_detected = trend < -0.01

    return {
        "concept_drift_detected": concept_drift_detected,
        "trend": float(trend),
        "history_path": str(history_path),
    }


def validate_feature_distribution(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Validate feature distribution to identify anomalies that require review."""
    ti = context["ti"]
    drift_info = ti.xcom_pull(task_ids="detect_data_drift") or {}

    anomalies = [
        {"feature": feature, "issue": "mean_shift"}
        for feature in drift_info.get("features_with_drift", [])
    ]

    return {
        "features_validated": len(drift_info.get("features_with_drift", [])),
        "anomalies_detected": len(anomalies),
        "anomalous_features": anomalies,
        "overall_status": "attention" if anomalies else "acceptable",
    }


def generate_monitoring_report(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Generate comprehensive monitoring report and persist it."""
    ti = context["ti"]
    performance = ti.xcom_pull(task_ids="check_model_performance") or {}
    drift = ti.xcom_pull(task_ids="detect_data_drift") or {}
    concept = ti.xcom_pull(task_ids="check_concept_drift") or {}
    feature_validation = ti.xcom_pull(task_ids="validate_feature_distribution") or {}

    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "performance": performance,
        "data_drift": drift,
        "concept_drift": concept,
        "feature_validation": feature_validation,
    }

    report_path = _artifact_root() / f"monitoring_report_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.json"
    report_path.write_text(json.dumps(report, indent=2))

    return {
        "report_generated": True,
        "report_path": str(report_path),
        "alerts_triggered": int(drift.get("drift_detected", False) or feature_validation.get("anomalies_detected", 0)),
    }


def send_alerts_if_needed(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Send alerts to Alertmanager when thresholds are breached."""
    ti = context["ti"]
    performance = ti.xcom_pull(task_ids="check_model_performance") or {}
    drift = ti.xcom_pull(task_ids="detect_data_drift") or {}
    feature_validation = ti.xcom_pull(task_ids="validate_feature_distribution") or {}

    alerts: List[Dict[str, Any]] = []
    if performance.get("status") == "degraded":
        alerts.append(
            {
                "labels": {"alertname": "ClinicalModelPerformanceDegraded", "severity": "high"},
                "annotations": {"summary": "Model accuracy below threshold", "details": json.dumps(performance.get("metrics", {}))},
            }
        )

    if drift.get("drift_detected"):
        alerts.append(
            {
                "labels": {"alertname": "ClinicalDataDriftDetected", "severity": "medium"},
                "annotations": {
                    "summary": "Significant drift identified in production data",
                    "details": json.dumps({"drift_score": drift.get("drift_score"), "features": drift.get("features_with_drift")}),
                },
            }
        )

    if feature_validation.get("anomalies_detected"):
        alerts.append(
            {
                "labels": {"alertname": "FeatureDistributionAnomaly", "severity": "medium"},
                "annotations": {"summary": "Anomalies detected in feature distribution"},
            }
        )

    sent_alerts = 0
    if alerts:
        try:
            requests.post(f"{ALERTMANAGER_URL}/api/v2/alerts", json=alerts, timeout=10)
            sent_alerts = len(alerts)
        except Exception as exc:
            alerts.append({"labels": {"error": str(exc)}})

    return {
        "alerts_sent": sent_alerts,
        "thresholds_breached": alerts,
        "notification_status": "alerts_sent" if sent_alerts else "no_alerts",
    }


default_args = {
    "owner": "clinical_trials_team",
    "depends_on_past": False,
    "start_date": days_ago(1),
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


with DAG(
    "model_monitoring",
    default_args=default_args,
    description="Continuous monitoring of model performance and data quality",
    schedule_interval=timedelta(hours=2),
    catchup=False,
    tags=["clinical_trials", "mlops", "monitoring"],
) as dag:
    start_monitoring = DummyOperator(task_id="start_monitoring")

    check_performance = PythonOperator(
        task_id="check_model_performance",
        python_callable=check_model_performance,
    )

    detect_drift = PythonOperator(
        task_id="detect_data_drift",
        python_callable=detect_data_drift,
    )

    check_concept_drift_task = PythonOperator(
        task_id="check_concept_drift",
        python_callable=check_concept_drift,
    )

    validate_features = PythonOperator(
        task_id="validate_feature_distribution",
        python_callable=validate_feature_distribution,
    )

    generate_report = PythonOperator(
        task_id="generate_monitoring_report",
        python_callable=generate_monitoring_report,
    )

    send_alerts = PythonOperator(
        task_id="send_alerts_if_needed",
        python_callable=send_alerts_if_needed,
    )

    end_monitoring = DummyOperator(task_id="end_monitoring")

    start_monitoring >> [check_performance, detect_drift, check_concept_drift_task]
    [check_performance, detect_drift, check_concept_drift_task] >> validate_features
    validate_features >> generate_report
    generate_report >> send_alerts
    send_alerts >> end_monitoring
