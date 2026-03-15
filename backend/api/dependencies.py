"""
api/dependencies.py
--------------------
FastAPI dependency injection container — EXTENDED for Intelligence Engine.

All service singletons are module-level instances injected via Depends().
New services: CausalGraphEngine, TrajectoryEngine, InterventionEngine,
              AssessmentEngine, PostInterventionUpdateEngine, ContentSpecGenerator.
"""
from __future__ import annotations

from services.bkt_engine             import BKTEngine
from services.irt_engine             import IRTEngine, IrtEngine
from services.risk_engine            import RiskEngine
from services.knowledge_graph        import KnowledgeGraphService
from services.rag_pipeline           import FAISSIndexManager, RAGPipeline
from services.llm_inference          import LLMInferenceEngine
from services.causal_graph_engine    import CausalGraphEngine
from services.trajectory_engine      import TrajectoryEngine
from services.intervention_engine    import InterventionEngine
from services.assessment_engine      import AssessmentEngine
from services.post_intervention_update import PostInterventionUpdateEngine
from services.content_spec_generator import ContentSpecGenerator

# ── Existing singletons ──────────────────────────────────────

_bkt_engine  = BKTEngine()
_irt_engine  = IRTEngine()
_risk_engine = RiskEngine()
_kg_service  = KnowledgeGraphService()
_faiss_mgr   = FAISSIndexManager()
_llm_engine  = LLMInferenceEngine()
_rag_pipeline: RAGPipeline | None = None

# ── New intelligence engine singletons ───────────────────────

_causal_engine      = CausalGraphEngine()
_trajectory_engine  = TrajectoryEngine()
_intervention_engine = InterventionEngine()
_assessment_engine  = AssessmentEngine(irt_engine=_irt_engine)
_piu_engine: PostInterventionUpdateEngine | None = None
_content_spec_gen: ContentSpecGenerator | None = None


# ── Getters — existing ────────────────────────────────────────

def get_bkt_engine() -> BKTEngine:
    return _bkt_engine


def get_irt_engine() -> IRTEngine:
    return _irt_engine


def get_risk_engine() -> RiskEngine:
    return _risk_engine


def get_knowledge_graph() -> KnowledgeGraphService:
    return _kg_service


# Legacy aliases
get_kg_service = get_knowledge_graph


def get_faiss_manager() -> FAISSIndexManager:
    return _faiss_mgr


def get_llm_engine() -> LLMInferenceEngine:
    return _llm_engine


def get_rag_pipeline() -> RAGPipeline:
    global _rag_pipeline
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline(_faiss_mgr, _kg_service)
    return _rag_pipeline


# ── Getters — new intelligence services ──────────────────────

def get_causal_engine() -> CausalGraphEngine:
    return _causal_engine


def get_trajectory_engine() -> TrajectoryEngine:
    return _trajectory_engine


def get_intervention_engine() -> InterventionEngine:
    return _intervention_engine


def get_assessment_engine() -> AssessmentEngine:
    return _assessment_engine


def get_post_intervention_engine() -> PostInterventionUpdateEngine:
    global _piu_engine
    if _piu_engine is None:
        _piu_engine = PostInterventionUpdateEngine(
            bkt=_bkt_engine,
            irt=_irt_engine,
            assessment=_assessment_engine,
            trajectory=_trajectory_engine,
        )
    return _piu_engine


def get_content_spec_generator() -> ContentSpecGenerator:
    global _content_spec_gen
    if _content_spec_gen is None:
        _content_spec_gen = ContentSpecGenerator(
            rag=get_rag_pipeline(),
            llm=_llm_engine,
        )
    return _content_spec_gen


# ── Lifespan helper ───────────────────────────────────────────

def get_all_singletons():
    return {
        "bkt":          _bkt_engine,
        "irt":          _irt_engine,
        "risk":         _risk_engine,
        "kg":           _kg_service,
        "faiss":        _faiss_mgr,
        "llm":          _llm_engine,
        "causal":       _causal_engine,
        "trajectory":   _trajectory_engine,
        "intervention": _intervention_engine,
        "assessment":   _assessment_engine,
    }
