"""
api/routes/chat.py
-------------------
KG-RAG tutoring chat endpoint with SSE streaming + sync JSON support.
The LLM is grounded ONLY to the ContextBlock — hallucination is
architecturally prevented before the LLM ever sees the query.

Two endpoints:
  POST /chat/query       → streaming SSE  (stream=true, default)
  POST /chat/query/sync  → JSON response  (for Swagger testing)
"""
from __future__ import annotations

from typing import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from api.models import ChatRequest, ChatResponse
from api.dependencies import get_rag_pipeline, get_llm_engine, get_bkt_engine

router = APIRouter(prefix="/chat", tags=["RAG Tutor"])


# ── Shared helpers ────────────────────────────────────────────

def _check_llm(llm) -> None:
    if not llm.is_ready():
        raise HTTPException(
            status_code=503,
            detail=(
                "LLM model not loaded. Download a GGUF model file and set "
                "LLM_MODEL_PATH in your .env, then restart the server."
            ),
        )


async def _build_chat_response(
    payload: ChatRequest,
    bkt,
    rag,
    llm,
) -> ChatResponse:
    """Shared logic for building the full (non-streaming) response."""
    sid = payload.student_id
    gaps_raw = bkt.get_knowledge_gaps(sid, threshold=0.6)
    gap_ids  = [g[0] for g in gaps_raw]

    context = await rag.build_context(
        query=payload.query,
        concept_id=payload.concept_id,
        student_gaps=gap_ids,
    )
    answer = await llm.generate_full(payload.query, context)

    context_concepts = (
        [context.target_concept.name] if context.target_concept else []
    )
    context_concepts += [p.name for p in context.prerequisite_chain[:3]]

    return ChatResponse(
        student_id=sid,
        query=payload.query,
        answer=answer,
        context_concepts=context_concepts,
        n_chunks_retrieved=len(context.retrieved_chunks),
    )


async def _sse_generator(
    payload: ChatRequest,
    gap_ids: list[str],
    rag,
    llm,
) -> AsyncIterator[str]:
    """
    Server-Sent Events generator.
    1. Build grounded ContextBlock (FAISS + KG) — parallel retrieval
    2. Stream LLM tokens as  "data: <token>\\n\\n"  events
    3. Send "[DONE]" sentinel on completion
    """
    try:
        context = await rag.build_context(
            query=payload.query,
            concept_id=payload.concept_id,
            student_gaps=gap_ids,
        )
        async for token in llm.generate_stream(payload.query, context):
            yield f"data: {token}\n\n"
        yield "data: [DONE]\n\n"
    except Exception as exc:
        yield f"data: [ERROR] {str(exc)}\n\n"


# ── Route 1: Streaming SSE ────────────────────────────────────

@router.post(
    "/query",
    summary="Tutoring query — streaming SSE (stream=true)",
    response_class=StreamingResponse,
    responses={
        200: {"description": "Token stream via Server-Sent Events"},
        503: {"description": "LLM model not loaded"},
    },
)
async def chat_query_stream(
    payload: ChatRequest,
    bkt=Depends(get_bkt_engine),
    rag=Depends(get_rag_pipeline),
    llm=Depends(get_llm_engine),
):
    """
    Submit a student tutoring question and receive a **streaming SSE** response.

    - Fetches student knowledge gaps from BKT state
    - Runs **parallel** FAISS + Neo4j RAG to build a grounded ContextBlock
    - Streams LLM tokens back as `text/event-stream`

    **Frontend consumption example:**
    ```javascript
    const es = new EventSource('/chat/query');
    es.onmessage = e => {
      if (e.data === '[DONE]') es.close();
      else appendToken(e.data);
    };
    ```

    > For simple JSON testing use **POST /chat/query/sync** instead.
    """
    _check_llm(llm)

    sid = payload.student_id
    gaps_raw = bkt.get_knowledge_gaps(sid, threshold=0.6)
    gap_ids  = [g[0] for g in gaps_raw]

    return StreamingResponse(
        _sse_generator(payload, gap_ids, rag, llm),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ── Route 2: Synchronous JSON (Swagger-friendly) ──────────────

@router.post(
    "/query/sync",
    response_model=ChatResponse,
    summary="Tutoring query — full JSON response (Swagger-friendly)",
    responses={
        200: {"model": ChatResponse, "description": "Complete answer with context metadata"},
        503: {"description": "LLM model not loaded"},
    },
)
async def chat_query_sync(
    payload: ChatRequest,
    bkt=Depends(get_bkt_engine),
    rag=Depends(get_rag_pipeline),
    llm=Depends(get_llm_engine),
) -> ChatResponse:
    """
    Submit a tutoring question and receive the **complete JSON response** in one shot.

    Identical RAG grounding logic to `/chat/query` but waits for the full
    LLM generation before responding. Best for:
    - Swagger UI / Postman testing
    - Backend-to-backend calls
    - Cases where you don't need token-by-token streaming

    **Response fields:**
    - `answer` — full LLM-generated answer (grounded to ContextBlock)
    - `context_concepts` — concept + prerequisite names used as context
    - `n_chunks_retrieved` — number of FAISS passages in the context
    """
    _check_llm(llm)
    return await _build_chat_response(payload, bkt, rag, llm)

