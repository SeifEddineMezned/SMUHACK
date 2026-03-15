"""
api/routes/risk.py
-------------------
Academic risk prediction endpoint.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from api.models import RiskPredictionRequest, RiskPredictionResponse
from api.dependencies import get_bkt_engine, get_irt_engine, get_risk_engine

router = APIRouter(prefix="/risk", tags=["Risk Engine"])


@router.post("/predict", response_model=RiskPredictionResponse, summary="Predict academic risk")
async def predict_risk(
    payload: RiskPredictionRequest,
    bkt=Depends(get_bkt_engine),
    irt=Depends(get_irt_engine),
    risk=Depends(get_risk_engine),
) -> RiskPredictionResponse:
    """
    Run the full risk assessment pipeline for a student:
    1. Pull mastery scores from BKT state
    2. Pull IRT ability estimate
    3. Compute knowledge gaps
    4. Run XGBoost risk classifier (or heuristic fallback)
    5. Return structured RiskReport
    """
    sid = payload.student_id

    state = bkt.get_or_create_state(sid)
    mastery_scores = {cid: cs.p_know for cid, cs in state.concepts.items()}
    gaps           = bkt.get_knowledge_gaps(sid)
    irt_state      = irt.get_or_create_state(sid)
    theta          = irt_state.theta

    report = risk.predict(
        student_id=sid,
        mastery_scores=mastery_scores,
        quiz_scores=payload.quiz_scores or [],
        theta=theta,
        top_gaps=gaps,
        attempt_rate=payload.attempt_rate,
    )

    return RiskPredictionResponse(
        student_id=report.student_id,
        risk_label=report.risk_label,
        risk_level=report.risk_level,
        probability=report.probability,
        top_gaps=[[g[0], g[1]] for g in report.top_gaps],
        theta=report.theta,
        recommendation=report.recommendation,
    )


@router.get("/{student_id}/gaps", summary="Get current knowledge gaps")
async def get_gaps(
    student_id: str,
    threshold: float = 0.6,
    bkt=Depends(get_bkt_engine),
) -> dict:
    """Return all concepts below mastery threshold, sorted weakest first."""
    gaps = bkt.get_knowledge_gaps(student_id, threshold=threshold)
    return {
        "student_id": student_id,
        "threshold": threshold,
        "gaps": [{"concept_id": g[0], "p_know": round(g[1], 4)} for g in gaps],
        "gap_count": len(gaps),
    }
