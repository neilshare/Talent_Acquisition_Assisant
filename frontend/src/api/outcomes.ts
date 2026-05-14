import apiClient from "./client";
import type { CandidateOutcome } from "./types";

export function createCandidateOutcome(data: {
  jd_id: string;
  resume_id: string;
  outcome: CandidateOutcome["outcome"];
  reason?: string;
  decision_notes?: string;
  decision_date?: string;
  source?: string;
}): Promise<CandidateOutcome> {
  return apiClient.post<CandidateOutcome>("/candidate-outcomes", data);
}

export function listCandidateOutcomes(params?: {
  jd_id?: string;
  resume_id?: string;
  outcome?: CandidateOutcome["outcome"];
}): Promise<CandidateOutcome[]> {
  return apiClient.get<CandidateOutcome[]>("/candidate-outcomes", params);
}
