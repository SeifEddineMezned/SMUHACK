"""
services/llm_inference.py
--------------------------
Bare-metal LLM inference via llama-cpp-python (C++ GGUF bindings).

Design Goals
────────────
• Zero external API calls — model runs fully on local hardware.
• C++ GGUF backend maximises token/sec for demo stability.
• Strict grounding: LLM is ONLY allowed to answer from ContextBlock.
• Streaming: tokens are yielded as an async generator for SSE delivery.
• Thread-safety: llama_cpp is not async-native; we use a thread pool
  executor to avoid blocking the FastAPI event loop.

Supported models (≤5B params, GGUF Q4_K_M):
  • Qwen2.5-3B-Instruct  (recommended)
  • Llama-3.2-3B-Instruct
  • Phi-3-Mini-3.8B
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import AsyncIterator, Iterator, Optional

from llama_cpp import Llama, LlamaGrammar

from core.config import get_settings
from core.logger import get_logger
from services.rag_pipeline import ContextBlock

logger = get_logger(__name__)
_cfg = get_settings()

# ── System Prompt Template ────────────────────────────────────
# This prompt is the "cage" that enforces grounded-only responses.
_SYSTEM_PROMPT_TEMPLATE = """\
You are an expert educational AI tutor for the Student Digital Twin system.

Your STRICT operating rules:
1. You MUST answer ONLY using information from the VERIFIED CONTEXT BLOCK provided below.
2. You MUST NOT use any knowledge from your training data that is not in the context block.
3. If the context block does not contain sufficient information to answer, respond with:
   "I cannot answer this question from the verified context. Please consult your course materials."
4. Structure your answer as follows:
   - Direct answer to the question
   - Key concepts from the prerequisite chain that are relevant
   - 2-3 bullet-point study tips based on the identified knowledge gaps
5. Keep your answer concise (under 300 words) and pedagogically clear.
6. Do NOT hallucinate, speculate, or add unreferenced information.

{context_block}
"""


# ──────────────────────────────────────────────────────────────
# LLM Inference Engine
# ──────────────────────────────────────────────────────────────

class LLMInferenceEngine:
    """
    Wraps llama-cpp-python Llama instance for the FastAPI service.

    Loading is deferred to first request or explicit `load()` call
    to avoid blocking server startup.
    """

    def __init__(self) -> None:
        self._llm: Optional[Llama] = None
        # Dedicated thread pool for CPU-bound GGUF inference
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="llm")

    # ── Lifecycle ─────────────────────────────────────────────

    def load(self) -> None:
        """
        Load the GGUF model into memory.
        Call once at application startup (lifespan hook).
        """
        logger.info("llm_loading", model_path=_cfg.LLM_MODEL_PATH)
        self._llm = Llama(
            model_path=_cfg.LLM_MODEL_PATH,
            n_ctx=_cfg.LLM_N_CTX,
            n_threads=_cfg.LLM_N_THREADS,
            n_gpu_layers=_cfg.LLM_N_GPU_LAYERS,   # 0 = CPU only; set >0 for GPU
            verbose=False,
            use_mmap=True,      # Memory-mapped I/O for fast cold start
            use_mlock=False,    # Don't lock RAM — safer on shared systems
        )
        logger.info(
            "llm_ready",
            n_ctx=_cfg.LLM_N_CTX,
            n_gpu_layers=_cfg.LLM_N_GPU_LAYERS,
        )

    def unload(self) -> None:
        if self._llm is not None:
            del self._llm
            self._llm = None
        self._executor.shutdown(wait=False)
        logger.info("llm_unloaded")

    # ── Inference ─────────────────────────────────────────────

    def _build_prompt(self, user_query: str, context: ContextBlock) -> list[dict]:
        """
        Build the messages list for the chat completion API.
        The ContextBlock is injected into the system prompt.
        """
        system_content = _SYSTEM_PROMPT_TEMPLATE.format(
            context_block=context.to_prompt_string()
        )
        return [
            {"role": "system", "content": system_content},
            {"role": "user",   "content": user_query},
        ]

    def _generate_sync(
        self,
        messages: list[dict],
        stream: bool = True,
    ) -> Iterator[str]:
        """
        Synchronous generation — runs in thread executor.
        Yields token strings for streaming delivery.
        """
        if self._llm is None:
            raise RuntimeError("LLM not loaded. Call load() first.")

        response = self._llm.create_chat_completion(
            messages=messages,
            max_tokens=_cfg.LLM_MAX_TOKENS,
            temperature=_cfg.LLM_TEMPERATURE,
            top_p=_cfg.LLM_TOP_P,
            stream=stream,
            repeat_penalty=1.1,
        )

        if stream:
            for chunk in response:
                delta = chunk["choices"][0]["delta"]
                token = delta.get("content", "")
                if token:
                    yield token
        else:
            yield response["choices"][0]["message"]["content"]

    async def generate_stream(
        self,
        user_query: str,
        context: ContextBlock,
    ) -> AsyncIterator[str]:
        """
        Async streaming generator.
        Tokens are produced in the thread executor and yielded
        back to the async event loop without blocking it.

        Usage (in FastAPI StreamingResponse):
            async for token in engine.generate_stream(query, ctx):
                yield f"data: {token}\\n\\n"
        """
        messages = self._build_prompt(user_query, context)

        loop = asyncio.get_event_loop()
        queue: asyncio.Queue[Optional[str]] = asyncio.Queue(maxsize=128)

        # Producer: runs blocking generation in thread pool,
        # puts tokens into the asyncio queue.
        def _producer() -> None:
            try:
                for token in self._generate_sync(messages, stream=True):
                    loop.call_soon_threadsafe(queue.put_nowait, token)
            except Exception as exc:
                logger.error("llm_generation_error", error=str(exc))
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)  # sentinel

        loop.run_in_executor(self._executor, _producer)

        # Consumer: yields from queue back to async caller.
        while True:
            token = await queue.get()
            if token is None:
                break
            yield token

    async def generate_full(
        self,
        user_query: str,
        context: ContextBlock,
    ) -> str:
        """
        Non-streaming generation — returns full response string.
        Useful for batch processing or testing.
        """
        messages = self._build_prompt(user_query, context)
        loop = asyncio.get_event_loop()
        tokens: list[str] = []

        def _run() -> str:
            return "".join(self._generate_sync(messages, stream=False))

        result = await loop.run_in_executor(self._executor, _run)
        return result

    # ── Health ────────────────────────────────────────────────

    def is_ready(self) -> bool:
        return self._llm is not None
