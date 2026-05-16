import apiClient from "./client";
import type { JDResponse, JDVacancySummary } from "./types";

export function createJD(data: {
  title: string;
  raw_text: string;
  department: string;
  location: string;
  vacancy_count?: number | null;
}): Promise<JDResponse> {
  return apiClient.post<JDResponse>("/jds/create", data);
}

export function listJDs(status?: string): Promise<JDResponse[]> {
  const params: Record<string, string> = {};
  if (status) params.status = status;
  return apiClient.get<JDResponse[]>("/jds", params);
}

export function getJD(id: string): Promise<JDResponse> {
  return apiClient.get<JDResponse>(`/jds/${id}`);
}

export function getJDVacancySummary(): Promise<JDVacancySummary> {
  return apiClient.get<JDVacancySummary>("/jds/vacancies/summary");
}

export function parseJDFile(file: File): Promise<{ text: string; filename: string }> {
  return apiClient.upload("/jds/parse-file", file);
}

export function deleteJD(id: string): Promise<void> {
  return apiClient.delete<void>(`/jds/${id}`);
}

export function updateJD(
  id: string,
  data: {
    title?: string;
    raw_text?: string;
    department?: string;
    location?: string;
    vacancy_count?: number | null;
  }
): Promise<JDResponse> {
  return apiClient.patch<JDResponse>(`/jds/${id}`, data);
}
