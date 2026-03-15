/**
 * api.ts
 * Central API client for the Digi Twin real frontend.
 * All calls go to the FastAPI backend running at NEXT_PUBLIC_API_URL (default: http://localhost:8000).
 */

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

async function apiFetch<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(opts?.headers ?? {}) },
    ...opts,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${path} → ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

// ─── Student Twin ────────────────────────────────────────────────
export const getTwinBefore = (studentId: string) =>
  apiFetch<any>(`/student/${studentId}/twin`);

// ─── Diagnosis ───────────────────────────────────────────────────
export const getDiagnosis = (studentId: string, concept: string) =>
  apiFetch<any>('/diagnosis', {
    method: 'POST',
    body: JSON.stringify({ student_id: studentId, target_concept: concept }),
  });

// ─── Content Spec ────────────────────────────────────────────────
export const generateContent = (studentId: string, concept: string, modality = 'video') =>
  apiFetch<any>('/content', {
    method: 'POST',
    body: JSON.stringify({ student_id: studentId, concept, modality }),
  });

// ─── Asset Generation ────────────────────────────────────────────
export const generateAsset = (studentId: string, concept: string, modality: string) =>
  apiFetch<any>('/assets/generate', {
    method: 'POST',
    body: JSON.stringify({ student_id: studentId, concept, modality }),
  });

// ─── Assessment ──────────────────────────────────────────────────
export const generateAssessment = (studentId: string, concept: string) =>
  apiFetch<any>('/assessment/generate', {
    method: 'POST',
    body: JSON.stringify({ student_id: studentId, concept }),
  });

export const submitAssessment = (studentId: string, responses: Record<string, number>) =>
  apiFetch<any>('/assessment/submit', {
    method: 'POST',
    body: JSON.stringify({ student_id: studentId, responses }),
  });

// ─── Dashboard ───────────────────────────────────────────────────
export const getProfessorDashboard = (studentId: string) =>
  apiFetch<any>(`/dashboard/student/${studentId}`);

// ─── Risk (Twin After) ───────────────────────────────────────────
export const getRisk = (studentId: string) =>
  apiFetch<any>(`/risk/${studentId}`);

// ─── Asset Generation ────────────────────────────────────────────
export const triggerAssetGeneration = (spec: any) =>
  apiFetch<any>('/generate/assets', {
    method: 'POST',
    body: JSON.stringify(spec),
  });

export const getGenerationStatus = (jobId: string) =>
  apiFetch<any>(`/generate/status/${jobId}`);
