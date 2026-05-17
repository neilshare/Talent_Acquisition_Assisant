import apiClient from "./client";
import type { ResumeBrief, ResumeBulkUploadResponse, ResumeDetail, ResumeUploadResponse } from "./types";

export function uploadResume(file: File): Promise<ResumeUploadResponse> {
  return apiClient.upload<ResumeUploadResponse>("/resumes/upload", file);
}

export function bulkUploadResumes(files: File[]): Promise<ResumeBulkUploadResponse> {
  return apiClient.uploadMany<ResumeBulkUploadResponse>("/resumes/bulk-upload", files);
}

export function listResumes(status = "candidate"): Promise<ResumeBrief[]> {
  return apiClient.get<ResumeBrief[]>("/resumes", { status });
}

export function getResume(id: string, showPii = false): Promise<ResumeDetail> {
  return apiClient.get<ResumeDetail>(`/resumes/${id}`, { show_pii: String(showPii) });
}

export function updateResumeStatus(id: string, status: string): Promise<{ resume_id: string; status: string }> {
  return apiClient.patch<{ resume_id: string; status: string }>(`/resumes/${id}/status`, { status });
}

export function deleteResume(id: string): Promise<{ deleted: string }> {
  return apiClient.delete<{ deleted: string }>(`/resumes/${id}`);
}
