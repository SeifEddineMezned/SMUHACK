"""
services/rag_pipeline.py
--------------------------
KG-Aware RAG Pipeline
─────────────────────
Flow:
  1. Embed user query  (sentence-transformers, local, no API)
  2. FAISS ANN search  → top-K text chunks
  3. Neo4j traversal   → target concept + prerequisite chain
  4. Assemble "Context Block" with strict grounding rules
  5. Return Context Block to LLM inference layer

The Context Block format is designed to be machine-parseable
so the LLM system prompt can enforce strict citation grounding.
"""
from __future__ import annotations

import json
import asyncio
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any

import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

from core.config import get_settings
from core.logger import get_logger
from services.knowledge_graph import KnowledgeGraphService, ConceptNode

logger = get_logger(__name__)
_cfg = get_settings()


# ──────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────

@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    source: str
    score: float    # cosine similarity


@dataclass
class ContextBlock:
    """
    Strictly verified context package fed to the LLM.
    The LLM is instructed to only answer using these fields.
    """
    query: str
    target_concept: Optional[ConceptNode]
    prerequisite_chain: List[ConceptNode]
    retrieved_chunks: List[RetrievedChunk]
    student_gaps: List[str]

    def to_prompt_string(self) -> str:
        """
        Serialise ContextBlock into the structured text block
        that is injected into the LLM system prompt.
        """
        lines: List[str] = []
        lines.append("=== VERIFIED CONTEXT BLOCK ===")
        lines.append(f"[QUERY]: {self.query}")
        lines.append("")

        if self.target_concept:
            lines.append("[CONCEPT BEING ASKED ABOUT]")
            lines.append(f"  Name       : {self.target_concept.name}")
            lines.append(f"  Description: {self.target_concept.description}")
            lines.append(f"  Difficulty : {self.target_concept.difficulty}")
            lines.append("")

        if self.prerequisite_chain:
            lines.append("[PREREQUISITE CONCEPTS (Foundation Knowledge)]")
            for i, prereq in enumerate(self.prerequisite_chain, 1):
                lines.append(f"  {i}. {prereq.name}: {prereq.description}")
            lines.append("")

        if self.student_gaps:
            lines.append("[STUDENT KNOWLEDGE GAPS]")
            lines.append(f"  {', '.join(self.student_gaps)}")
            lines.append("")

        if self.retrieved_chunks:
            lines.append("[RETRIEVED REFERENCE PASSAGES]")
            for i, chunk in enumerate(self.retrieved_chunks, 1):
                lines.append(f"  [Passage {i}] (Source: {chunk.source}, Relevance: {chunk.score:.3f})")
                lines.append(f"  {chunk.text}")
                lines.append("")

        lines.append("=== END CONTEXT BLOCK ===")
        lines.append(
            "INSTRUCTION: You MUST answer ONLY using the information in the "
            "VERIFIED CONTEXT BLOCK above. Do NOT use any external knowledge. "
            "If the context does not contain the answer, say: "
            "'I cannot answer this from the verified context.'"
        )
        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# FAISS Index Manager
# ──────────────────────────────────────────────────────────────

