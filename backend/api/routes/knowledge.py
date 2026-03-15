"""
api/routes/knowledge.py
------------------------
Knowledge Base management: index documents into FAISS,
seed Neo4j graph concepts.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from api.models import IndexDocumentRequest
from api.dependencies import get_faiss_manager, get_kg_service

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.post("/index", summary="Add documents to FAISS vector index")
async def index_documents(
    payload: IndexDocumentRequest,
    faiss=Depends(get_faiss_manager),
) -> dict:
    """
    Encode and insert text passages into the local FAISS index.
    Used to load course materials, textbooks, or lecture notes.
    """
    try:
        faiss.add_texts(
            texts=payload.texts,
            sources=payload.sources,
            chunk_ids=payload.chunk_ids,
        )
        return {
            "status": "ok",
            "indexed": len(payload.texts),
            "total_vectors": faiss._index.ntotal if faiss._index else 0,
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post("/concept", summary="Upsert a concept node in Neo4j")
async def upsert_concept(
    concept_id: str,
    name: str,
    description: str,
    difficulty: float = 0.5,
    kg=Depends(get_kg_service),
) -> dict:
    """Create or update a concept node in the Knowledge Graph."""
    await kg.upsert_concept(concept_id, name, description, difficulty)
    return {"status": "ok", "concept_id": concept_id}


@router.post("/prerequisite", summary="Add prerequisite edge in Neo4j")
async def add_prerequisite(
    prerequisite_id: str,
    concept_id: str,
    kg=Depends(get_kg_service),
) -> dict:
    """Add PREREQUISITE_OF edge: prerequisite_id → concept_id."""
    await kg.add_prerequisite(prerequisite_id, concept_id)
    return {
        "status": "ok",
        "edge": f"{prerequisite_id} -[PREREQUISITE_OF]-> {concept_id}",
    }


@router.get("/concept/{concept_id}", summary="Fetch concept with prerequisites")
async def get_concept(
    concept_id: str,
    kg=Depends(get_kg_service),
) -> dict:
    """Retrieve a concept node and its direct prerequisites from Neo4j."""
    concept = await kg.get_concept_with_prerequisites(concept_id)
    if not concept:
        raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found.")
    return {
        "concept_id": concept.concept_id,
        "name": concept.name,
        "description": concept.description,
        "difficulty": concept.difficulty,
        "prerequisites": concept.prerequisites,
    }


@router.get("/search", summary="Full-text concept search")
async def search_concepts(
    query: str,
    limit: int = 5,
    kg=Depends(get_kg_service),
) -> dict:
    """Search concept nodes by name/description."""
    results = await kg.search_concepts_by_name(query, limit=limit)
    return {"query": query, "results": results}
