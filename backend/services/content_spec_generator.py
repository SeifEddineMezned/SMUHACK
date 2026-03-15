"""
services/content_spec_generator.py
------------------------------------
Learning Asset Specification Generator — Redesigned Version.

Produces highly personalized, diagnosis-driven structured LearningAssetSpec 
objects that drive generation pipelines for slides, videos, podcasts, and quizzes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING
from pydantic import BaseModel

from services.rag_pipeline import RAGPipeline, ContextBlock
from services.llm_inference import LLMInferenceEngine
from services.knowledge_graph import ConceptNode
from services.causal_graph_engine import DiagnosisResult
from services.intervention_engine import InterventionPlan
from core.logger import get_logger

if TYPE_CHECKING:
    from api.routes.twin import DigitalTwinResponse

# Alias for backwards-compat reference inside this module
LLMEngine = LLMInferenceEngine

logger = get_logger(__name__)

# ── New Improved Schema ──────────────────────────────────────

class GenerationMetadata(BaseModel):
    student_id: str
    concept_id: str
    concept_name: str
    generated_for_reason: str
    intervention_type: str
    recommended_modality: str
    modality_reason: str

class StudentStateSnapshot(BaseModel):
    student_level: str
    current_mastery: float
    target_mastery: float
    mastery_gap: float
    ability_theta: float
    risk_label: str
    root_cause_chain: List[str]
    prerequisite_focus: str

class PedagogicalStrategy(BaseModel):
    learning_goal: str
    remediation_goal: str
    targeted_misconceptions: List[str]

class ExpectedOutcomes(BaseModel):
    expected_mastery_gain: float
    expected_risk_reduction: Dict[str, str]
    expected_theta_gain: float
    next_concept_if_successful: str

class AssessmentAlignment(BaseModel):
    assessment_targets: List[str]
    post_learning_check_type: str
    expected_question_difficulty: float

class GroundingContext(BaseModel):
    course_grounding_summary: str
    source_chunks: List[str]

class AssetOutlines(BaseModel):
    slide_outline: List[Dict[str, Any]]
    video_outline: List[str]
    podcast_outline: List[str]
    narration_script: str
    practice_questions: List[str]
    visual_plan: List[str]

class LearningAssetSpec(BaseModel):
    generation_metadata: GenerationMetadata
    student_state_snapshot: StudentStateSnapshot
    pedagogical_strategy: PedagogicalStrategy
    expected_outcomes: ExpectedOutcomes
    assessment_alignment: AssessmentAlignment
    grounding_context: GroundingContext
    asset_outlines: AssetOutlines


FILL_PROMPT_TEMPLATE = """You are an expert tutor writing a JSON content spec for a specific student.
Student Profile:
- Ability (Theta): {theta:.2f}
- Weakest Target Concept: {target_concept}
- True Root Cause: {root_cause} (This MUST be reviewed first!)
- Pedagogical Strategy: {complexity}. {remediation}.

Using the RAG context below, produce the exact JSON schema requested.
The narration script, learning goals, and examples must explicitly map backwards to the root cause, and forward to the target concept. Adjust language complexity to the student's ability level.

COURSE MATERIAL:
{context}