class FAISSIndexManager:
    """
    Manages an in-memory FAISS index backed by a JSON metadata store.
    Index type: IndexFlatIP (cosine similarity via L2-normalised vectors).
    """

    def __init__(self) -> None:
        self._model: Optional[SentenceTransformer] = None
        self._index: Optional[faiss.IndexFlatIP] = None
        self._metadata: List[Dict[str, Any]] = []
        self._dim: int = 384  # MiniLM-L6 dimension

    def load_model(self) -> None:
        import os
        # Force offline mode to prevent network timeouts blocking server startup
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

        logger.info("loading_embedding_model", model=_cfg.EMBEDDING_MODEL, mode="offline_first")
        try:
            self._model = SentenceTransformer(_cfg.EMBEDDING_MODEL, local_files_only=True)
            logger.info("embedding_model_ready", source="local_cache")
        except Exception as e:
            logger.warning("embedding_model_cache_miss", error=str(e), note="Attempting brief online fetch...")
            try:
                os.environ["HF_HUB_OFFLINE"] = "0"
                os.environ["TRANSFORMERS_OFFLINE"] = "0"
                self._model = SentenceTransformer(_cfg.EMBEDDING_MODEL)
                logger.info("embedding_model_ready", source="downloaded")
            except Exception as e2:
                logger.error("embedding_model_unavailable", error=str(e2), note="RAG retrieval will degrade gracefully. Startup continues.")
                self._model = None

    def load_or_create_index(self) -> None:
        index_path = Path(_cfg.FAISS_INDEX_PATH)
        meta_path  = Path(_cfg.FAISS_META_PATH)

        if index_path.exists() and meta_path.exists():
            self._index = faiss.read_index(str(index_path))
            with open(meta_path, "r", encoding="utf-8") as f:
                self._metadata = json.load(f)
            logger.info("faiss_index_loaded", n_vectors=self._index.ntotal)
        else:
            self._index = faiss.IndexFlatIP(self._dim)
            self._metadata = []
            logger.info("faiss_index_created_empty")

    def add_texts(
        self,
        texts: List[str],
        sources: List[str],
        chunk_ids: Optional[List[str]] = None,
    ) -> None:
        """Encode texts and add to FAISS index. Persists to disk."""
        if self._model is None:
            raise RuntimeError("Embedding model not loaded. Call load_model() first.")

        embeddings = self._model.encode(texts, normalize_embeddings=True, batch_size=32)
        embeddings = np.array(embeddings, dtype=np.float32)

        start_idx = len(self._metadata)
        self._index.add(embeddings)

        for i, (text, source) in enumerate(zip(texts, sources)):
            cid = chunk_ids[i] if chunk_ids else f"chunk_{start_idx + i}"
            self._metadata.append(
                {"chunk_id": cid, "text": text, "source": source}
            )

        self._persist()
        logger.info("faiss_texts_added", count=len(texts), total=self._index.ntotal)

    def search(
        self,
        query: str,
        top_k: int = _cfg.TOP_K_RETRIEVAL,
    ) -> List[RetrievedChunk]:
        """ANN similarity search. O(n) for IndexFlatIP (exact), O(log n) for HNSW."""
        if self._model is None or self._index is None or self._index.ntotal == 0:
            logger.warning("faiss_search_skipped", reason="index empty or model not loaded")
            return []

        q_emb = self._model.encode([query], normalize_embeddings=True)
        q_emb = np.array(q_emb, dtype=np.float32)

        k = min(top_k, self._index.ntotal)
        scores, indices = self._index.search(q_emb, k)

        results: List[RetrievedChunk] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._metadata):
                continue
            meta = self._metadata[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=meta["chunk_id"],
                    text=meta["text"],
                    source=meta["source"],
                    score=float(score),
                )
            )
        return results

    def _persist(self) -> None:
        Path(_cfg.FAISS_INDEX_PATH).parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, _cfg.FAISS_INDEX_PATH)
        with open(_cfg.FAISS_META_PATH, "w", encoding="utf-8") as f:
            json.dump(self._metadata, f, ensure_ascii=False, indent=2)


# ──────────────────────────────────────────────────────────────
# RAG Pipeline (Orchestrator)
# ──────────────────────────────────────────────────────────────

class RAGPipeline:
    """
    Orchestrates FAISS retrieval + Neo4j traversal into a grounded ContextBlock.
    """

    def __init__(
        self,
        faiss_manager: FAISSIndexManager,
        kg_service: KnowledgeGraphService,
    ) -> None:
        self._faiss = faiss_manager
        self._kg    = kg_service

    async def build_context(
        self,
        query: str,
        concept_id: Optional[str] = None,
        student_gaps: Optional[List[str]] = None,
        top_k: int = _cfg.TOP_K_RETRIEVAL,
    ) -> ContextBlock:
        """
        Full RAG pipeline:
          1. Parallel: FAISS search + KG concept fetch
          2. KG prerequisite chain traversal
          3. Assemble ContextBlock

        Returns ContextBlock ready for LLM prompt injection.
        """
        gaps = student_gaps or []

        # ── Step 1: Parallel retrieval ─────────────────────────
        faiss_task = asyncio.get_event_loop().run_in_executor(
            None, self._faiss.search, query, top_k
        )

        kg_task = (
            self._kg.get_concept_with_prerequisites(concept_id)
            if concept_id
            else asyncio.coroutine(lambda: None)()
        )

        chunks, concept = await asyncio.gather(faiss_task, kg_task)

        # ── Step 2: Prerequisite chain traversal ───────────────
        prereq_chain: List[ConceptNode] = []
        if concept_id:
            try:
                prereq_chain = await self._kg.get_prerequisite_chain(
                    concept_id, max_depth=3
                )
            except Exception as exc:
                logger.warning("kg_prereq_chain_failed", error=str(exc))

        # ── Step 3: Fallback KG search if no concept_id ────────
        if not concept and query:
            try:
                kg_results = await self._kg.search_concepts_by_name(query, limit=1)
                if kg_results:
                    cid = kg_results[0]["id"]
                    concept = await self._kg.get_concept_with_prerequisites(cid)
                    prereq_chain = await self._kg.get_prerequisite_chain(cid, max_depth=2)
            except Exception as exc:
                logger.warning("kg_fallback_search_failed", error=str(exc))

        context = ContextBlock(
            query=query,
            target_concept=concept,
            prerequisite_chain=prereq_chain,
            retrieved_chunks=chunks,
            student_gaps=gaps,
        )

        logger.info(
            "rag_context_built",
            n_chunks=len(chunks),
            n_prereqs=len(prereq_chain),
            concept=concept.name if concept else None,
        )
        return context
