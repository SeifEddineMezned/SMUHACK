from typing import Any, Dict
from services.content_spec_generator import LearningAssetSpec
from services.asset_generation.models import SlideDeckSpec, Slide
from services.llm_inference import LLMInferenceEngine
import json

class SlideGenerator:
    def __init__(self, llm: LLMInferenceEngine):
        self._llm = llm

    async def generate(self, spec: LearningAssetSpec, params: Dict[str, Any]) -> SlideDeckSpec:
        # Build prompt logic from LearningAssetSpec + Params
        
        prompt = f"""You are an expert educational slide creator. Transform this raw content outline into a strictly formatted JSON slide deck.
        
Target Concept: {spec.generation_metadata.concept_name}
Student Level: {spec.student_state_snapshot.student_level}
Current Mastery: {spec.student_state_snapshot.current_mastery}
Root Cause to Fix: {spec.student_state_snapshot.prerequisite_focus}

Personalization Constraints:
- Tone: {params['tone']}
- Pacing: {params['pacing']}
- Visual Support Level: {params['visual_support_level']}
- Prerequisite Weight: {params['prerequisite_weight']}

Outline Given:
{json.dumps(spec.asset_outlines.slide_outline, indent=2)}

RETURN EXACTLY A JSON OBJECT MATCHING THIS SCHEMA:
{{
  "title": "{spec.generation_metadata.concept_name} Review",
  "subtitle": "...",
  "student_focus_note": "A personalized message explaining why this deck exists. Call them out.",
  "slides": [
    {{
      "title": "...",
      "purpose": "context_setting|prerequisite_remediation|advancement",
      "body_points": ["point 1", "point 2"],
      "equations": [],
      "visual_type": "diagram|code_snippet|analogy|text_only",
      "visual_description": "Describe what the visual should be",
      "speaker_notes": "..."
    }}
  ]
}}
Do NOT output markdown code blocks. OUTPUT RAW JSON ONLY. NEVER use triple backticks.
"""
        try:
            raw_json = await self._llm.generate_full(prompt, None)
            start = raw_json.find("{")
            end   = raw_json.rfind("}") + 1
            if start != -1 and end != 0:
                data = json.loads(raw_json[start:end])
                return SlideDeckSpec(**data)
        except Exception as e:
            print(f"SlideGen Error: {e}")
        
        # Fallback if LLM fails
        return SlideDeckSpec(
            title=f"Reviewing {spec.generation_metadata.concept_name}",
            subtitle=f"Focusing on {spec.student_state_snapshot.prerequisite_focus}",
            student_focus_note="Generated specifically to target your prerequisite needs.",
            slides=[
                Slide(
                    title=slide.get("title", f"Slide {i+1}"),
                    purpose="remediation",
                    body_points=[slide.get("content", "")],
                    equations=[],
                    visual_type="text_only",
                    visual_description="None",
                    speaker_notes="Focus on the key concepts."
                ) for i, slide in enumerate(spec.asset_outlines.slide_outline)
            ]
        )
