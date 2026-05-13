import apiClient from "./client";
import type { MatchResponse } from "./types";

export function runMatch(jd_id: string): Promise<MatchResponse> {
  return apiClient.post<MatchResponse>("/match", { jd_id });
}

export function getMatch(match_id: string): Promise<MatchResponse> {
  return apiClient.get<MatchResponse>(`/match/${match_id}`);
}

export function listMatchHistory(): Promise<MatchResponse[]> {
  return apiClient.get<MatchResponse[]>("/match");
}
