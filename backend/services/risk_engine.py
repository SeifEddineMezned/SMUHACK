"""
services/risk_engine.py
-----------------------
Academic Risk Prediction using XGBoost + feature engineering.

Features fed to the model:
  - mean BKT mastery per topic
  - IRT theta (ability estimate)
  - quiz score trend (slope over last N quizzes)
  - engagement metrics (attempt rate, time-on-task)
  - knowledge gap count (concepts below threshold)

The model predicts:
  - risk_label : 0=Safe, 1=At-Risk, 2=High-Risk
  - risk_proba : [P(Safe), P(At-Risk), P(High-Risk)]
"""
from __future__ import annotations

import json
import numpy as np
import joblib
import xgboost as xgb
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)
_cfg = get_settings()

RISK_LABELS = {0: "Safe", 1: "At-Risk", 2: "High-Risk"}
RISK_COLOURS = {0: "#22c55e", 1: "#f97316", 2: "#ef4444"}


@dataclass
class RiskReport:
    student_id: str
    risk_label: str
    risk_level: int
    probability: Dict[str, float]
    top_gaps: List[Tuple[str, float]]
    theta: float
    recommendation: str


# ──────────────────────────────────────────────────────────────
# Feature Engineering
# ──────────────────────────────────────────────────────────────

def _compute_trend(scores: List[float]) -> float:
    """Linear regression slope of score sequence. O(n)."""
    if len(scores) < 2:
        return 0.0
    x = np.arange(len(scores), dtype=np.float32)
    y = np.array(scores, dtype=np.float32)
    A = np.vstack([x, np.ones_like(x)]).T
    slope, _ = np.linalg.lstsq(A, y, rcond=None)[0]
    return float(slope)


def build_feature_vector(
    mastery_scores: Dict[str, float],
    quiz_scores: List[float],
    theta: float,
    attempt_rate: float = 1.0,
) -> np.ndarray:
    """
    Construct a fixed-length feature vector for the risk classifier.
    All features are in [0,1] or normalised range.
    """
    mastery_vals = list(mastery_scores.values()) if mastery_scores else [0.5]
    mean_mastery = float(np.mean(mastery_vals))
    min_mastery  = float(np.min(mastery_vals))
    std_mastery  = float(np.std(mastery_vals))

    gap_count    = sum(1 for v in mastery_vals if v < 0.6) / max(len(mastery_vals), 1)
    score_trend  = _compute_trend(quiz_scores)
    mean_quiz    = float(np.mean(quiz_scores)) if quiz_scores else 0.5
    last_quiz    = float(quiz_scores[-1]) if quiz_scores else 0.5

    # Normalise theta from ~[-4,4] range to [0,1]
    theta_norm = float(np.clip((theta + 4.0) / 8.0, 0.0, 1.0))

    features = np.array(
        [
            mean_mastery,
            min_mastery,
            std_mastery,
            gap_count,
            score_trend,
            mean_quiz,
            last_quiz,
            theta_norm,
            attempt_rate,
        ],
        dtype=np.float32,
    )
    return features


# ──────────────────────────────────────────────────────────────
# Risk Engine
# ──────────────────────────────────────────────────────────────

class RiskEngine:
    """
    XGBoost-backed academic risk classifier.

    Loads a pre-trained model from disk (RISK_MODEL_PATH).
    Falls back to a heuristic rule engine if model file is absent —
    guarantees the system runs even before training data is available.
    """

    def __init__(self) -> None:
        self._model: Optional[xgb.XGBClassifier] = None
        self._load_model()

    def _load_model(self) -> None:
        path = Path(_cfg.RISK_MODEL_PATH)
        if path.exists():
            try:
                self._model = joblib.load(str(path))
                logger.info("risk_model_loaded", path=str(path))
            except Exception as exc:
                logger.warning("risk_model_load_failed", error=str(exc))
                self._model = None
        else:
            logger.warning(
                "risk_model_not_found",
                path=str(path),
                fallback="heuristic rules",
            )

    def predict(
        self,
        student_id: str,
        mastery_scores: Dict[str, float],
        quiz_scores: List[float],
        theta: float,
        top_gaps: List[Tuple[str, float]],
        attempt_rate: float = 1.0,
    ) -> RiskReport:
        features = build_feature_vector(
            mastery_scores, quiz_scores, theta, attempt_rate
        )

        if self._model is not None:
            risk_level = int(self._model.predict(features.reshape(1, -1))[0])
            proba = self._model.predict_proba(features.reshape(1, -1))[0].tolist()
        else:
            risk_level, proba = self._heuristic_predict(features)

        risk_label = RISK_LABELS[risk_level]
        probability = {RISK_LABELS[i]: round(float(p), 4) for i, p in enumerate(proba)}
        recommendation = self._generate_recommendation(risk_level, top_gaps)

        logger.info(
            "risk_predicted",
            student=student_id,
            level=risk_level,
            label=risk_label,
        )

        return RiskReport(
            student_id=student_id,
            risk_label=risk_label,
            risk_level=risk_level,
            probability=probability,
            top_gaps=top_gaps[:3],
            theta=round(theta, 4),
            recommendation=recommendation,
        )

    def train(
        self,
        X: np.ndarray,
        y: np.ndarray,
        save_path: Optional[str] = None,
    ) -> None:
        """Train the XGBoost classifier on labelled historical data."""
        self._model = xgb.XGBClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            use_label_encoder=False,
            eval_metric="mlogloss",
            tree_method="hist",   # CPU-efficient histogram method
        )
        self._model.fit(X, y)
        save_to = save_path or _cfg.RISK_MODEL_PATH
        Path(save_to).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self._model, save_to)
        logger.info("risk_model_trained_and_saved", path=save_to)

    # ── Fallback Heuristic ───────────────────────────────────────

    @staticmethod
    def _heuristic_predict(
        features: np.ndarray,
    ) -> Tuple[int, List[float]]:
        """
        Rule-based fallback when model is not yet trained.
        Features order: [mean_mastery, min_mastery, std_mastery,
                         gap_rate, score_trend, mean_quiz,
                         last_quiz, theta_norm, attempt_rate]
        """
        mean_mastery = features[0]
        gap_rate     = features[3]
        score_trend  = features[4]
        theta_norm   = features[7]

        score = (
            (1.0 - mean_mastery) * 0.35
            + gap_rate * 0.30
            + max(0.0, -score_trend) * 0.20
            + (1.0 - theta_norm) * 0.15
        )

        if score < 0.35:
            level, proba = 0, [0.80, 0.15, 0.05]
        elif score < 0.60:
            level, proba = 1, [0.15, 0.70, 0.15]
        else:
            level, proba = 2, [0.05, 0.20, 0.75]

        return level, proba

    @staticmethod
    def _generate_recommendation(
        risk_level: int,
        top_gaps: List[Tuple[str, float]],
    ) -> str:
        gap_str = ", ".join(f'"{g[0]}"' for g in top_gaps[:2]) if top_gaps else "N/A"
        messages = {
            0: f"Student is on track. Reinforce mastery of {gap_str}.",
            1: (
                f"Alert: Student may fall behind. Prioritise {gap_str}. "
                "Schedule a tutor session within 48 hours."
            ),
            2: (
                f"CRITICAL: High failure risk detected. Immediate intervention on "
                f"{gap_str}. Notify advisor and increase tutorial frequency."
            ),
        }
        return messages.get(risk_level, "No recommendation available.")
