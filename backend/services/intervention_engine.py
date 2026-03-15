"""
services/intervention_engine.py
---------------------------------
Next Best Learning Action (NBA) Selection Engine.

Decision Model
──────────────
Score(action, concept) =
  w1 * urgency_fit(action, concept)       # how urgent is this concept?
  w2 * cognitive_fit(action, student)     # match to cognitive load level
  w3 * weakness_alignment(action, concept) # does action target the right gap?
  w4 * modality_preference(action, student) # preferred learning format
  w5 * prerequisite_coverage(action, chain) # does it address root causes?

Action Types
─────────────
  EXPLANATION       — text-based explanation (LLM RAG chat)
  TARGETED_PRACTICE — adaptive quiz (IRT-selected difficulty)
  PREREQUISITE_REVIEW — study a prerequisite concept first
  SLIDE_GENERATION  — generate slide deck spec
  VIDEO_GENERATION  — generate video outline spec
  PODCAST_GENERATION — generate podcast script spec
"""
from __future__ import annotations

import numpy as np
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional

from core.logger import get_logger
from services.trajectory_engine import ConceptTrajectory

logger = get_logger(__name__)


# ── Action Types ─────────────────────────────────────────────

class ActionType(str, Enum):
    EXPLANATION        = "explanation"
    TARGETED_PRACTICE  = "targeted_practice"
    PREREQUISITE_REVIEW = "prerequisite_review"
    SLIDE_GENERATION   = "slide_generation"
    VIDEO_GENERATION   = "video_generation"
    PODCAST_GENERATION = "podcast_generation"


# Cognitive load profile for each action (1=low, 5=high)
ACTION_COGNITIVE_LOAD: Dict[ActionType, float] = {
    ActionType.EXPLANATION:        2.0,
    ActionType.TARGETED_PRACTICE:  3.5,
    ActionType.PREREQUISITE_REVIEW: 2.5,
    ActionType.SLIDE_GENERATION:   1.5,
    ActionType.VIDEO_GENERATION:   1.0,
    ActionType.PODCAST_GENERATION: 1.0,
}

# Scoring weights
W1_URGENCY   = 0.30
W2_COGNITIVE = 0.15
W3_WEAKNESS  = 0.30
W4_MODALITY  = 0.10
W5_PREREQ    = 0.15


@dataclass
class InterventionCandidate:
    action: ActionType
    target_concept_id: str
    score: float
    rationale: str
    urgency: float
    cognitive_fit: float
    weakness_alignment: float


@dataclass
class InterventionPlan:
    student_id: str
    primary_action: InterventionCandidate
    fallback_actions: List[InterventionCandidate]
    explanation: str


