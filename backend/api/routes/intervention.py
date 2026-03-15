"""
api/routes/intervention.py
---------------------------
POST /intervention/next   — Next Best Learning Action
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Dict, List, Optional

from api.dependencies import (
    get_bkt_engine, get_irt_engine, get_trajectory_engine,
    get_intervention_engine, get_causal_engine,
)
from services.bkt_engine import BKTEngine
from services.irt_engine import IrtEngine
from services.trajectory_engine import TrajectoryEngine
from services.intervention_engine import InterventionEngine, InterventionPlan, ActionType
from services.causal_graph_engine import CausalGraphEngine

router = APIRouter(prefix="/intervention", tags=["Intervention Engine"])


class InterventionRequest(BaseModel):
    student_id: str
    dag_edges: Dict[str, List[str]] = {}
    concept_names: Dict[str, str]   = {}
    engagement_score: float = Field(0.7, ge=0.0, le=1.0,
        description="Student engagement level: 0=disengaged, 1=highly engaged")
    preferred_modalities: Optional[List[str]] = Field(
        None,
        description="E.g. ['video', 'text', 'interactive', 'audio', 'visual']",
    )


class ActionOut(BaseModel):
    action: str
    target_concept_id: str
    score: float
    rationale: str
    urgency: float
    cognitive_fit: float
    weakness_alignment: float


class InterventionResponse(BaseModel):
    student_id: str
    primary_action: ActionOut
    fallback_actions: List[ActionOut]
    explanation: str
    root_cause_concepts: List[str]


@router.post(
    "/next",
    response_model=InterventionResponse,
    summary="Select Next Best Learning Action for a student",
)
async def next_intervention(
    payload: InterventionRequest,
    bkt:    BKTEngine           = Depends(get_bkt_engine),
    irt:    IrtEngine           = Depends(get_irt_engine),
    traj:   TrajectoryEngine    = Depends(get_trajectory_engine),
    engine: InterventionEngine  = Depends(get_intervention_engine),
    causal: CausalGraphEngine   = Depends(get_causal_engine),
) -> InterventionResponse:
    """
    Selects the highest-scoring (action × concept) pair from:

    `Score = 0.30*urgency + 0.15*cognitive_fit + 0.30*weakness_alignment
           + 0.10*modality_pref + 0.15*prereq_coverage`

    Action types: `explanation`, `targeted_practice`, `prerequisite_review`,
    `slide_generation`, `video_generation`, `podcast_generation`.

    Returns the primary recommendation and ranked fallbacks.
    """
    mastery_map = bkt.get_student_state(payload.student_id)
    theta       = irt.get_student_theta(payload.student_id)

    # Get trajectory data
    traj_report = traj.forecast(
        student_id=payload.student_id,
        mastery_map=mastery_map,
        dag_edges=payload.dag_edges,
    )

    # Get root cause concepts
    all_diags = causal.diagnose_all_gaps(
        mastery_map=mastery_map,
        dag_edges=payload.dag_edges,
        concept_names=payload.concept_names,
    )
    root_causes = list({
        rc.concept_id
        for diag in all_diags
        for rc in diag.root_causes[:2]
    })

    # Run intervention selection
    plan: InterventionPlan = engine.select(
        student_id=payload.student_id,
        trajectories=traj_report.concept_trajectories,
        root_cause_concepts=root_causes,
        irt_theta=theta,
        engagement_score=payload.engagement_score,
        preferred_modalities=payload.preferred_modalities,
    )

    def to_out(c) -> ActionOut:
        return ActionOut(
            action=c.action.value,
            target_concept_id=c.target_concept_id,
            score=c.score,
            rationale=c.rationale,
            urgency=c.urgency,
            cognitive_fit=c.cognitive_fit,
            weakness_alignment=c.weakness_alignment,
        )

    return InterventionResponse(
        student_id=payload.student_id,
        primary_action=to_out(plan.primary_action),
        fallback_actions=[to_out(f) for f in plan.fallback_actions],
        explanation=plan.explanation,
        root_cause_concepts=root_causes,
    )
