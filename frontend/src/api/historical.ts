import apiClient from "./client";
import type { HistoricalHire } from "./types";

export function createHistoricalHire(data: {
  jd_id: string;
  resume_id: string;
  hire_date?: string;
  performance_rating?: string;
  source?: string;
}): Promise<HistoricalHire> {
  return apiClient.post<HistoricalHire>("/historical-hires", data);
}

export function listHistoricalHires(): Promise<HistoricalHire[]> {
  return apiClient.get<HistoricalHire[]>("/historical-hires");
}
