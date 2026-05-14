import apiClient from "./client";
import type { JDResponse } from "./types";

export function createJD(data: {
  title: string;
  raw_text: string;
  department: string;
  location: string;
}): Promise<JDResponse> {
  return apiClient.post<JDResponse>("/jds/create", data);
}

export function listJDs(status = "open"): Promise<JDResponse[]> {
  return apiClient.get<JDResponse[]>("/jds", { status });
}

export function getJD(id: string): Promise<JDResponse> {
  return apiClient.get<JDResponse>(`/jds/${id}`);
}

export function parseJDFile(file: File): Promise<{ text: string; filename: string }> {
  return apiClient.upload("/jds/parse-file", file);
}

export function updateJD(
  id: string,
  data: { title?: string; raw_text?: string; department?: string; location?: string }
): Promise<JDResponse> {
  return apiClient.patch<JDResponse>(`/jds/${id}`, data);
}
