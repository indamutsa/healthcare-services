"""
Acceptance gates for model registration.

Pure numpy so the rules can be unit tested without MLflow or scikit-learn.
"""

from typing import Dict, List

import numpy as np


class GateFailure(RuntimeError):
    """Raised when no trained model may be registered."""


def precision_at_recall(y_true, y_score, target_recall: float) -> float:
    """
    Best precision among score thresholds whose recall is at least target_recall.

    Returns 0.0 when no threshold reaches the target recall.
    """
    y_true = np.asarray(y_true).astype(int)
    y_score = np.asarray(y_score, dtype="float64")
    positives = int(y_true.sum())
    if positives == 0:
        raise ValueError("precision_at_recall needs at least one positive row")

    order = np.argsort(-y_score, kind="stable")
    labels, scores = y_true[order], y_score[order]
    true_pos = np.cumsum(labels)
    false_pos = np.cumsum(1 - labels)

    # Evaluate once per distinct score: the last row of each tied group.
    ends = np.where(np.diff(scores, append=np.nan) != 0)[0]
    recall = true_pos[ends] / positives
    precision = true_pos[ends] / (true_pos[ends] + false_pos[ends])
    reached = recall >= target_recall
    return float(precision[reached].max()) if reached.any() else 0.0


def gate_failures(metrics: Dict, min_auc: float, min_precision: float) -> List[str]:
    """Return the reasons a model's validation metrics miss the gates (empty = accepted)."""
    failures = []
    auc = metrics.get("roc_auc")
    precision = metrics.get("precision_at_target_recall")
    if auc is None or auc < min_auc:
        failures.append(f"roc_auc {auc} < {min_auc}")
    if precision is None or precision < min_precision:
        failures.append(f"precision_at_target_recall {precision} < {min_precision}")
    return failures


def select_winner(results: Dict[str, Dict], min_auc: float, min_precision: float) -> str:
    """
    Return the registrable model with the highest validation AUC that passes the gates.

    Models marked registrable=False are compared and logged but never registered.
    Raises GateFailure, listing every miss, when none qualifies.
    """
    registrable = {n: m for n, m in results.items() if m.get("registrable", True)}
    if not registrable:
        raise GateFailure("No registrable model was trained")

    passing = {}
    misses = []
    for name, metrics in registrable.items():
        failures = gate_failures(metrics, min_auc, min_precision)
        if failures:
            misses.append(f"{name}: " + "; ".join(failures))
        else:
            passing[name] = metrics
    if not passing:
        raise GateFailure("No model met the registration gates. " + " | ".join(misses))
    return max(passing, key=lambda name: passing[name]["roc_auc"])
