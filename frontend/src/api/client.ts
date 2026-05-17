const BASE = "/api";

function buildUrl(path: string, params?: Record<string, string>): string {
  if (!params || Object.keys(params).length === 0) return `${BASE}${path}`;
  const qs = new URLSearchParams(params).toString();
  return `${BASE}${path}?${qs}`;
}

// NOTE: localStorage auth is for dev/internal use only.
// For production, replace with session-based or OAuth2 token management
// to avoid XSS-based token theft.
function authHeaders(): Record<string, string> {
  const key = localStorage.getItem("agent-ta-auth-key") || "";
  if (key) {
    return { Authorization: `Bearer ${key}` };
  }
  return {};
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json", ...authHeaders(), ...options?.headers },
    ...options,
  });
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(body || `${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export const apiClient = {
  get<T>(path: string, params?: Record<string, string>): Promise<T> {
    return request<T>(buildUrl(path, params));
  },
  post<T>(path: string, data?: unknown): Promise<T> {
    return request<T>(buildUrl(path), {
      method: "POST",
      body: data ? JSON.stringify(data) : undefined,
    });
  },
  patch<T>(path: string, data: unknown): Promise<T> {
    return request<T>(buildUrl(path), {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  },
  delete<T>(path: string): Promise<T> {
    return request<T>(buildUrl(path), { method: "DELETE" });
  },
  upload<T>(path: string, file: File): Promise<T> {
    const form = new FormData();
    form.append("file", file);
    return fetch(buildUrl(path), {
      method: "POST",
      headers: { ...authHeaders() },
      body: form,
    }).then(async (resp) => {
      if (!resp.ok) {
        const body = await resp.text();
        throw new Error(body);
      }
      return resp.json();
    });
  },
  uploadMany<T>(path: string, files: File[]): Promise<T> {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    return fetch(buildUrl(path), {
      method: "POST",
      headers: { ...authHeaders() },
      body: form,
    }).then(async (resp) => {
      if (!resp.ok) {
        const body = await resp.text();
        throw new Error(body || `${resp.status} ${resp.statusText}`);
      }
      return resp.json();
    });
  },
};

export default apiClient;
