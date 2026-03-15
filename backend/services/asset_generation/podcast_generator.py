from typing import Any, Dict
from services.content_spec_generator import LearningAssetSpec
from services.asset_generation.models import PodcastEpisodeSpec, PodcastSegment
from services.llm_inference import LLMInferenceEngine
import json

class PodcastGenerator:
    def __init__(self, llm: LLMInferenceEngine):
        self._llm = llm

    async def generate(self, spec: LearningAssetSpec, params: Dict[str, Any]) -> PodcastEpisodeSpec:
        # LLM driven expansion of outlines into conversational SSML-friendly script chunks.
        
        prompt = f"""You are an educational AI tutor hosting a 3-minute mini podcast for student {spec.generation_metadata.student_id}.
Convert the podcast outline into conversational script segments. Speak directly to the student.

Topic: {spec.generation_metadata.concept_name}
Targeting Gap: {spec.student_state_snapshot.prerequisite_focus}

Outline:
{json.dumps(spec.asset_outlines.podcast_outline, indent=2)}

Tone Rule: {params['tone']}
Narration Context: {spec.asset_outlines.narration_script}

Format your output EXACTLY as this JSON schema. Never include markdown text:
{{
  "episode_title": "Mini-session: {spec.generation_metadata.concept_name}",
  "student_context_intro": "Hey, I noticed we've been struggling with...",
  "segments": [
    {{
      "title": "...",
      "purpose": "analogy|explanation|review",
      "script": "The actual spoken words...",
      "pause_for_reflection": true,
      "self_check_prompt": "A quick question for the listener to think about."
    }}
  ],
  "estimated_duration_sec": 120
}}
"""
        try:
            raw_json = await self._llm.generate_full(prompt, None)
            start = raw_json.find("{")
            end   = raw_json.rfind("}") + 1
            if start != -1 and end != 0:
                data = json.loads(raw_json[start:end])
                return PodcastEpisodeSpec(**data)
        except Exception as e:
            print(f"PodcastGen Error: {e}")
            
        # Fallback implementation
        return PodcastEpisodeSpec(
            episode_title=f"Mini-session: {spec.generation_metadata.concept_name}",
            student_context_intro="Hey, I noticed we've been struggling with this concept, so let's break it down.",
            segments=[
                PodcastSegment(
                    title=f"Segment {i+1}",
                    purpose="explanation",
                    script=outline_pt,
                    pause_for_reflection=(i == len(spec.asset_outlines.podcast_outline) - 1),
                    self_check_prompt="Think about how this applies to our recent quiz." if i == len(spec.asset_outlines.podcast_outline) - 1 else ""
                ) for i, outline_pt in enumerate(spec.asset_outlines.podcast_outline)
            ],
            estimated_duration_sec=180
        )
