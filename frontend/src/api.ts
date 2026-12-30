import type { AppConfig, Run, RunEvent, RunSummary } from "./types";

const KEY = "devteam.apiKey";

export const getApiKey = (): string => localStorage.getItem(KEY) ?? "";
export const setApiKey = (value: string): void => {
  if (value) localStorage.setItem(KEY, value);
  else localStorage.removeItem(KEY);
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const key = getApiKey();
  if (key) headers["X-API-Key"] = key;
  const res = await fetch(`/api${path}`, { ...init, headers: { ...headers, ...init.headers } });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  config: () => request<AppConfig>("/config"),
  listRuns: () => request<RunSummary[]>("/runs"),
  getRun: (id: number) => request<Run>(`/runs/${id}`),
  events: (id: number, after = 0) => request<RunEvent[]>(`/runs/${id}/events?after=${after}`),
  createRun: (requirement: string) => post<Run>("/runs", { requirement }),
  approvePlan: (id: number) => post<Run>(`/runs/${id}/plan/approve`),
  revisePlan: (id: number, feedback: string) => post<Run>(`/runs/${id}/plan/revise`, { feedback }),
  approve: (id: number) => post<Run>(`/runs/${id}/approve`),
  requestChanges: (id: number, feedback: string) => post<Run>(`/runs/${id}/changes`, { feedback }),
  reject: (id: number) => post<Run>(`/runs/${id}/reject`),
  retry: (id: number) => post<Run>(`/runs/${id}/retry`),
  publish: (id: number, body: { repo_name: string; private: boolean; description: string }) =>
    post<{ url: string; files: number }>(`/runs/${id}/publish`, body),
  downloadUrl: (id: number) => `/api/runs/${id}/download`,
  /** The zip endpoint needs the API key header, so fetch it as a blob. */
  async download(id: number): Promise<Blob> {
    const key = getApiKey();
    const res = await fetch(`/api/runs/${id}/download`, { headers: key ? { "X-API-Key": key } : {} });
    if (!res.ok) throw new ApiError(res.status, res.statusText);
    return res.blob();
  },
};
