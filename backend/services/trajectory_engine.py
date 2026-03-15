"""
services/trajectory_engine.py
-------------------------------
Learning Trajectory Forecasting.

Models
──────
1. BKT-based mastery projection:
   Mastery_{t+n} = Mastery_t + (1 - Mastery_t) * (1 - (1 - P(T))^n)

2. Learning velocity (exponential smoothing):
   Velocity(c) = α * ΔMastery_recent + (1-α) * Velocity_prior

3. Time-to-mastery estimation:
   t* = ln((1 - target) / (1 - Mastery_t)) / ln(1 - P(T))
   (derived from BKT geometric series inversion)

4. Pass probability (logistic mapping of projected mastery):
   P(pass) = 1 / (1 + exp(-k * (Mastery_projected - pass_threshold)))

5. Concept fragility:
   Fragility(c) = 0.4 * uncertainty + 0.3 * inconsistency + 0.3 * prereq_instability
   Where uncertainty  = 1 - mastery
         inconsistency = std(recent_correct_sequence)
         prereq_instability = mean(1 - p_know(prereqs))
"""
from __future__ import annotations

import math
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)
_cfg   = get_settings()

PASS_THRESHOLD  = 0.75       # mastery >= this = passing the concept
LOGISTIC_SLOPE  = 8.0        # sharpness of pass probability curve
VELOCITY_ALPHA  = 0.4        # EMA weight for learning velocity
N_FORECAST_STEPS = 10        # number of future interactions to simulate


@dataclass
class ConceptTrajectory:
    concept_id: str
    current_mastery: float
    projected_mastery: float         # after N_FORECAST_STEPS more attempts
    learning_velocity: float         # ΔMastery per attempt (recent EMA)
    time_to_mastery_attempts: float  # expected attempts to reach PASS_THRESHOLD
    pass_probability: float          # P(student passes this concept)
    fragility: float                 # 0=stable, 1=fragile
    trajectory_points: List[float]   # mastery at each future step


@dataclass
class TrajectoryReport:
    student_id: str
    concept_trajectories: List[ConceptTrajectory]
    overall_pass_probability: float   # geometric mean across all concepts
    high_risk_concepts: List[str]     # concepts with pass_prob < 0.4
    fastest_improving: List[str]      # top-3 by learning velocity
    estimated_study_sessions: float   # total sessions to master all gaps


