"""
core/config.py
--------------
Central, typed configuration pulled from environment variables.
Every microservice imports from here – single source of truth.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "StudentDigitalTwin"
    ENV: str = Field(default="development", env="ENV")
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")

    # ── Neo4j ────────────────────────────────────────────────────
    NEO4J_URI: str = Field(default="bolt://localhost:7687", env="NEO4J_URI")
    NEO4J_USER: str = Field(default="neo4j", env="NEO4J_USER")
    NEO4J_PASSWORD: str = Field(default="password", env="NEO4J_PASSWORD")

    # ── Vector DB (FAISS) ─────────────────────────────────────────
    FAISS_INDEX_PATH: str = Field(default="data/faiss.index", env="FAISS_INDEX_PATH")
    FAISS_META_PATH: str = Field(default="data/faiss_meta.json", env="FAISS_META_PATH")
    EMBEDDING_MODEL: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2", env="EMBEDDING_MODEL"
    )
    TOP_K_RETRIEVAL: int = Field(default=5, env="TOP_K_RETRIEVAL")

    # ── LLM (llama-cpp-python) ───────────────────────────────────
    LLM_MODEL_PATH: str = Field(
        default="models/qwen2.5-3b-instruct-q4_k_m.gguf", env="LLM_MODEL_PATH"
    )
    LLM_N_CTX: int = Field(default=4096, env="LLM_N_CTX")
    LLM_N_THREADS: int = Field(default=4, env="LLM_N_THREADS")
    LLM_N_GPU_LAYERS: int = Field(default=0, env="LLM_N_GPU_LAYERS")   # set >0 for GPU
    LLM_MAX_TOKENS: int = Field(default=512, env="LLM_MAX_TOKENS")
    LLM_TEMPERATURE: float = Field(default=0.2, env="LLM_TEMPERATURE")
    LLM_TOP_P: float = Field(default=0.9, env="LLM_TOP_P")
    LLM_STREAM: bool = Field(default=True, env="LLM_STREAM")

    # ── Risk Engine ──────────────────────────────────────────────
    RISK_MODEL_PATH: str = Field(
        default="models/risk_classifier.joblib", env="RISK_MODEL_PATH"
    )
    BKT_SLIP: float = Field(default=0.1, env="BKT_SLIP")
    BKT_GUESS: float = Field(default=0.25, env="BKT_GUESS")
    BKT_LEARN: float = Field(default=0.3, env="BKT_LEARN")
    BKT_PRIOR: float = Field(default=0.5, env="BKT_PRIOR")

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
