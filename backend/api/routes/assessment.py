"""
api/routes/assessment.py
--------------------------
POST /assessment/generate   — Generate an IRT-adaptive quiz
POST /assessment/submit     — Submit attempt, trigger closed-loop update
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

from api.dependencies import (
    get_bkt_engine, get_assessment_engine, get_post_intervention_engine,
)
from services.bkt_engine import BKTEngine
from services.assessment_engine import AssessmentEngine, Quiz, QuizAttempt
from services.post_intervention_update import PostInterventionUpdateEngine

router = APIRouter(prefix="/assessment", tags=["Adaptive Assessment"])

# In-memory quiz store (use Redis in production)
_active_quizzes: Dict[str, Quiz] = {}


# ── Generate ─────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    student_id: str
    concept_id: str
    n_items: int = Field(5, ge=2, le=15)


class QuizItemOut(BaseModel):
    item_id: str
    concept_id: str
    question: str
    options: List[str]
    difficulty_b: float
    discrimination_a: float
    irt_information: float
    hint: Optional[str] = None


class GenerateResponse(BaseModel):
    quiz_id: str
    student_id: str
    concept_id: str
    theta_at_generation: float
    items: List[QuizItemOut]
    n_items: int


@router.post(
    "/generate",
    response_model=GenerateResponse,
    summary="Generate an IRT-adaptive quiz targeting a concept",
)
async def generate_quiz(
    payload: GenerateRequest,
    bkt:    BKTEngine         = Depends(get_bkt_engine),
    assess: AssessmentEngine  = Depends(get_assessment_engine),
    piu:    PostInterventionUpdateEngine = Depends(get_post_intervention_engine),
) -> GenerateResponse:
    """
    Generates an adaptive quiz using **3PL Fisher Information** item selection.

    Items are chosen to maximise information at the student's current IRT θ.
    Questions are distributed across difficulties ±1.5 around θ if the
    item bank is empty (stubs — fill with LLM).

    Also records the student's pre-intervention state for later delta computation.
    """
    # Record pre-state for closed-loop update
    piu.record_pre_state(
        student_id=payload.student_id,
        concept_id=payload.concept_id,
    )

    quiz = assess.generate_quiz(
        student_id=payload.student_id,
        concept_id=payload.concept_id,
        n_items=payload.n_items,
    )

    # Store for submission
    _active_quizzes[quiz.quiz_id] = quiz

    return GenerateResponse(
        quiz_id=quiz.quiz_id,
        student_id=quiz.student_id,
        concept_id=quiz.concept_id,
        theta_at_generation=quiz.theta_at_generation,
        items=[
            QuizItemOut(
                item_id=item.item_id,
                concept_id=item.concept_id,
                question=item.question,
                options=item.options,
                difficulty_b=item.difficulty_b,
                discrimination_a=item.discrimination_a,
                irt_information=item.irt_information,
                hint=item.hint,
            )
            for item in quiz.items
        ],
        n_items=len(quiz.items),
    )


# ── Submit ────────────────────────────────────────────────────

class SubmitRequest(BaseModel):
    quiz_id: str
    student_id: str
    responses: Dict[str, int] = Field(
        ...,
        description="item_id → chosen option index (0-based)",
    )
    hints_used: Dict[str, int] = Field(
        default={},
        description="item_id → number of hints revealed",
    )
    time_taken_seconds: Optional[float] = None


class PerItemOut(BaseModel):
    item_id: str
    question: str
    is_correct: bool
    correct_index: int
    chosen: int
    explanation: str
    difficulty_b: float


class SubmitResponse(BaseModel):
    quiz_id: str
    student_id: str
    concept_id: str
    score: float
    n_correct: int
    n_total: int
    per_item: List[PerItemOut]

    # Closed-loop intelligence outputs
    mastery_pre: float
    mastery_post: float
    mastery_gain: float
    learning_velocity: float
    effectiveness_score: float
    fragility_post: float
    retention_confidence: float
    hint_dependency_ratio: float
    intervention_worthwhile: bool
    feedback_message: str


@router.post(
    "/submit",
    response_model=SubmitResponse,
    summary="Submit quiz attempt and trigger closed-loop twin update",
)
async def submit_quiz(
    payload: SubmitRequest,
    piu:    PostInterventionUpdateEngine = Depends(get_post_intervention_engine),
) -> SubmitResponse:
    """
    Submits a completed quiz and triggers the **full closed-loop update**:

    1. Score each item (MCQ correctness)
    2. Update BKT mastery per item
    3. Re-estimate IRT θ with quiz responses
    4. Compute `EffectivenessScore = 0.4*MasteryGain + 0.3*QuizGain + 0.2*ConfidenceGain - 0.1*HintPenalty`
    5. Compute `Fragility` and `RetentionConfidence`
    6. Update `TrajectoryEngine` velocity

    Returns the updated Digital Twin metrics instantly.
    """
    quiz = _active_quizzes.get(payload.quiz_id)
    if not quiz:
        raise HTTPException(
            status_code=404,
            detail=f"Quiz '{payload.quiz_id}' not found. Generate a quiz first."
        )

    attempt = QuizAttempt(
        quiz_id=payload.quiz_id,
        student_id=payload.student_id,
        concept_id=quiz.concept_id,
        responses=payload.responses,
        hints_used=payload.hints_used,
        time_taken_seconds=payload.time_taken_seconds,
    )

    result = piu.process_quiz(quiz=quiz, attempt=attempt)

    # Human-readable feedback
    if result.effectiveness_score >= 0.7:
        fb = f"Excellent! Mastery rose by {result.mastery_gain:.0%}. Keep going — you're on track."
    elif result.effectiveness_score >= 0.4:
        fb = f"Good progress. Mastery gained {result.mastery_gain:.0%}. Review the explanations below."
    else:
        fb = (
            f"This concept needs more work. Mastery change: {result.mastery_gain:.0%}. "
            "Try the prerequisite review or video explanation."
        )

    return SubmitResponse(
        quiz_id=payload.quiz_id,
        student_id=payload.student_id,
        concept_id=quiz.concept_id,
        score=result.quiz_result.score,
        n_correct=result.quiz_result.n_correct,
        n_total=result.quiz_result.n_total,
        per_item=[
            PerItemOut(
                item_id=p["item_id"],
                question=p["question"],
                is_correct=p["is_correct"],
                correct_index=p["correct_index"],
                chosen=p["chosen"],
                explanation=p["explanation"],
                difficulty_b=p["difficulty_b"],
            )
            for p in result.quiz_result.per_item
        ],
        mastery_pre=result.mastery_pre,
        mastery_post=result.mastery_post,
        mastery_gain=result.mastery_gain,
        learning_velocity=result.learning_velocity,
        effectiveness_score=result.effectiveness_score,
        fragility_post=result.fragility_post,
        retention_confidence=result.retention_confidence,
        hint_dependency_ratio=result.quiz_result.hint_dependency_ratio,
        intervention_worthwhile=result.intervention_worthwhile,
        feedback_message=fb,
    )
