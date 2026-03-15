"""
api/routes/trajectory.py
--------------------------
POST /trajectory/predict   — Forecast mastery evolution
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Dict, List, Optional

from api.dependencies import get_bkt_engine, get_irt_engine, get_trajectory_engine
from services.bkt_engine import BKTEngine
from services.irt_engine import IrtEngine
from services.trajectory_engine import TrajectoryEngine, TrajectoryReport

router = APIRouter(prefix="/trajectory", tags=["Trajectory Forecasting"])


class TrajectoryRequest(BaseModel):
    student_id: str
    dag_edges: Dict[str, List[str]] = Field(
        default={},
        description="concept_id → [prerequisite_ids] for fragility calculation",
    )


class ConceptTrajectoryOut(BaseModel):
    concept_id: str
    current_mastery: float
    projected_mastery: float
    learning_velocity: float
    time_to_mastery_attempts: float
    pass_probability: float
    fragility: float
    trajectory_points: List[float]


class TrajectoryResponse(BaseModel):
    student_id: str
    concept_trajectories: List[ConceptTrajectoryOut]
    overall_pass_probability: float
    high_risk_concepts: List[str]
    fastest_improving: List[str]
    estimated_study_sessions: float
    interpretation: str


@router.post(
    "/predict",
    response_model=TrajectoryResponse,
    summary="Forecast mastery trajectories for all concepts",
)
async def predict_trajectory(
    payload: TrajectoryRequest,
    bkt:  BKTEngine        = Depends(get_bkt_engine),
    irt:  IrtEngine        = Depends(get_irt_engine),
    traj: TrajectoryEngine = Depends(get_trajectory_engine),
) -> TrajectoryResponse:
    """
    Predict how each concept's mastery will evolve over the next
    10 learning interactions using BKT transition parameters.

    **Formulas used:**
    - `Mastery_{t+n} = Mastery_t + (1-Mastery_t)(1-(1-P(T))^n)`
    - `PassProb = σ(8 × (projected_mastery - 0.75))`
    - `Fragility = 0.4*uncertainty + 0.3*inconsistency + 0.3*prereq_instability`
    - `TimeToMastery = log((1-target)/(1-current)) / log(1-P(T))`

    Use this to show judges a live learning curve graph on the dashboard.
    """
    mastery_map = bkt.get_student_state(payload.student_id)

    report: TrajectoryReport = traj.forecast(
        student_id=payload.student_id,
        mastery_map=mastery_map,
        dag_edges=payload.dag_edges,
    )

    # Build human-readable interpretation
    if report.overall_pass_probability >= 0.75:
        interp = (
            f"Student is on track. Overall pass probability: "
            f"{report.overall_pass_probability:.0%}. "
            f"Estimated {report.estimated_study_sessions:.1f} sessions to full mastery."
        )
    elif report.overall_pass_probability >= 0.50:
        interp = (
            f"Student needs targeted support on: {', '.join(report.high_risk_concepts)}. "
            f"Pass probability: {report.overall_pass_probability:.0%}."
        )
    else:
        interp = (
            f"Student is at significant risk of course failure. "
            f"Immediate intervention required on: {', '.join(report.high_risk_concepts)}. "
            f"Pass probability: {report.overall_pass_probability:.0%}."
        )

    trajectories_out = [
        ConceptTrajectoryOut(
            concept_id=t.concept_id,
            current_mastery=t.current_mastery,
            projected_mastery=t.projected_mastery,
            learning_velocity=t.learning_velocity,
            time_to_mastery_attempts=t.time_to_mastery_attempts,
            pass_probability=t.pass_probability,
            fragility=t.fragility,
            trajectory_points=t.trajectory_points,
        )
        for t in report.concept_trajectories
    ]
    trajectories_out.sort(key=lambda x: x.pass_probability)

    return TrajectoryResponse(
        student_id=payload.student_id,
        concept_trajectories=trajectories_out,
        overall_pass_probability=report.overall_pass_probability,
        high_risk_concepts=report.high_risk_concepts,
        fastest_improving=report.fastest_improving,
        estimated_study_sessions=report.estimated_study_sessions,
        interpretation=interp,
    )
