"""
services/irt_engine.py
-----------------------
Item Response Theory (IRT) — 3-Parameter Logistic (3PL) Model

Mathematical Model
──────────────────
P(correct | θ, a, b, c) = c + (1 - c) / (1 + exp(-a * (θ - b)))

Where:
  θ = student ability (latent trait, estimated via EAP)
  a = item discrimination
  b = item difficulty
  c = pseudo-guessing parameter

Ability Estimation
──────────────────
We use Expected A Posteriori (EAP) estimation with a N(0,1) prior.
This avoids slow EM loops by a single Gaussian quadrature pass — O(Q*I)
where Q = quadrature points, I = items answered.
"""
from __future__ import annotations

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple

from core.logger import get_logger

logger = get_logger(__name__)

# Gaussian quadrature points and weights for N(0,1) prior
_Q_POINTS = 41
_THETA_GRID = np.linspace(-4.0, 4.0, _Q_POINTS)      # ability grid
_PRIOR_WEIGHTS = np.exp(-0.5 * _THETA_GRID**2)        # unnormalised N(0,1)
_PRIOR_WEIGHTS /= _PRIOR_WEIGHTS.sum()


@dataclass
class IRTItem:
    item_id: str
    discrimination: float = 1.0   # a
    difficulty: float = 0.0       # b
    guessing: float = 0.25        # c


@dataclass
class StudentIRTState:
    student_id: str
    theta: float = 0.0             # current ability estimate
    theta_se: float = 1.0          # standard error
    responses: List[Dict] = field(default_factory=list)


class IRTEngine:
    """
    3PL IRT ability estimator using EAP with Gaussian quadrature.

    Time Complexity:  O(Q * I) for full re-estimation.
    Incremental update adds only O(Q) per new response.
    """

    def __init__(self) -> None:
        self._items: Dict[str, IRTItem] = {}
        self._states: Dict[str, StudentIRTState] = {}

    # ── Public API ──────────────────────────────────────────────

    def register_item(
        self,
        item_id: str,
        discrimination: float = 1.0,
        difficulty: float = 0.0,
        guessing: float = 0.25,
    ) -> None:
        self._items[item_id] = IRTItem(item_id, discrimination, difficulty, guessing)

    def get_or_create_state(self, student_id: str) -> StudentIRTState:
        if student_id not in self._states:
            self._states[student_id] = StudentIRTState(student_id=student_id)
        return self._states[student_id]

    def update_response(
        self,
        student_id: str,
        item_id: str,
        correct: bool,
    ) -> Tuple[float, float]:
        """
        Record a student's response and update their ability estimate (EAP).
        Returns (theta_estimate, std_error).
        """
        if item_id not in self._items:
            # Auto-register with defaults if unseen
            self.register_item(item_id)

        state = self.get_or_create_state(student_id)
        state.responses.append({"item_id": item_id, "correct": int(correct)})

        theta, se = self._eap_estimate(state)
        state.theta = theta
        state.theta_se = se

        logger.debug(
            "irt_update",
            student=student_id,
            item=item_id,
            correct=correct,
            theta=round(theta, 4),
            se=round(se, 4),
        )
        return theta, se

    def expected_score(self, student_id: str, item_id: str) -> float:
        """P(correct) for student on item given current theta."""
        state = self.get_or_create_state(student_id)
        item = self._items.get(item_id, IRTItem(item_id=item_id))
        return float(self._p3pl(state.theta, item))

    def recommend_next_difficulty(self, student_id: str) -> float:
        """
        Return optimal next item difficulty for CAT (Computerised Adaptive Testing).
        Maximises Fisher information at current theta.
        """
        state = self.get_or_create_state(student_id)
        return state.theta  # optimal b ≈ θ for maximum information

    def get_ability_summary(self, student_id: str) -> Dict:
        state = self.get_or_create_state(student_id)
        import math
        return {
            "student_id": student_id,
            "theta": round(state.theta, 4),
            "theta_se": round(state.theta_se, 4),
            "n_responses": len(state.responses),
            "percentile": round(float(
                100 * 0.5 * (1 + math.erf(state.theta / (2 ** 0.5)))
            ), 1),
        }

    def get_student_theta(self, student_id: str) -> float:
        """Return current ability estimate for student (default 0.0)."""
        state = self._states.get(student_id)
        return state.theta if state else 0.0

    def get_student_se(self, student_id: str) -> float:
        """Return standard error of ability estimate (default 1.0)."""
        state = self._states.get(student_id)
        return state.theta_se if state else 1.0

    def get_percentile(self, student_id: str) -> float:
        """Return percentile of theta among N(0,1) population."""
        import math
        theta = self.get_student_theta(student_id)
        return round(100 * 0.5 * (1 + math.erf(theta / (2**0.5))), 1)

    def batch_update(
        self,
        student_id: str,
        responses: List[Tuple[str, bool]],
    ) -> Tuple[float, float]:
        """Update ability estimate from a list of (item_id, correct) pairs."""
        theta, se = 0.0, 1.0
        for item_id, correct in responses:
            theta, se = self.update_response(student_id, item_id, correct)
        return theta, se

    # ── Private Helpers ─────────────────────────────────────────

    @staticmethod
    def _p3pl(theta: float, item: IRTItem) -> float:
        """3PL probability correct. O(1)."""
        z = item.discrimination * (theta - item.difficulty)
        return item.guessing + (1.0 - item.guessing) / (1.0 + np.exp(-z))

    def _eap_estimate(self, state: StudentIRTState) -> Tuple[float, float]:
        """
        Expected A Posteriori estimation over Gaussian quadrature grid.
        O(Q * I) — Q=41 quadrature points, I = number of responses.
        """
        log_likelihood = np.zeros(_Q_POINTS)

        for resp in state.responses:
            item = self._items.get(resp["item_id"], IRTItem(item_id=resp["item_id"]))
            p = np.array([self._p3pl(th, item) for th in _THETA_GRID])
            p = np.clip(p, 1e-9, 1.0 - 1e-9)
            if resp["correct"]:
                log_likelihood += np.log(p)
            else:
                log_likelihood += np.log(1.0 - p)

        # Numerical stability via log-sum normalisation
        log_posterior = log_likelihood + np.log(_PRIOR_WEIGHTS + 1e-12)
        log_posterior -= log_posterior.max()
        posterior = np.exp(log_posterior)
        posterior /= posterior.sum()

        theta_eap = float(np.dot(posterior, _THETA_GRID))
        theta_var = float(np.dot(posterior, (_THETA_GRID - theta_eap) ** 2))
        return theta_eap, float(np.sqrt(theta_var))


# Alias for new services that use IrtEngine spelling
IrtEngine = IRTEngine


# Type alias for item parameters (used by Assessment engine)
class ItemParameters:
    """Simple DTO for IRT item parameters."""
    def __init__(self, item_id: str, discrimination: float = 1.0,
                 difficulty: float = 0.0, guessing: float = 0.25):
        self.item_id = item_id
        self.discrimination = discrimination
        self.difficulty = difficulty
        self.guessing = guessing

