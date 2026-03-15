from typing import Any, Dict
from services.content_spec_generator import LearningAssetSpec
from services.asset_generation.models import VideoSceneSpec, VideoScene
import json

class VideoSpecGenerator:
    """
    Builds the deterministic JSON composition instruction set for video composition rendering.
    Maps known root-causes onto standard pre-built Manim animation library keys.
    """
    def __init__(self, llm: Any = None):
        self._llm = llm
        
    def _map_manim_clip(self, root_cause: str) -> str:
        mapping = {
            "stack_frames": "stack_frames_push",
            "memory": "memory_layout_basic",
            "tracing": "code_trace_split_view",
            "geometry": "node_edge_traversal",
            "recursion": "recursion_tree_intro"
        }
        return mapping.get(root_cause.lower(), "generic_concept_intro")

    def generate(self, spec: LearningAssetSpec, params: Dict[str, Any]) -> VideoSceneSpec:
        
        root_cause = str(spec.student_state_snapshot.prerequisite_focus)
        clip_key = self._map_manim_clip(root_cause)
        
        scenes = []
        current_sec = 0
        
        for i, outline_pt in enumerate(spec.asset_outlines.video_outline):
            
            # Estimate word count narration at 2 words per second (120wpm)
            duration = max(10, len(outline_pt.split()) // 2)
            
            # Map outline bullets to a timeline scene
            scene = VideoScene(
                scene_id=f"scene_{i+1}",
                start_sec=current_sec,
                duration_sec=duration,
                purpose="context_setting" if i == 0 else "remediation" if i == 1 else "application",
                narration=outline_pt,
                on_screen_text=[f"{root_cause.replace('_', ' ').title()}", "Key Focus" if i==0 else "Apply"],
                visual_template="split_screen" if i > 0 else "full_screen_graphic",
                manim_clip_key=clip_key if i == 1 else f"{clip_key}_followup",
                animation_instructions=f"Animate focusing on {root_cause}",
                equations=[],
                transition="fade_to_black" if i == len(spec.asset_outlines.video_outline)-1 else "crossfade"
            )
            scenes.append(scene)
            current_sec += duration
            
        return VideoSceneSpec(
            video_title=f"Exploring {spec.generation_metadata.concept_name}",
            student_reason=spec.generation_metadata.generated_for_reason,
            duration_target_sec=current_sec,
            scenes=scenes
        )
