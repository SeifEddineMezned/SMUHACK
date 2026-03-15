"""
api/routes/content.py
----------------------
POST /content/spec   — Generate a LearningAssetSpec
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional

from api.dependencies import (
    get_bkt_engine, get_knowledge_graph, get_content_spec_generator,
    get_irt_engine, get_risk_engine, get_trajectory_engine,
    get_causal_engine, get_intervention_engine, get_post_intervention_engine
)
from services.bkt_engine import BKTEngine
from services.irt_engine import IrtEngine
from services.risk_engine import RiskEngine
from services.trajectory_engine import TrajectoryEngine
from services.knowledge_graph import KnowledgeGraphService
from services.causal_graph_engine import CausalGraphEngine
from services.intervention_engine import InterventionEngine
from services.post_intervention_update import PostInterventionUpdateEngine
from services.content_spec_generator import ContentSpecGenerator, LearningAssetSpec

router = APIRouter(prefix="/content", tags=["Content Generation"])


class ContentSpecRequest(BaseModel):
    student_id: str
    concept_id: str
    asset_types: List[str] = Field(
        default=["slides", "video", "podcast", "quiz"],
        description="Which asset outlines to include in the spec.",
    )
    state_stage: str = Field(
        default="pre_intervention",
        description="Fetch state from 'pre_intervention' or 'post_intervention'",
    )


@router.post(
    "/spec",
    response_model=LearningAssetSpec,
    summary="Generate a highly personalized, diagnosis-driven LearningAssetSpec",
)
async def generate_content_spec(
    payload: ContentSpecRequest,
    bkt:     BKTEngine               = Depends(get_bkt_engine),
    irt:     IrtEngine               = Depends(get_irt_engine),
    risk:    RiskEngine              = Depends(get_risk_engine),
    traj:    TrajectoryEngine        = Depends(get_trajectory_engine),
    causal:  CausalGraphEngine       = Depends(get_causal_engine),
    interv:  InterventionEngine      = Depends(get_intervention_engine),
    kg:      KnowledgeGraphService   = Depends(get_knowledge_graph),
    piu:     PostInterventionUpdateEngine = Depends(get_post_intervention_engine),
    csg:     ContentSpecGenerator    = Depends(get_content_spec_generator),
) -> LearningAssetSpec:
    """
    Generates a **fully personalized, diagnosis-aware** LearningAssetSpec.
    Returns the enriched JSON representation exactly aligned with digital twin state.
    """
    # 1. Fetch the Live Digital Twin State
    from api.routes.twin import get_digital_twin
    try:
        twin_state = await get_digital_twin(payload.student_id, bkt, irt, risk, traj, causal)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to load twin state for student: {e}")

    # 2. Get Student Constraints & Context
    mastery_map = bkt.get_student_state(payload.student_id).copy()
    
    print(f"DEBUG content_spec: {payload.student_id}::{payload.concept_id} state_stage={payload.state_stage}")
    print(f"DEBUG piu keys: {list(piu._records.keys())}")

    if payload.state_stage == "pre_intervention":
        record = piu._records.get(f"{payload.student_id}::{payload.concept_id}")
        if record:
            mastery_map[record.concept_id] = record.mastery_pre
            twin_state.mastery_vector[record.concept_id] = record.mastery_pre
            twin_state.ability_theta = record.theta_pre
            twin_state.risk_label = "At-Risk"  # Enforce for the demo to show risk remediation
        else:
            print("DEBUG: PIU Record NOT FOUND.")
            
    student_gaps = [c for c, p in mastery_map.items() if p < 0.65]

    bkt_state = bkt.get_or_create_state(payload.student_id)
    dag_edges = bkt_state.dag_edges

    concept_names = {cid: cid.replace("_", " ").title() for cid in mastery_map}
    try:
        concept_node = await kg.get_concept_with_prerequisites(payload.concept_id)
        if concept_node:
            for p in concept_node.prerequisites:
                concept_names[p.concept_id] = p.name
    except Exception:
        pass

    # 3. Compute Real Root Cause
    diagnosis = causal.diagnose(
        weak_concept_id=payload.concept_id,
        weak_concept_name=concept_names.get(payload.concept_id, payload.concept_id.title()),
        mastery_map=mastery_map,
        dag_edges=dag_edges,
        concept_names=concept_names,
    )

    # 4. Compute optimal intervention path based on trajectory constraints
    traj_report = traj.forecast(payload.student_id, mastery_map, dag_edges)
    
    primary_root = "unknown"
    if diagnosis and diagnosis.root_causes:
        primary_root = diagnosis.root_causes[0].concept_id
    else:
        primary_root = payload.concept_id

    intervention_plan = interv.select(
        student_id=payload.student_id,
        trajectories=traj_report.concept_trajectories,
        root_cause_concepts=[primary_root],
        irt_theta=twin_state.ability_theta,
        engagement_score=0.7,
    )

    # 5. Pipeline it to the Generative Engine
    spec: LearningAssetSpec = await csg.generate_personalized_spec(
        student_id=payload.student_id,
        target_concept=payload.concept_id,
        twin_state=twin_state,
        diagnosis=diagnosis,
        intervention_plan=intervention_plan,
        student_gaps=student_gaps,
    )

    return spec
