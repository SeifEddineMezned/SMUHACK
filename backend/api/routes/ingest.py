"""
api/routes/ingest.py
---------------------
Student interaction ingestion endpoint.
Accepts quiz interactions → BKT + IRT update → returns mastery state.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from api.models import (
    IngestInteractionsRequest,
    ConceptRegistrationRequest,
    MasteryResponse,
)
from api.dependencies import get_bkt_engine, get_irt_engine

router = APIRouter(prefix="/ingest", tags=["Ingestion"])


@router.post("/interaction", response_model=MasteryResponse, summary="Ingest quiz interactions")
async def ingest_interactions(
    payload: IngestInteractionsRequest,
    bkt=Depends(get_bkt_engine),
    irt=Depends(get_irt_engine),
) -> MasteryResponse:
    """
    Ingest a batch of student quiz interactions.
    Updates both BKT mastery states and IRT ability estimate.
    Returns the full updated knowledge state.
    """
    sid = payload.student_id

    # --- BKT batch update ---
    interactions_dict = [
        {"concept_id": item.concept_id, "correct": item.correct}
        for item in payload.interactions
    ]
    bkt.batch_update(sid, interactions_dict)

    # --- IRT incremental update ---
    for item in payload.interactions:
        if item.item_id:
            irt.update_response(sid, item.item_id, item.correct)

    # --- Read back state ---
    state  = bkt.get_or_create_state(sid)
    gaps   = bkt.get_knowledge_gaps(sid)
    irt_summary = irt.get_ability_summary(sid)

    return MasteryResponse(
        student_id=sid,
        concepts={cid: round(cs.p_know, 4) for cid, cs in state.concepts.items()},
        gaps=[[g[0], round(g[1], 4)] for g in gaps],
        irt_summary=irt_summary,
    )


@router.post("/register-concept", summary="Register a concept in the student DAG")
async def register_concept(
    payload: ConceptRegistrationRequest,
    bkt=Depends(get_bkt_engine),
    irt=Depends(get_irt_engine),
) -> dict:
    """Register a concept with its prerequisites and IRT parameters."""
    bkt.register_concept(
        payload.student_id,
        payload.concept_id,
        payload.prerequisites or [],
    )
    if payload.item_id:
        irt.register_item(
            payload.item_id,
            payload.discrimination,
            payload.difficulty,
            payload.guessing,
        )
    return {
        "status": "ok",
        "message": f"Concept '{payload.concept_id}' registered for student '{payload.student_id}'",
    }
