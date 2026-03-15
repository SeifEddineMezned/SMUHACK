"""
api/routes/diagnosis.py
------------------------
POST /diagnosis/root-cause   — Root cause analysis for a student's gaps
POST /diagnosis/impact       — "If concept X improves, what else improves?"
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Dict, List, Optional

from api.dependencies import get_bkt_engine, get_causal_engine
from services.bkt_engine import BKTEngine
from services.causal_graph_engine import CausalGraphEngine, DiagnosisResult, RootCauseNode

router = APIRouter(prefix="/diagnosis", tags=["Diagnosis Engine"])


# ── Request / Response models ─────────────────────────────────

class RootCauseRequest(BaseModel):
    student_id: str
    dag_edges: Dict[str, List[str]] = Field(
        default={},
        description="concept_id → [prerequisite_ids]. Load from KG or provide manually.",
    )
    concept_names: Dict[str, str] = Field(
        default={},
        description="concept_id → display name",
    )
    threshold: float = Field(0.65, description="Mastery below this = 'weak'")


class RootCauseNodeOut(BaseModel):
    concept_id: str
    name: str
    mastery: float
    depth: int
    downstream_affected: int
    root_cause_score: float
    causal_chain: List[str]


class DiagnosisOut(BaseModel):
    weak_concept_id: str
    weak_concept_name: str
    weak_concept_mastery: float
    root_causes: List[RootCauseNodeOut]
    causal_chain_display: List[str]


class RootCauseResponse(BaseModel):
    student_id: str
    diagnoses: List[DiagnosisOut]
    primary_root_cause: Optional[str]
    summary: str


class ImpactRequest(BaseModel):
    student_id: str
    concept_id: str = Field(..., description="Concept to simulate improving")
    dag_edges: Dict[str, List[str]] = {}


class ImpactResponse(BaseModel):
    concept_id: str
    impact_scores: Dict[str, float]   # downstream concept → impact score
    top_beneficiary: Optional[str]
    summary: str


# ── Endpoints ─────────────────────────────────────────────────

@router.post(
    "/root-cause",
    response_model=RootCauseResponse,
    summary="Root cause analysis — why is the student struggling?",
)
async def root_cause_analysis(
    payload: RootCauseRequest,
    bkt:    BKTEngine          = Depends(get_bkt_engine),
    causal: CausalGraphEngine  = Depends(get_causal_engine),
) -> RootCauseResponse:
    """
    Diagnoses the root causes of a student's learning gaps by
    traversing the prerequisite DAG upstream from each weak concept.

    **Algorithm**: BFS upstream traversal with Root Cause Score:
    `RCS(ancestor) = deficit(a) × 1/(depth+1) × log(1 + fan_out)`

    Returns ranked root cause chains for every weak concept.
    """
    mastery_map = bkt.get_student_state(payload.student_id)

    all_diagnoses = causal.diagnose_all_gaps(
        mastery_map=mastery_map,
        dag_edges=payload.dag_edges,
        concept_names=payload.concept_names,
        threshold=payload.threshold,
    )

    # Find the single most impactful root cause across all gaps
    primary = None
    best_score = 0.0
    for diag in all_diagnoses:
        for rc in diag.root_causes:
            if rc.root_cause_score > best_score:
                best_score = rc.root_cause_score
                primary = rc.concept_id

    diagnoses_out = [
        DiagnosisOut(
            weak_concept_id=d.weak_concept_id,
            weak_concept_name=d.weak_concept_name,
            weak_concept_mastery=d.weak_concept_mastery,
            root_causes=[
                RootCauseNodeOut(
                    concept_id=rc.concept_id,
                    name=rc.name,
                    mastery=rc.mastery,
                    depth=rc.depth,
                    downstream_affected=rc.downstream_affected,
                    root_cause_score=rc.root_cause_score,
                    causal_chain=rc.causal_chain,
                )
                for rc in d.root_causes
            ],
            causal_chain_display=d.causal_chain_display,
        )
        for d in all_diagnoses
    ]

    summary = (
        f"Found {len(all_diagnoses)} weak concept(s). "
        + (f"Primary root cause: '{primary}' (score={best_score:.3f})." if primary
           else "No upstream root causes detected — gaps are foundational.")
    )

    return RootCauseResponse(
        student_id=payload.student_id,
        diagnoses=diagnoses_out,
        primary_root_cause=primary,
        summary=summary,
    )


@router.post(
    "/impact",
    response_model=ImpactResponse,
    summary="Impact propagation — if concept X improves, what else benefits?",
)
async def impact_analysis(
    payload: ImpactRequest,
    bkt:    BKTEngine          = Depends(get_bkt_engine),
    causal: CausalGraphEngine  = Depends(get_causal_engine),
) -> ImpactResponse:
    """
    Computes `ImpactScore(j) = Σ edge_weight(c→j) × importance(j) × deficit(j)`
    for all downstream concepts of a given concept.

    Tells you: *"If we help the student master concept X, which
    other concepts will benefit most — and by how much?"*

    Use this to prioritise which concept to teach first.
    """
    mastery_map   = bkt.get_student_state(payload.student_id)
    impact_scores = causal.compute_impact_scores(
        concept_id=payload.concept_id,
        mastery_map=mastery_map,
        dag_edges=payload.dag_edges,
    )

    top = max(impact_scores, key=impact_scores.get) if impact_scores else None

    summary = (
        f"Improving '{payload.concept_id}' has downstream impact on "
        f"{len(impact_scores)} concept(s). "
        + (f"Highest beneficiary: '{top}' (score={impact_scores.get(top, 0):.3f})." if top
           else "No downstream concepts found.")
    )

    return ImpactResponse(
        concept_id=payload.concept_id,
        impact_scores={k: round(v, 4) for k, v in list(impact_scores.items())[:10]},
        top_beneficiary=top,
        summary=summary,
    )
