import type {
  AnalysisPatchPayload,
  AnalysisResponse,
  CategoryInfo,
  DevPlanAssessment,
  ProgressResponse,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(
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
      throw new ApiError(detail, res.status);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        "Request timed out while waiting for analysis. Please retry.",
        408
      );
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
}
}

/** Wakes a sleeping free-tier backend (can take ~1 minute) and resolves when it answers. */
export async function warmUpServer(): Promise<void> {
  await requestJson<{ status: string }>("/api/health", {}, 75000);
}


export async function fetchCategories(): Promise<CategoryInfo[]> {
  return requestJson<CategoryInfo[]>("/api/categories");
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
  return requestJson<AnalysisResponse>(`/api/analyses/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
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
  label: string
): Promise<Blob> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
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
    throw new ApiError(msg, res.status);
  }
  return res.blob();
}

