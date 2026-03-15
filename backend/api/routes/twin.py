"""
api/routes/twin.py
-------------------
GET /student/{id}/twin

Returns the Unified Student Digital Twin state vector —
the single most impressive endpoint for a hackathon demo.
"""
from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional

from api.dependencies import (
    get_bkt_engine, get_irt_engine, get_risk_engine,
    get_trajectory_engine, get_causal_engine,
)
from services.bkt_engine import BKTEngine
from services.irt_engine import IrtEngine
from services.risk_engine import RiskEngine
from services.trajectory_engine import TrajectoryEngine
from services.causal_graph_engine import CausalGraphEngine

router = APIRouter(prefix="/student", tags=["Digital Twin"])


class ConceptMasteryItem(BaseModel):
    concept_id: str
    p_know: float
    fragility: float
    velocity: float
    pass_probability: float
    time_to_mastery_attempts: float


class DigitalTwinResponse(BaseModel):
    student_id: str

    # Core ability
    ability_theta: float
    ability_percentile: float
    irt_standard_error: float

    # Risk
    risk_label: str
    risk_level: int
    risk_score: float

    # Mastery
    mastery_vector: Dict[str, float]          # concept_id → p_know
    knowledge_gaps: List[str]                 # concepts below 0.65
    concept_details: List[ConceptMasteryItem]

    # Trajectory
    overall_pass_probability: float
    estimated_study_sessions: float
    fastest_improving: List[str]
    high_risk_concepts: List[str]

    # Root cause
    primary_root_cause: Optional[str]
    causal_chain: List[str]

    # Summary
    strengths: List[str]                      # top-3 mastered concepts
    recommended_focus: str                    # single most impactful next step


@router.get(
    "/{student_id}/twin",
    response_model=DigitalTwinResponse,
    summary="Unified Student Digital Twin State Vector",
)
async def get_digital_twin(
    student_id: str,
    bkt: BKTEngine           = Depends(get_bkt_engine),
    irt: IrtEngine           = Depends(get_irt_engine),
    risk: RiskEngine         = Depends(get_risk_engine),
    traj: TrajectoryEngine   = Depends(get_trajectory_engine),
    causal: CausalGraphEngine = Depends(get_causal_engine),
):
    """
    Return the complete Unified Student Digital Twin state.

    This aggregates:
    - BKT mastery vector
    - IRT ability estimate (θ) with standard error and percentile
    - XGBoost risk classification
    - Trajectory projections (fragility, velocity, pass probability per concept)
    - Root cause of primary knowledge gap
    - Actionable focus recommendation

    **Ideal for a live hackathon dashboard.**
    """
    # 1. BKT mastery state
    mastery_map = bkt.get_student_state(student_id)
    if not mastery_map:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for student '{student_id}'. Run /ingest/interaction first."
        )

    gaps = [cid for cid, p in mastery_map.items() if p < 0.65]
    strengths = sorted(mastery_map, key=mastery_map.get, reverse=True)[:3]   # type: ignore

    # 2. IRT ability
    theta    = irt.get_student_theta(student_id)
    theta_se = irt.get_student_se(student_id)
    pct      = irt.get_percentile(student_id)

    # 3. Risk (heuristic, no quiz_scores needed for dashboard)
    quiz_scores = list(mastery_map.values())[:5] or [0.5]
    top_gaps_list = [(cid, float(p)) for cid, p in mastery_map.items() if p < 0.65][:3]
    risk_report = risk.predict(
        student_id=student_id,
        mastery_scores=mastery_map,
        theta=theta,
        quiz_scores=quiz_scores,
        top_gaps=top_gaps_list,
        attempt_rate=0.8,
    )

    # 4. Trajectory (empty dag_edges if not loaded — graceful)
    dag_edges = {cid: [] for cid in mastery_map}
    traj_report = traj.forecast(
        student_id=student_id,
        mastery_map=mastery_map,
        dag_edges=dag_edges,
    )

    # Build concept_details list
    traj_map = {t.concept_id: t for t in traj_report.concept_trajectories}
    details  = []
    for cid, p in mastery_map.items():
        t = traj_map.get(cid)
        details.append(ConceptMasteryItem(
            concept_id=cid,
            p_know=round(p, 4),
            fragility=t.fragility if t else 0.5,
            velocity=t.learning_velocity if t else 0.0,
            pass_probability=t.pass_probability if t else 0.5,
            time_to_mastery_attempts=t.time_to_mastery_attempts if t else 10.0,
        ))
    details.sort(key=lambda x: x.p_know)     # weakest first

    # 5. Root cause (for most severe gap)
    primary_root_cause = None
    causal_chain: List[str] = []
    if gaps:
        worst_gap = min(gaps, key=lambda c: mastery_map[c])
        concept_names = {cid: cid for cid in mastery_map}
        diag = causal.diagnose(
            weak_concept_id=worst_gap,
            weak_concept_name=worst_gap,
            mastery_map=mastery_map,
            dag_edges=dag_edges,
            concept_names=concept_names,
        )
        if diag.root_causes:
            primary_root_cause = diag.root_causes[0].concept_id
        causal_chain = diag.causal_chain_display

    # 6. Recommended focus
    if gaps:
        focus_cid = min(gaps, key=lambda c: mastery_map[c])
        recommended_focus = (
            f"Focus on '{focus_cid}' — mastery {mastery_map[focus_cid]:.0%}. "
            f"{'Root cause: ' + primary_root_cause if primary_root_cause else ''}"
        )
    else:
        recommended_focus = "All concepts mastered! Move to advanced assessment."

    return DigitalTwinResponse(
        student_id=student_id,
        ability_theta=round(theta, 4),
        ability_percentile=round(pct, 1),
        irt_standard_error=round(theta_se, 4),
        risk_label=risk_report.risk_label,
        risk_level=risk_report.risk_level,
        risk_score=round(risk_report.probability.get("At-Risk", 0.0) +
                         risk_report.probability.get("High-Risk", 0.0), 4),
        mastery_vector={k: round(v, 4) for k, v in mastery_map.items()},
        knowledge_gaps=gaps,
        concept_details=details,
        overall_pass_probability=traj_report.overall_pass_probability,
        estimated_study_sessions=traj_report.estimated_study_sessions,
        fastest_improving=traj_report.fastest_improving,
        high_risk_concepts=traj_report.high_risk_concepts,
        primary_root_cause=primary_root_cause,
        causal_chain=causal_chain,
        strengths=strengths,
        recommended_focus=recommended_focus,
    )
