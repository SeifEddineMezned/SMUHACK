"""
api/models.py
--------------
Pydantic request / response models for all API endpoints.
Strict typing ensures the FastAPI schema validates every payload.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, field_validator
import time


# ──────────────────────────────────────────────────────────────
# Ingest Models
# ──────────────────────────────────────────────────────────────

class InteractionItem(BaseModel):
    concept_id: str = Field(..., description="Unique concept identifier")
    correct: bool   = Field(..., description="Whether the student answered correctly")
    item_id: Optional[str] = Field(None, description="Quiz item identifier for IRT")
    timestamp: Optional[float] = Field(default_factory=time.time)


class IngestInteractionsRequest(BaseModel):
    student_id: str = Field(..., description="Unique student identifier")
    interactions: List[InteractionItem] = Field(
        ..., min_length=1, description="List of quiz interactions"
    )
    quiz_scores: Optional[List[float]] = Field(
        None, description="Historical quiz percentage scores [0.0, 1.0]"
    )
    attempt_rate: float = Field(
        default=1.0, ge=0.0, le=1.0,
        description="Fraction of assigned quizzes attempted"
    )

    @field_validator("quiz_scores")
    @classmethod
    def validate_scores(cls, v):
        if v is not None:
            for s in v:
                if not 0.0 <= s <= 1.0:
                    raise ValueError("Quiz scores must be between 0.0 and 1.0")
        return v


class ConceptRegistrationRequest(BaseModel):
    student_id: str
    concept_id: str
    prerequisites: Optional[List[str]] = Field(default_factory=list)
    item_id: Optional[str] = None
    discrimination: float = Field(default=1.0, gt=0)
    difficulty: float     = Field(default=0.0)
    guessing: float       = Field(default=0.25, ge=0.0, le=1.0)


# ──────────────────────────────────────────────────────────────
# Risk Models
# ──────────────────────────────────────────────────────────────

class RiskPredictionRequest(BaseModel):
    student_id: str
    quiz_scores: Optional[List[float]] = Field(
        default_factory=list,
        description="Historical quiz percentage scores"
    )
    attempt_rate: float = Field(default=1.0, ge=0.0, le=1.0)


class RiskPredictionResponse(BaseModel):
    student_id: str
    risk_label: str
    risk_level: int
    probability: Dict[str, float]
    top_gaps: List[List[Any]]    # [[concept_id, p_know], ...]
    theta: float
    recommendation: str


# ──────────────────────────────────────────────────────────────
# RAG / Chat Models
# ──────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    student_id: str
    query: str = Field(..., min_length=1, max_length=500)
    concept_id: Optional[str] = Field(
        None, description="Optional concept ID to anchor KG retrieval"
    )
    stream: bool = Field(default=True, description="Stream response via SSE")


class ChatResponse(BaseModel):
    student_id: str
    query: str
    answer: str
    context_concepts: List[str]
    n_chunks_retrieved: int


# ──────────────────────────────────────────────────────────────
# Knowledge State Models
# ──────────────────────────────────────────────────────────────

class MasteryResponse(BaseModel):
    student_id: str
    concepts: Dict[str, float]    # concept_id -> p_know
    gaps: List[List[Any]]         # [[concept_id, p_know], ...]
    irt_summary: Dict[str, Any]


# ──────────────────────────────────────────────────────────────
# Index Management
# ──────────────────────────────────────────────────────────────

class IndexDocumentRequest(BaseModel):
    texts: List[str]   = Field(..., min_length=1)
    sources: List[str] = Field(..., min_length=1)
    chunk_ids: Optional[List[str]] = None

    @field_validator("sources")
    @classmethod
    def validate_source_length(cls, v, info):
        # pydantic v2: use info.data
        data = info.data if hasattr(info, "data") else {}
        texts = data.get("texts", [])
        if texts and len(v) != len(texts):
            raise ValueError("sources must have same length as texts")
        return v


# ──────────────────────────────────────────────────────────────
# Health
# ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    llm_ready: bool
    neo4j_connected: bool
    faiss_vectors: int
    version: str = "1.0.0"