TEMPLATE (return ONLY valid JSON, no markdown formatting, no commentary):
{{
  "pedagogical_strategy": {{
    "learning_goal": "The student will build a stable mental model of X by strengthening Y...",
    "remediation_goal": "Repair the assumption that...",
    "targeted_misconceptions": ["misconception 1", "misconception 2"]
  }},
  "grounding_context": {{
    "course_grounding_summary": "Extracted notes regarding memory allocation..."
  }},
  "asset_outlines": {{
    "slide_outline": [
      {{"slide_number": 1, "title": "Why X relies on Y", "content": "..."}},
      {{"slide_number": 2, "title": "Recap: Y", "content": "..."}}
    ],
    "video_outline": ["0:00 - Hook...", "1:00 - Visual explanation of Y...", "2:30 - Applying Y to X..."],
    "podcast_outline": ["Intro", "Analogy for Y", "Explanation of X"],
    "narration_script": "A clear, highly personalized script tailored exactly to the student's root cause ({root_cause}). Speak directly to the student.",
    "practice_questions": ["Question explicitly targeting the gap between Y and X?"],
    "visual_plan": ["Diagram of Y", "Animation bridging to X"]
  }}
}}"""


class ContentSpecGenerator:
    """
    Generates fully structured, diagnosis-aware LearningAssetSpec for any concept.
    """

    def __init__(self, rag: RAGPipeline, llm: LLMInferenceEngine) -> None:
        self._rag = rag
        self._llm = llm

    async def generate_personalized_spec(
        self,
        student_id: str,
        target_concept: str,
        twin_state: 'DigitalTwinResponse',
        diagnosis: DiagnosisResult,
        intervention_plan: InterventionPlan,
        student_gaps: List[str]
    ) -> LearningAssetSpec:
        
        # 1. Extract Personalization Variables
        rc_nodes = diagnosis.root_causes if diagnosis else []
        primary_root = rc_nodes[0].concept_id if rc_nodes else target_concept
        is_prereq_gap = (primary_root != target_concept)
        
        theta = twin_state.ability_theta
        mastery = twin_state.mastery_vector.get(target_concept, 0.5)

        # 2. Derive Generative Strategy
        if mastery < 0.4 or is_prereq_gap:
            complexity = "Low - highly concrete, step-by-step tracing with visual analogies"
            remediation = f"Fix foundation by explicitly focusing on '{primary_root}' BEFORE moving to '{target_concept}'"
            student_level = "novice"
        elif mastery < 0.7:
            complexity = "Medium - analytical and boundary-condition focused"
            remediation = f"Directly address edge cases and typical errors in '{target_concept}'"
            student_level = "intermediate"
        else:
            complexity = "High - abstract, fast-paced synthesis"
            remediation = f"Advance '{target_concept}' to complex transfer tasks"
            student_level = "advanced"

        # 3. Compute Expectations
        expected_gain = 0.25 if is_prereq_gap else 0.15
        new_risk = "Safe" if (mastery + expected_gain) > 0.65 else twin_state.risk_label
        
        causal_chain = diagnosis.causal_chain_display if diagnosis and diagnosis.causal_chain_display else [target_concept]
        intervention_type = intervention_plan.primary_action.action.value if intervention_plan and intervention_plan.primary_action else "targeted_practice"
        
        # Determine Modality
        if mastery < 0.5 or primary_root in ["stack_frames", "memory", "geometry", "tracing"] or twin_state.risk_label in ["At-Risk", "High-Risk"]:
            modality = "video"
            modality_reason = f"Video selected to clearly narrate the structural buildup of '{primary_root}', which strictly reading fails to convey for this high-fragility/high-risk student."
        elif mastery > 0.8:
            modality = "podcast"
            modality_reason = f"Audio explanation of '{target_concept}' suits spaced repetition review for a safe-risk student."
        else:
            modality = "slides"
            modality_reason = f"Slides selected because the student needs compact, visually structured prerequisite remediation before attempting another adaptive quiz."

        # 4. Build Grounded RAG Context
        context: ContextBlock = await self._rag.build_context(
            query=f"Explain {target_concept} focusing on prerequisite {primary_root} with examples and common mistakes",
            concept_id=target_concept,
            student_gaps=student_gaps,
        )

        chunks_text = "\n\n".join(
            f"[Passage {i+1}]: {chunk}" for i, chunk in enumerate(context.retrieved_chunks)
        )
        if not chunks_text:
            chunks_text = f"General domain knowledge for {target_concept} based on prerequisite {primary_root}."

        # 5. Build LLM Prompt
        fill_prompt = FILL_PROMPT_TEMPLATE.format(
            theta=theta,
            target_concept=target_concept,
            root_cause=primary_root,
            complexity=complexity,
            remediation=remediation,
            context=chunks_text
        )

        try:
            raw_json = await self._llm.generate_full(fill_prompt, context)
            filled = self._extract_json(raw_json)
        except Exception as exc:
            logger.warning("llm_spec_fill_failed", error=str(exc))
            filled = {}

        # 6. Assemble Final Output (merging computed values + LLM filled out variables)
        ped_strategy = filled.get("pedagogical_strategy", {})
        grounding    = filled.get("grounding_context", {})
        outlines     = filled.get("asset_outlines", {})

        spec = LearningAssetSpec(
            generation_metadata=GenerationMetadata(
                student_id=student_id,
                concept_id=target_concept,
                concept_name=target_concept.replace("_", " ").title(),
                generated_for_reason=f"Student repeatedly failed '{target_concept}' questions due to a gap in '{primary_root}', leading to {twin_state.risk_label} status.",
                intervention_type=intervention_type,
                recommended_modality=modality,
                modality_reason=modality_reason
            ),
            student_state_snapshot=StudentStateSnapshot(
                student_level=student_level,
                current_mastery=round(mastery, 4),
                target_mastery=0.85,
                mastery_gap=round(max(0, 0.85 - mastery), 4),
                ability_theta=round(theta, 4),
                risk_label=twin_state.risk_label,
                root_cause_chain=causal_chain,
                prerequisite_focus=primary_root
            ),
            pedagogical_strategy=PedagogicalStrategy(
                learning_goal=ped_strategy.get("learning_goal", f"The student will correctly apply {target_concept} by understanding {primary_root}."),
                remediation_goal=ped_strategy.get("remediation_goal", f"Repair the assumption causing errors in {target_concept}."),
                targeted_misconceptions=ped_strategy.get("targeted_misconceptions", [f"Fundamental misunderstanding of {primary_root}."])
            ),
            expected_outcomes=ExpectedOutcomes(
                expected_mastery_gain=expected_gain,
                expected_risk_reduction={"from": twin_state.risk_label, "to": new_risk},
                expected_theta_gain=0.3,
                next_concept_if_successful="advanced_application"
            ),
            assessment_alignment=AssessmentAlignment(
                assessment_targets=[f"trace application of {primary_root}", f"identify boundary of {target_concept}"],
                post_learning_check_type="tracing_exercise" if is_prereq_gap else "conceptual",
                expected_question_difficulty=round(theta + 0.2, 4)
            ),
            grounding_context=GroundingContext(
                course_grounding_summary=grounding.get("course_grounding_summary", f"Aggregated insights spanning {len(context.retrieved_chunks)} foundational passages."),
                source_chunks=[f"chunk_{i}" for i in range(len(context.retrieved_chunks))] if context.retrieved_chunks else ["system_default"]
            ),
            asset_outlines=AssetOutlines(
                slide_outline=outlines.get("slide_outline", [
                    {"slide_number": 1, "title": f"Intro to {target_concept}", "content": "Overview"}
                ]),
                video_outline=outlines.get("video_outline", [
                    f"0:00 - Introduction to {primary_root} and how it guides {target_concept}."
                ]),
                podcast_outline=outlines.get("podcast_outline", [
                    "Introductory analogy aligning the student's foundation."
                ]),
                narration_script=outlines.get("narration_script", f"I saw you've been working on {target_concept}, but let's take a quick look at {primary_root}."),
                practice_questions=outlines.get("practice_questions", [f"Why does {primary_root} matter for {target_concept}?"]),
                visual_plan=outlines.get("visual_plan", [f"Diagram isolating {primary_root} memory mechanics"])
            )
        )

        logger.info(
            "personalized_content_spec_generated",
            concept=target_concept,
            modality=modality,
            is_prereq_gap=is_prereq_gap,
            llm_filled=bool(filled),
        )
        return spec

    # ── Helpers ──────────────────────────────────────────────────

    @staticmethod
    def _extract_json(raw: str) -> Dict[str, Any]:
        """Extract JSON from LLM output that may have surrounding text."""
        start = raw.find("{")
        end   = raw.rfind("}") + 1
        if start == -1 or end == 0:
            return {}
        try:
            return json.loads(raw[start:end])
        except json.JSONDecodeError:
            return {}
