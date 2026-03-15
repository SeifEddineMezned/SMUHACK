import twinBefore from '../demo-data/twin_before.json';
import diagnosis from '../demo-data/diagnosis.json';
import intervention from '../demo-data/intervention.json';
import contentSpec from '../demo-data/content_spec.json';
import slides from '../demo-data/slides.json';
import videoSpec from '../demo-data/video_spec.json';
import podcast from '../demo-data/podcast.json';
import assessmentResult from '../demo-data/assessment_result.json';
import twinAfter from '../demo-data/twin_after.json';

export type TwinState = typeof twinBefore;
export type DiagnosisData = typeof diagnosis;
export type InterventionData = typeof intervention;
export type ContentSpec = typeof contentSpec;
export type SlidesData = typeof slides;
export type VideoSpec = typeof videoSpec;
export type PodcastData = typeof podcast;
export type AssessmentData = typeof assessmentResult;

export interface DemoData {
  twinBefore: TwinState;
  twinAfter: TwinState;
  diagnosis: DiagnosisData;
  intervention: InterventionData;
  contentSpec: ContentSpec;
  slides: SlidesData;
  videoSpec: VideoSpec;
  podcast: PodcastData;
  assessmentResult: AssessmentData;
}

export function loadDemoData(): DemoData {
  return {
    twinBefore: twinBefore as TwinState,
    twinAfter: twinAfter as TwinState,
    diagnosis: diagnosis as DiagnosisData,
    intervention: intervention as InterventionData,
    contentSpec: contentSpec as ContentSpec,
    slides: slides as SlidesData,
    videoSpec: videoSpec as VideoSpec,
    podcast: podcast as PodcastData,
    assessmentResult: assessmentResult as AssessmentData,
  };
}

export const DEMO_DATA = loadDemoData();
