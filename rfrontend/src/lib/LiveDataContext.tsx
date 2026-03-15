'use client';
/**
 * LiveDataContext.tsx
 * Replaces the static demoDataLoader used in the demo frontend.
 * Fetches all required data from the FastAPI backend and exposes
 * it via React Context so every component can consume live data.
 */
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  getTwinBefore,
  getDiagnosis,
  generateContent,
  generateAsset,
  generateAssessment,
  submitAssessment,
  getProfessorDashboard,
  triggerAssetGeneration,
  getGenerationStatus,
} from '../lib/api';

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LiveData {
  twinBefore: any | null;
  twinAfter: any | null;
  diagnosis: any | null;
  contentSpec: any | null;
  videoSpec: any | null;
  assessmentResult: any | null;
  professorDashboard: any | null;
  assetUrls: Record<string, string> | null;
  assetGenerationStatus: string | null;
  loading: Record<string, boolean>;
  errors: Record<string, string | null>;

  // Actions
  fetchTwin: (studentId: string) => Promise<void>;
  fetchDiagnosis: (studentId: string, concept: string) => Promise<void>;
  fetchContent: (studentId: string, concept: string, modality: string) => Promise<void>;
  fetchAssessment: (studentId: string, concept: string) => Promise<void>;
  handleSubmitAssessment: (studentId: string, responses: Record<string, number>) => Promise<any>;
  fetchProfessorDashboard: (studentId: string) => Promise<void>;
  startAssetGeneration: (spec: any) => Promise<void>;
}

const LiveDataContext = createContext<LiveData | null>(null);

const STUDENT_ID = 'student_seif_demo';
const TARGET_CONCEPT = 'recursion';

export function LiveDataProvider({ children }: { children: React.ReactNode }) {
  const [twinBefore, setTwinBefore] = useState<any | null>(null);
  const [twinAfter, setTwinAfter] = useState<any | null>(null);
  const [diagnosis, setDiagnosis] = useState<any | null>(null);
  const [contentSpec, setContentSpec] = useState<any | null>(null);
  const [videoSpec, setVideoSpec] = useState<any | null>(null);
  const [assessmentResult, setAssessmentResult] = useState<any | null>(null);
  const [professorDashboard, setProfessorDashboard] = useState<any | null>(null);
  const [assetUrls, setAssetUrls] = useState<Record<string, string> | null>(null);
  const [assetGenerationStatus, setAssetGenerationStatus] = useState<string | null>(null);
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const [errors, setErrors] = useState<Record<string, string | null>>({});

  const setLoad = (key: string, val: boolean) =>
    setLoading(prev => ({ ...prev, [key]: val }));
  const setErr = (key: string, val: string | null) =>
    setErrors(prev => ({ ...prev, [key]: val }));

  // ── Fetch Twin ─────────────────────────────────────────────────
  const fetchTwin = useCallback(async (studentId: string) => {
    setLoad('twin', true); setErr('twin', null);
    try {
      const data = await getTwinBefore(studentId);
      setTwinBefore(data);
    } catch (e: any) {
      setErr('twin', e.message);
    } finally {
      setLoad('twin', false);
    }
  }, []);

  // ── Fetch Diagnosis ────────────────────────────────────────────
  const fetchDiagnosis = useCallback(async (studentId: string, concept: string) => {
    setLoad('diagnosis', true); setErr('diagnosis', null);
    try {
      const data = await getDiagnosis(studentId, concept);
      setDiagnosis(data);
    } catch (e: any) {
      setErr('diagnosis', e.message);
    } finally {
      setLoad('diagnosis', false);
    }
  }, []);

  // ── Fetch Content ──────────────────────────────────────────────
  const fetchContent = useCallback(async (studentId: string, concept: string, modality: string) => {
    setLoad('content', true); setErr('content', null);
    try {
      const data = await generateContent(studentId, concept, modality);
      setContentSpec(data);
      if (modality === 'video') setVideoSpec(data?.video_spec ?? data);
    } catch (e: any) {
      setErr('content', e.message);
    } finally {
      setLoad('content', false);
    }
  }, []);

  // ── Fetch Assessment ───────────────────────────────────────────
  const fetchAssessment = useCallback(async (studentId: string, concept: string) => {
    setLoad('assessment', true); setErr('assessment', null);
    try {
      const data = await generateAssessment(studentId, concept);
      setAssessmentResult(data);
    } catch (e: any) {
      setErr('assessment', e.message);
    } finally {
      setLoad('assessment', false);
    }
  }, []);

  // ── Submit Assessment & get twin-after ─────────────────────────
  const handleSubmitAssessment = useCallback(async (studentId: string, responses: Record<string, number>) => {
    setLoad('submit', true); setErr('submit', null);
    try {
      const result = await submitAssessment(studentId, responses);
      setTwinAfter(result?.twin_after ?? result);
      return result;
    } catch (e: any) {
      setErr('submit', e.message);
      return null;
    } finally {
      setLoad('submit', false);
    }
  }, []);

  // ── Fetch Professor Dashboard ──────────────────────────────────
  const fetchProfessorDashboard = useCallback(async (studentId: string) => {
    setLoad('professor', true); setErr('professor', null);
    try {
      const data = await getProfessorDashboard(studentId);
      setProfessorDashboard(data);
    } catch (e: any) {
      setErr('professor', e.message);
    } finally {
      setLoad('professor', false);
    }
  }, []);

  // ── Asset Generation ───────────────────────────────────────────
  const startAssetGeneration = useCallback(async (spec: any) => {
    setLoad('assets', true); setErr('assets', null);
    try {
      const res = await triggerAssetGeneration(spec);
      const jobId = res.job_id;
      setAssetGenerationStatus('queued');
      
      // Poll for status
      const interval = setInterval(async () => {
        try {
          const statusRes = await getGenerationStatus(jobId);
          setAssetGenerationStatus(statusRes.status);
          if (statusRes.status === 'done') {
            clearInterval(interval);
            setAssetUrls(statusRes.files);
            setLoad('assets', false);
          } else if (statusRes.status === 'failed') {
            clearInterval(interval);
            setErr('assets', statusRes.error || 'Generation failed');
            setLoad('assets', false);
          }
        } catch (pollErr: any) {
          console.error("Poll error", pollErr);
        }
      }, 3000);
    } catch (e: any) {
      setErr('assets', e.message);
      setLoad('assets', false);
    }
  }, []);

  // ── Auto-load twin on mount ────────────────────────────────────
  useEffect(() => {
    fetchTwin(STUDENT_ID);
  }, [fetchTwin]);

  return (
    <LiveDataContext.Provider value={{
      twinBefore, twinAfter, diagnosis, contentSpec, videoSpec,
      assessmentResult, professorDashboard, assetUrls, assetGenerationStatus, loading, errors,
      fetchTwin, fetchDiagnosis, fetchContent, fetchAssessment,
      handleSubmitAssessment, fetchProfessorDashboard, startAssetGeneration
    }}>
      {children}
    </LiveDataContext.Provider>
  );
}

export function useLiveData(): LiveData {
  const ctx = useContext(LiveDataContext);
  if (!ctx) throw new Error('useLiveData must be used inside <LiveDataProvider>');
  return ctx;
}

export { STUDENT_ID, TARGET_CONCEPT };
