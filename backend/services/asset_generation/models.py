from pydantic import BaseModel
from typing import List, Optional, Dict

# ─── Slide Models ───

class Slide(BaseModel):
    title: str
    purpose: str
    body_points: List[str]
    equations: List[str]
    visual_type: str
    visual_description: str
    speaker_notes: str

class SlideDeckSpec(BaseModel):
    title: str
    subtitle: str
    student_focus_note: str
    slides: List[Slide]

# ─── Video Models ───

class VideoScene(BaseModel):
    scene_id: str
    start_sec: int
    duration_sec: int
    purpose: str
    narration: str
    on_screen_text: List[str]
    visual_template: str
    manim_clip_key: str
    animation_instructions: str
    equations: List[str]
    transition: str

class VideoSceneSpec(BaseModel):
    video_title: str
    student_reason: str
    duration_target_sec: int
    scenes: List[VideoScene]

# ─── Podcast Models ───

class PodcastSegment(BaseModel):
    title: str
    purpose: str
    script: str
    pause_for_reflection: bool
    self_check_prompt: str

class PodcastEpisodeSpec(BaseModel):
    episode_title: str
    student_context_intro: str
    segments: List[PodcastSegment]
    estimated_duration_sec: int

# ─── Bundle Response ───

class AssetBundleResponse(BaseModel):
    student_id: str
    concept_id: str
    slide_deck: Optional[SlideDeckSpec] = None
    video_spec: Optional[VideoSceneSpec] = None
    podcast_spec: Optional[PodcastEpisodeSpec] = None
