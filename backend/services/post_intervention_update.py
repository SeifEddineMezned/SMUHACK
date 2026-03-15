"""
services/post_intervention_update.py
--------------------------------------
Closed-Loop Post-Intervention Update Engine.

After a student completes a study cycle (explanation → quiz → feedback),
this engine computes:

  MasteryGain(c)      = Mastery_post(c) - Mastery_pre(c)
  LearningVelocity(c) = MasteryGain(c) / Δt_hours
  EffectivenessScore  = w1*MasteryGain + w2*QuizScoreGain + w3*ConfidenceGain - w4*HintDependency
  Fragility(c)        = 0.4*uncertainty + 0.3*inconsistency + 0.3*prereq_instability
  RetentionConfidence = α*recent_correctness + β*consistency + γ*delayed_recall

These scores are used by:
  - InterventionEngine  (to refine future action selection)
  - TrajectoryEngine    (as calibration points for velocity)
  - DashboardAPI        (as visual intelligence metrics)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from services.bkt_engine import BKTEngine
from services.irt_engine import IrtEngine
from services.assessment_engine import AssessmentEngine, Quiz, QuizAttempt, QuizResult
from services.trajectory_engine import TrajectoryEngine
from core.logger import get_logger

logger = get_logger(__name__)

# Effectiveness weights
W_MASTERY_GAIN   = 0.40
W_QUIZ_GAIN      = 0.30
W_CONFIDENCE     = 0.20
W_HINT_PENALTY   = 0.10

# Retention confidence weights
ALPHA_RETENTION  = 0.50   # recent correctness
BETA_RETENTION   = 0.30   # consistency over time
GAMMA_RETENTION  = 0.20   # delayed recall (proxied by history variance)


@dataclass
class InterventionRecord:
    """Stores pre-intervention state for delta computation."""
    student_id: str
    concept_id: str
    mastery_pre: float
    theta_pre: float
    quiz_score_pre: float             # quiz score before intervention (0 if first time)
    timestamp: float = field(default_factory=time.time)


@dataclass
class UpdateResult:
    student_id: str
    concept_id: str
    mastery_pre: float
    mastery_post: float
    mastery_gain: float
    learning_velocity: float          # gain / elapsed hours
    effectiveness_score: float        # [0, 1]
    fragility_post: float
    retention_confidence: float
    quiz_result: QuizResult
    intervention_worthwhile: bool     # True if effectiveness > 0.4


class PostInterventionUpdateEngine:
    """
    Orchestrates the closed-loop update cycle:
      1. record_pre_state()   — called before intervention
      2. process_quiz()       — called after quiz submission
      Returns UpdateResult with all computed intelligence metrics.
    """

    def __init__(
        self,
        bkt: BKTEngine,
        irt: IrtEngine,
        assessment: AssessmentEngine,
        trajectory: TrajectoryEngine,
    ) -> None:
        self._bkt    = bkt
        self._irt    = irt
        self._assess = assessment
        self._traj   = trajectory
        self._records: Dict[str, InterventionRecord] = {}   # student_concept → record
        self._quiz_history: Dict[str, List[float]] = {}     # student_concept → [scores]

    # ── Step 1: Record pre-intervention baseline ─────────────────

    def record_pre_state(
        self,
        student_id: str,
        concept_id: str,
    ) -> InterventionRecord:
        """
        Snapshot the student's current state before an intervention begins.
        Call this when a student is about to start a learning asset.
        """
        state = self._bkt.get_student_state(student_id)
        mastery_pre = state.get(concept_id, 0.1)
        theta_pre   = self._irt.get_student_theta(student_id)

        key = f"{student_id}::{concept_id}"
        hist_scores = self._quiz_history.get(key, [])
        quiz_score_pre = hist_scores[-1] if hist_scores else 0.0

        record = InterventionRecord(
            student_id=student_id,
            concept_id=concept_id,
            mastery_pre=mastery_pre,
            theta_pre=theta_pre,
            quiz_score_pre=quiz_score_pre,
        )
        self._records[key] = record
        logger.info("pre_state_recorded", student=student_id,
                    concept=concept_id, mastery_pre=mastery_pre, theta_pre=theta_pre)
        return record

    # ── Step 2: Process quiz, update all engines, compute metrics ─

    def process_quiz(
        self,
        quiz: Quiz,
        attempt: QuizAttempt,
        prerequisite_mastery: Optional[Dict[str, float]] = None,
    ) -> UpdateResult:
        """
        Full closed-loop update:
          1. Score quiz
          2. Update BKT per item
          3. Re-estimate IRT theta
          4. Compute all effectiveness metrics
          5. Update trajectory velocity
        """
        key    = f"{attempt.student_id}::{quiz.concept_id}"
        record = self._records.get(key)

        # Score the quiz
        quiz_result = self._assess.score_attempt(quiz, attempt)

        # 1. Update BKT for each quiz item
        concept_id = quiz.concept_id
        for item_data in quiz_result.per_item:
            self._bkt.update(
                student_id=attempt.student_id,
                concept_id=concept_id,
                correct=item_data["is_correct"],
            )

        # 2. Re-estimate IRT theta with quiz responses
        irt_responses = [
            (item.item_id, quiz_result.per_item[i]["is_correct"])
            for i, item in enumerate(quiz.items)
        ]
        self._irt.batch_update(attempt.student_id, irt_responses)

        # 3. Retrieve post-intervention state
        post_state  = self._bkt.get_student_state(attempt.student_id)
        mastery_post = post_state.get(concept_id, 0.1)
        theta_post   = self._irt.get_student_theta(attempt.student_id)

        # 4. Compute deltas
        mastery_pre  = record.mastery_pre if record else mastery_post - 0.01
        elapsed_hrs  = (time.time() - (record.timestamp if record else time.time())) / 3600
        elapsed_hrs  = max(elapsed_hrs, 1 / 60)   # min 1 minute

        mastery_gain    = mastery_post - mastery_pre
        quiz_score_pre  = record.quiz_score_pre if record else 0.0
        quiz_score_gain = quiz_result.score - quiz_score_pre
        velocity        = mastery_gain / elapsed_hrs

        # 5. Effectiveness score
        # ConfidenceGain = improvement in ability estimate (normalised to [-1,1]→[0,1])
        theta_delta     = theta_post - (record.theta_pre if record else theta_post)
        confidence_gain = float(np.clip(theta_delta / 4.0 + 0.5, 0.0, 1.0))
        hint_penalty    = quiz_result.hint_dependency_ratio

        effectiveness = (
            W_MASTERY_GAIN  * max(mastery_gain, 0.0)
            + W_QUIZ_GAIN   * max(quiz_score_gain, 0.0)
            + W_CONFIDENCE  * confidence_gain
            - W_HINT_PENALTY * hint_penalty
        )
        effectiveness = float(np.clip(effectiveness, 0.0, 1.0))

        # 6. Fragility(c) post-intervention
        hist = self._quiz_history.get(key, [])
        hist.append(quiz_result.score)
        if len(hist) > 10:
            hist.pop(0)
        self._quiz_history[key] = hist

        uncertainty   = 1.0 - mastery_post
        inconsistency = float(np.std(hist)) if len(hist) >= 3 else 0.5
        prereq_inst   = float(np.mean([1.0 - v for v in (prerequisite_mastery or {}).values()])) \
                        if prerequisite_mastery else 0.0
        fragility = 0.4 * uncertainty + 0.3 * inconsistency + 0.3 * prereq_inst
        fragility = float(np.clip(fragility, 0.0, 1.0))

        # 7. Retention confidence
        recent_correct = quiz_result.score
        consistency    = 1.0 - inconsistency
        recall_proxy   = 1.0 - float(np.var(hist)) if len(hist) >= 2 else 0.5
        retention      = (ALPHA_RETENTION * recent_correct
                          + BETA_RETENTION * consistency
                          + GAMMA_RETENTION * recall_proxy)
        retention = float(np.clip(retention, 0.0, 1.0))

        # 8. Update trajectory velocity
        self._traj.record_mastery_snapshot(attempt.student_id, concept_id, mastery_post)

        result = UpdateResult(
            student_id=attempt.student_id,
            concept_id=concept_id,
            mastery_pre=round(mastery_pre, 4),
            mastery_post=round(mastery_post, 4),
            mastery_gain=round(mastery_gain, 4),
            learning_velocity=round(velocity, 5),
            effectiveness_score=round(effectiveness, 4),
            fragility_post=round(fragility, 4),
            retention_confidence=round(retention, 4),
            quiz_result=quiz_result,
            intervention_worthwhile=effectiveness > 0.4,
        )

        logger.info(
            "post_intervention_update",
            student=attempt.student_id,
            concept=concept_id,
            mastery_gain=result.mastery_gain,
            effectiveness=result.effectiveness_score,
            retention=result.retention_confidence,
        )
        return result