class InterventionEngine:
    """
    Scores every possible (action × concept) pair and returns
    the ranked Next Best Actions for a student.
    """

    def __init__(self) -> None:
        pass

    def select(
        self,
        student_id: str,
        trajectories: List[ConceptTrajectory],
        root_cause_concepts: List[str],      # from CausalGraphEngine
        irt_theta: float = 0.0,
        engagement_score: float = 0.7,       # 0=disengaged, 1=highly engaged
        preferred_modalities: Optional[List[str]] = None,
        n_candidates: int = 5,
    ) -> InterventionPlan:
        """
        Score all [action × concept] pairs and return top-ranked plan.
        """
        modalities = set(preferred_modalities or [])
        candidates: List[InterventionCandidate] = []

        # Student cognitive load estimate: high theta → can handle harder tasks
        student_load_capacity = float(np.clip((irt_theta + 4.0) / 8.0, 0.0, 1.0))

        for traj in trajectories:
            if traj.current_mastery >= 0.85:
                continue   # already mastered

            for action in ActionType:
                score, breakdown = self._score_action(
                    action=action,
                    traj=traj,
                    root_cause_concepts=root_cause_concepts,
                    student_load_capacity=student_load_capacity,
                    engagement_score=engagement_score,
                    preferred_modalities=modalities,
                )
                rationale = self._build_rationale(action, traj, breakdown)
                candidates.append(InterventionCandidate(
                    action=action,
                    target_concept_id=traj.concept_id,
                    score=round(score, 4),
                    rationale=rationale,
                    urgency=breakdown["urgency"],
                    cognitive_fit=breakdown["cognitive_fit"],
                    weakness_alignment=breakdown["weakness_alignment"],
                ))

        candidates.sort(key=lambda c: c.score, reverse=True)
        primary   = candidates[0] if candidates else self._fallback_action(student_id)
        fallbacks = candidates[1:n_candidates]

        plan_explanation = (
            f"Primary recommendation: {primary.action.value} on concept "
            f"'{primary.target_concept_id}' (score={primary.score:.3f}). "
            f"{primary.rationale}"
        )

        logger.info(
            "intervention_selected",
            student=student_id,
            action=primary.action,
            concept=primary.target_concept_id,
            score=primary.score,
        )

        return InterventionPlan(
            student_id=student_id,
            primary_action=primary,
            fallback_actions=fallbacks,
            explanation=plan_explanation,
        )

    # ── Scoring sub-functions ─────────────────────────────────

    def _score_action(
        self,
        action: ActionType,
        traj: ConceptTrajectory,
        root_cause_concepts: List[str],
        student_load_capacity: float,
        engagement_score: float,
        preferred_modalities: set,
    ) -> tuple[float, dict]:

        # 1. Urgency fit: high urgency = low pass probability + high fragility
        urgency = float(
            0.6 * (1.0 - traj.pass_probability)
            + 0.4 * traj.fragility
        )

        # Extra urgency boost for root-cause concepts
        if traj.concept_id in root_cause_concepts:
            urgency = min(urgency * 1.3, 1.0)

        # 2. Cognitive fit: match action load to student capacity
        action_load = ACTION_COGNITIVE_LOAD[action] / 5.0
        cognitive_fit = 1.0 - abs(action_load - student_load_capacity)

        # 3. Weakness alignment: does this action address the gap type?
        weakness_alignment = self._compute_weakness_alignment(action, traj)

        # 4. Modality preference
        action_modality = self._action_modality(action)
        modality_pref = 1.0 if (not preferred_modalities or action_modality in preferred_modalities) else 0.5

        # 5. Prerequisite coverage
        prereq_coverage = 1.0 if (
            action  == ActionType.PREREQUISITE_REVIEW
            and traj.concept_id in root_cause_concepts
        ) else 0.5

        score = (
            W1_URGENCY   * urgency
            + W2_COGNITIVE * cognitive_fit
            + W3_WEAKNESS  * weakness_alignment
            + W4_MODALITY  * modality_pref
            + W5_PREREQ    * prereq_coverage
        )

        # Engagement boost for passive modalities when engagement is low
        if engagement_score < 0.4 and action in {
            ActionType.VIDEO_GENERATION, ActionType.PODCAST_GENERATION
        }:
            score *= 1.15

        return float(np.clip(score, 0.0, 1.0)), {
            "urgency": round(urgency, 3),
            "cognitive_fit": round(cognitive_fit, 3),
            "weakness_alignment": round(weakness_alignment, 3),
            "modality_pref": round(modality_pref, 3),
            "prereq_coverage": round(prereq_coverage, 3),
        }

    @staticmethod
    def _compute_weakness_alignment(action: ActionType, traj: ConceptTrajectory) -> float:
        """High fragility → explanation/review.  Low mastery → practice.  Root cause → prereq review."""
        if traj.fragility > 0.7:
            return 1.0 if action in {ActionType.EXPLANATION, ActionType.VIDEO_GENERATION} else 0.4
        if traj.current_mastery < 0.35:
            return 1.0 if action == ActionType.PREREQUISITE_REVIEW else 0.6
        if traj.learning_velocity > 0.02:
            return 1.0 if action == ActionType.TARGETED_PRACTICE else 0.6
        return 0.7   # generalist fit

    @staticmethod
    def _action_modality(action: ActionType) -> str:
        mapping = {
            ActionType.EXPLANATION:        "text",
            ActionType.TARGETED_PRACTICE:  "interactive",
            ActionType.PREREQUISITE_REVIEW: "text",
            ActionType.SLIDE_GENERATION:   "visual",
            ActionType.VIDEO_GENERATION:   "video",
            ActionType.PODCAST_GENERATION: "audio",
        }
        return mapping.get(action, "text")

    @staticmethod
    def _build_rationale(action: ActionType, traj: ConceptTrajectory, breakdown: dict) -> str:
        templates = {
            ActionType.EXPLANATION:
                f"Concept '{traj.concept_id}' is fragile (score={traj.fragility:.2f}). A clear text explanation will stabilise understanding.",
            ActionType.TARGETED_PRACTICE:
                f"Current mastery {traj.current_mastery:.0%}. Targeted quiz items at optimal IRT difficulty will accelerate skill acquisition.",
            ActionType.PREREQUISITE_REVIEW:
                f"Prerequisite gaps are destabilising '{traj.concept_id}'. Reviewing foundations will unlock faster top-level mastery.",
            ActionType.SLIDE_GENERATION:
                f"Visual summary of '{traj.concept_id}' will reinforce conceptual structure for this visual learner.",
            ActionType.VIDEO_GENERATION:
                f"Short video walkthrough of '{traj.concept_id}' targets low engagement with high-retention passive media.",
            ActionType.PODCAST_GENERATION:
                f"Audio explanation of '{traj.concept_id}' suits flexible study habits and spaced repetition review.",
        }
        return templates.get(action, "Recommended based on current learner state.")

    @staticmethod
    def _fallback_action(student_id: str) -> InterventionCandidate:
        return InterventionCandidate(
            action=ActionType.EXPLANATION,
            target_concept_id="unknown",
            score=0.0,
            rationale="No specific weak concept identified — general explanation recommended.",
            urgency=0.0,
            cognitive_fit=0.5,
            weakness_alignment=0.5,
        )
