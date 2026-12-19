import type {
  AnalysisListItem,
  AnalysisPatchPayload,
  AnalysisResponse,
  BaselineResponse,
  CategoryInfo,
  DevPlanAssessment,
  ProgressResponse,
  TextExtractResponse,
} from "./types";
import { ownerKey } from "./ownerKey";
import { authHeader, clearToken, getToken } from "./token";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

const TECHNICAL = /(gemini|traceback|unavailable|resource_exhausted|\{['"]error|internal server error|sqlalchemy|psycopg|exception|stack trace)/i;

/** Turns any server or network failure into one plain sentence a non-technical person can act on. */
export function friendlyMessage(status: number, raw?: string | null): string {
  const text = (raw ?? "").trim();
  if (text && !TECHNICAL.test(text) && !/^Request failed/i.test(text)) return text;
  if (status === 0) {
    return "We can't reach the server right now. Check your internet connection and try again. If the site was idle, it can take up to a minute to wake up.";
  }
  if (status === 408) return "This is taking longer than expected. Please try again.";
  if (status === 413) return "That file or text is too large. Please use something shorter.";
  if (status === 429) return "That was a bit too fast. Please wait a moment and try again.";
  if (status === 401) return "Please sign in again to continue.";
  if (status === 403) return "You don't have access to this.";
  if (status === 404) return "We couldn't find that. It may have been removed.";
  if (status === 400 || status === 422) {
    return "Some of the information looks incomplete. Please check it and try again.";
  }
  if (status === 502 || status === 503 || status === 504) {
    return "The service is busy or waking up. Please wait a few seconds and try again.";
  }
  if (status >= 500) return "Something went wrong on our side. Please try again in a moment.";
  return "Something went wrong. Please try again.";
}

export async function requestJson<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 50000
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        "X-Owner-Key": ownerKey(),
        ...authHeader(),
        ...(init.headers || {}),
      },
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const body = await res.json();
        if (typeof body?.detail === "string") detail = body.detail;
        else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
          detail = body.detail[0].msg;
        }
      } catch {
        // ignore JSON parse error on error response
      }
      if (res.status === 401 && getToken() && path !== "/api/auth/signin") {
        clearToken(); // expired session: continue as a guest
        window.location.reload();
      }
      throw new ApiError(friendlyMessage(res.status, detail), res.status);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(friendlyMessage(408), 408);
    }
    if (err instanceof TypeError) {
      throw new ApiError(friendlyMessage(0), 0); // network failure or blocked request
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
  }
}

export async function fetchCategories(): Promise<CategoryInfo[]> {
  return requestJson<CategoryInfo[]>("/api/categories");
}

/** Wakes a sleeping free-tier backend (can take ~1 minute) and resolves when it answers. */
export async function warmUpServer(): Promise<void> {
  await requestJson<{ status: string }>("/api/health", {}, 75000);
}

export async function listAnalyses(
  limit = 25,
  q = ""
): Promise<AnalysisListItem[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (q.trim()) params.set("q", q.trim());
  return requestJson<AnalysisListItem[]>(`/api/analyses?${params.toString()}`);
}

export async function extractUploadedText(
  filename: string,
  contentBase64: string
): Promise<TextExtractResponse> {
  return requestJson<TextExtractResponse>("/api/extract-text", {
    method: "POST",
    body: JSON.stringify({ filename, content_base64: contentBase64 }),
  });
}

export async function createAnalysis(
  originalText: string,
  options: { background?: boolean } = {}
): Promise<AnalysisResponse> {
  const query = options.background ? "?background=true" : "";
  return requestJson<AnalysisResponse>(`/api/analyses${query}`, {
    method: "POST",
    body: JSON.stringify({ original_text: originalText }),
  });
}

export async function getAnalysis(id: string): Promise<AnalysisResponse> {
  return requestJson<AnalysisResponse>(`/api/analyses/${id}`);
}

export async function getProgress(id: string): Promise<ProgressResponse> {
  return requestJson<ProgressResponse>(`/api/analyses/${id}/progress`);
}

export async function patchAnalysis(
  id: string,
  payload: AnalysisPatchPayload
): Promise<AnalysisResponse> {
  const timeoutMs = payload.category_override ? 150000 : 50000;
  return requestJson<AnalysisResponse>(
    `/api/analyses/${id}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
    timeoutMs
  );
}

/** Analyse a client's follow-up message (v2, v3, ...) against the locked baseline. */
export async function addClientReply(
  id: string,
  replyText: string
): Promise<AnalysisResponse> {
  return requestJson<AnalysisResponse>(
    `/api/analyses/${id}/replies`,
    {
      method: "POST",
      body: JSON.stringify({ reply_text: replyText }),
    },
    100000
  );
}

/** Version 1 exactly as it was analysed, before any client reply was applied. */
export async function getBaseline(id: string): Promise<BaselineResponse> {
  return requestJson<BaselineResponse>(`/api/analyses/${id}/baseline`);
}

export async function deleteAnalysis(id: string): Promise<void> {
  await requestJson<{ deleted: boolean }>(`/api/analyses/${id}`, {
    method: "DELETE",
  });
}

export async function fetchDevPlanAssessment(
  id: string
): Promise<DevPlanAssessment> {
  return requestJson<DevPlanAssessment>(`/api/analyses/${id}/dev-plan`);
}

export interface DevPlanExportOptions {
  confirmUncertain: boolean;
  includeDiagram: boolean;
  diagramPngBase64?: string | null;
}

export async function downloadDevPlanPdf(
  id: string,
  opts: DevPlanExportOptions
): Promise<Blob> {
  return _postBlob(
    `${API_BASE}/api/analyses/${id}/dev-plan/pdf`,
    {
      confirm_uncertain: opts.confirmUncertain,
      include_diagram: opts.includeDiagram,
      diagram_png_base64: opts.includeDiagram ? opts.diagramPngBase64 ?? null : null,
    },
    "PDF"
  );
}

export async function downloadDevPlanDocx(
  id: string,
  opts: DevPlanExportOptions
): Promise<Blob> {
  return _postBlob(
    `${API_BASE}/api/analyses/${id}/dev-plan/docx`,
    {
      confirm_uncertain: opts.confirmUncertain,
      include_diagram: opts.includeDiagram,
      diagram_png_base64: opts.includeDiagram ? opts.diagramPngBase64 ?? null : null,
    },
    "Word document"
  );
}

export async function downloadDiagramAsPdf(
  id: string,
  diagramPngBase64: string
): Promise<Blob> {
  return _postBlob(
    `${API_BASE}/api/analyses/${id}/dev-diagram/pdf`,
    { diagram_png_base64: diagramPngBase64 },
    "Diagram PDF"
  );
}

async function _postBlob(
  url: string,
  body: unknown,
  label: string,
  timeoutMs = 30000
): Promise<Blob> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json", "X-Owner-Key": ownerKey(), ...authHeader() },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      let msg = `Failed to generate ${label} (${res.status})`;
      try {
        const parsed = await res.json();
        if (typeof parsed?.detail?.message === "string") msg = parsed.detail.message;
        else if (typeof parsed?.detail === "string") msg = parsed.detail;
      } catch {
        // ignore
      }
      throw new ApiError(friendlyMessage(res.status, msg), res.status);
    }
    return res.blob();
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        `Generating ${label} took too long. Please try again.`,
        408
      );
    }
    if (err instanceof TypeError) {
      throw new ApiError(friendlyMessage(0), 0);
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
  }
}