class TrajectoryEngine:
    """
    Forecasts mastery evolution for each concept in a student's knowledge state.
    """

    def __init__(self) -> None:
        self._velocity_cache: Dict[str, Dict[str, float]] = {}   # student → {concept → velocity}
        self._history_cache:  Dict[str, Dict[str, List[float]]] = {}  # student → {concept → [p_know]}

    # ── Public API ───────────────────────────────────────────────

    def record_mastery_snapshot(
        self,
        student_id: str,
        concept_id: str,
        p_know: float,
    ) -> None:
        """Call after every BKT update to maintain history for velocity calc."""
        self._history_cache.setdefault(student_id, {}).setdefault(concept_id, [])
        history = self._history_cache[student_id][concept_id]
        history.append(p_know)
        if len(history) > 20:
            history.pop(0)   # keep last 20 snapshots

        # Update velocity (EMA of delta)
        if len(history) >= 2:
            delta = history[-1] - history[-2]
            prev_v = self._velocity_cache.get(student_id, {}).get(concept_id, 0.0)
            new_v  = VELOCITY_ALPHA * delta + (1 - VELOCITY_ALPHA) * prev_v
            self._velocity_cache.setdefault(student_id, {})[concept_id] = new_v

    def forecast(
        self,
        student_id: str,
        mastery_map: Dict[str, float],
        dag_edges: Dict[str, List[str]],
        bkt_learn: float = _cfg.BKT_LEARN,
        bkt_slip: float  = _cfg.BKT_SLIP,
        interaction_history: Optional[Dict[str, List[bool]]] = None,
    ) -> TrajectoryReport:
        """
        Generate full trajectory forecast for a student.
        """
        trajectories: List[ConceptTrajectory] = []
        velocity_map = self._velocity_cache.get(student_id, {})
        history_map  = self._history_cache.get(student_id, {})

        for cid, p_know in mastery_map.items():
            velocity      = velocity_map.get(cid, 0.0)
            history       = history_map.get(cid, [p_know])
            interactions  = (interaction_history or {}).get(cid, [])

            traj = self._forecast_concept(
                concept_id=cid,
                p_know=p_know,
                velocity=velocity,
                history=history,
                prereq_mastery=[mastery_map.get(p, 0.5) for p in dag_edges.get(cid, [])],
                bkt_learn=bkt_learn,
                bkt_slip=bkt_slip,
                interactions=interactions,
            )
            trajectories.append(traj)

        # Overall pass probability (geometric mean)
        if trajectories:
            pass_probs = [t.pass_probability for t in trajectories]
            overall_pass = float(np.exp(np.mean(np.log(np.clip(pass_probs, 1e-6, 1.0)))))
        else:
            overall_pass = 1.0

        # Derived lists
        high_risk = [
            t.concept_id for t in trajectories if t.pass_probability < 0.4
        ]
        fastest = sorted(
            trajectories, key=lambda t: t.learning_velocity, reverse=True
        )[:3]
        fastest_ids = [t.concept_id for t in fastest if t.learning_velocity > 0]

        total_sessions = sum(
            max(0.0, t.time_to_mastery_attempts)
            for t in trajectories if t.current_mastery < PASS_THRESHOLD
        ) / max(len(mastery_map), 1)

        logger.info(
            "trajectory_forecast",
            student=student_id,
            n_concepts=len(trajectories),
            overall_pass=round(overall_pass, 3),
            high_risk=high_risk,
        )

        return TrajectoryReport(
            student_id=student_id,
            concept_trajectories=trajectories,
            overall_pass_probability=round(overall_pass, 4),
            high_risk_concepts=high_risk,
            fastest_improving=fastest_ids,
            estimated_study_sessions=round(total_sessions, 1),
        )

    # ── Per-concept forecast ─────────────────────────────────────

    def _forecast_concept(
        self,
        concept_id: str,
        p_know: float,
        velocity: float,
        history: List[float],
        prereq_mastery: List[float],
        bkt_learn: float,
        bkt_slip: float,
        interactions: List[bool],
    ) -> ConceptTrajectory:
        """
        Project mastery forward N_FORECAST_STEPS attempts using BKT formula:
          Mastery_{t+1} = Mastery_t + (1 - Mastery_t) * learn
                          (simplified: no slip in projection)
        """
        # Simulate N future steps
        pts = [p_know]
        m   = p_know
        for _ in range(N_FORECAST_STEPS):
            m = m + (1.0 - m) * bkt_learn
            m = min(m, 1.0)
            pts.append(round(m, 4))

        projected = pts[-1]

        # Time-to-mastery (BKT geometric series inversion)
        if p_know >= PASS_THRESHOLD:
            ttm = 0.0
        elif bkt_learn > 0:
            ratio = (1.0 - PASS_THRESHOLD) / max(1.0 - p_know, 1e-6)
            ttm   = math.log(ratio) / math.log(max(1.0 - bkt_learn, 1e-9))
            ttm   = max(0.0, ttm)
        else:
            ttm = float("inf")

        # Pass probability (logistic of projected mastery)
        pass_prob = 1.0 / (1.0 + math.exp(-LOGISTIC_SLOPE * (projected - PASS_THRESHOLD)))

        # Fragility
        uncertainty  = 1.0 - p_know
        inconsistency = float(np.std(history[-10:])) if len(history) >= 3 else 0.5
        prereq_instab = float(np.mean([1.0 - pm for pm in prereq_mastery])) if prereq_mastery else 0.0
        fragility = 0.4 * uncertainty + 0.3 * inconsistency + 0.3 * prereq_instab

        return ConceptTrajectory(
            concept_id=concept_id,
            current_mastery=round(p_know, 4),
            projected_mastery=round(projected, 4),
            learning_velocity=round(velocity, 5),
            time_to_mastery_attempts=round(ttm, 1),
            pass_probability=round(float(pass_prob), 4),
            fragility=round(float(np.clip(fragility, 0.0, 1.0)), 4),
            trajectory_points=pts,
        )
