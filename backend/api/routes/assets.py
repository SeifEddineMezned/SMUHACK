from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
from pydantic import BaseModel

from api.dependencies import (
    get_content_spec_generator, get_llm_engine, get_bkt_engine, 
    get_irt_engine, get_risk_engine, get_trajectory_engine,
    get_causal_engine, get_intervention_engine, get_knowledge_graph,
    get_post_intervention_engine
)
from services.content_spec_generator import ContentSpecGenerator, LearningAssetSpec
from api.routes.content import ContentSpecRequest, generate_content_spec

from services.asset_generation.models import SlideDeckSpec, VideoSceneSpec, PodcastEpisodeSpec, AssetBundleResponse
from services.asset_generation.asset_router import AssetRouter
from services.asset_generation.slide_generator import SlideGenerator
from services.asset_generation.video_spec_generator import VideoSpecGenerator
from services.asset_generation.podcast_generator import PodcastGenerator

router = APIRouter(prefix="/assets", tags=["Asset Generation"])


@router.post("/slides", response_model=SlideDeckSpec, summary="Generate personalized Markdown/HTML Slides")
async def generate_slides_route(
    payload: ContentSpecRequest,
    spec: LearningAssetSpec = Depends(generate_content_spec),
    llm = Depends(get_llm_engine)
) -> SlideDeckSpec:
    
    twin = spec.student_state_snapshot
    params = AssetRouter.derive_personalization_params(
        mastery=twin.current_mastery,
        theta=twin.ability_theta,
        risk_label=twin.risk_label,
        root_cause_chain=twin.root_cause_chain,
        prerequisite_focus=twin.prerequisite_focus,
        target_concept=spec.generation_metadata.concept_id,
        recommended_modality=spec.generation_metadata.recommended_modality
    )
    
    gen = SlideGenerator(llm)
    return await gen.generate(spec, params)


@router.post("/video-spec", response_model=VideoSceneSpec, summary="Generate a Remotion Video composition JSON")
async def generate_video_route(
    payload: ContentSpecRequest,
    spec: LearningAssetSpec = Depends(generate_content_spec)
) -> VideoSceneSpec:
    
    twin = spec.student_state_snapshot
    params = AssetRouter.derive_personalization_params(
        mastery=twin.current_mastery,
        theta=twin.ability_theta,
        risk_label=twin.risk_label,
        root_cause_chain=twin.root_cause_chain,
        prerequisite_focus=twin.prerequisite_focus,
        target_concept=spec.generation_metadata.concept_id,
        recommended_modality=spec.generation_metadata.recommended_modality
    )
    
    gen = VideoSpecGenerator() # Doesn't heavily need LLM for timeline calculation
    return gen.generate(spec, params)


@router.post("/podcast", response_model=PodcastEpisodeSpec, summary="Generate Podcast SSML Script")
async def generate_podcast_route(
    payload: ContentSpecRequest,
    spec: LearningAssetSpec = Depends(generate_content_spec),
    llm = Depends(get_llm_engine)
) -> PodcastEpisodeSpec:
    
    twin = spec.student_state_snapshot
    params = AssetRouter.derive_personalization_params(
        mastery=twin.current_mastery,
        theta=twin.ability_theta,
        risk_label=twin.risk_label,
        root_cause_chain=twin.root_cause_chain,
        prerequisite_focus=twin.prerequisite_focus,
        target_concept=spec.generation_metadata.concept_id,
        recommended_modality=spec.generation_metadata.recommended_modality
    )
    
    gen = PodcastGenerator(llm)
    return await gen.generate(spec, params)


@router.post("/all", response_model=AssetBundleResponse, summary="Generate all structural assets")
async def generate_all_route(
    payload: ContentSpecRequest,
    spec: LearningAssetSpec = Depends(generate_content_spec),
    llm = Depends(get_llm_engine)
) -> AssetBundleResponse:
    
    twin = spec.student_state_snapshot
    params = AssetRouter.derive_personalization_params(
        mastery=twin.current_mastery,
        theta=twin.ability_theta,
        risk_label=twin.risk_label,
        root_cause_chain=twin.root_cause_chain,
        prerequisite_focus=twin.prerequisite_focus,
        target_concept=spec.generation_metadata.concept_id,
        recommended_modality=spec.generation_metadata.recommended_modality
    )
    
    sg = SlideGenerator(llm)
    slide_res = await sg.generate(spec, params)
    
    vg = VideoSpecGenerator()
    video_res = vg.generate(spec, params)
    
    pg = PodcastGenerator(llm)
    podcast_res = await pg.generate(spec, params)
    
    return AssetBundleResponse(
        student_id=payload.student_id,
        concept_id=payload.concept_id,
        slide_deck=slide_res,
        video_spec=video_res,
        podcast_spec=podcast_res
    )
