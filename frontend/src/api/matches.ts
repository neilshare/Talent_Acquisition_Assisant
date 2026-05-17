import apiClient from "./client";
import type { MatchResponse, MatchRunRequest } from "./types";

export function runMatch(request: MatchRunRequest): Promise<MatchResponse> {
  return apiClient.post<MatchResponse>("/match", request);
}

export function getMatch(match_id: string): Promise<MatchResponse> {
  return apiClient.get<MatchResponse>(`/match/${match_id}`);
}

export function listMatchHistory(): Promise<MatchResponse[]> {
  return apiClient.get<MatchResponse[]>("/match");
}
