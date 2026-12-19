import { requestJson } from "./api";
import type { AnalysisResponse } from "./types";

export interface ShareStatus {
  token: string;
  submitted_at: string | null;
  pending_count?: number;
}

export interface ClientView {
  title: string;
  objective: string;
  confirmed: string[];
  deliverables: string[];
  out_of_scope: string[];
  questions: { id: string; priority: string; question: string }[];
  submitted: boolean;
}

export const getShare = (id: string) =>
  requestJson<ShareStatus | null>(`/api/analyses/${id}/share`);

export const createShare = (id: string) =>
  requestJson<ShareStatus>(`/api/analyses/${id}/share`, { method: "POST" });

export const revokeShare = (id: string) =>
  requestJson<{ revoked: boolean }>(`/api/analyses/${id}/share`, { method: "DELETE" });

export const fetchClientView = (token: string) =>
  requestJson<ClientView>(`/api/share/${encodeURIComponent(token)}`, {}, 75000);

export const submitClientAnswers = (
  token: string,
  answers: { question_id: string; answer: string }[],
  extra: string
) =>
  requestJson<ClientView>(
    `/api/share/${encodeURIComponent(token)}`,
    { method: "POST", body: JSON.stringify({ answers, extra }) },
    30000
  );

export const analyseShareReply = (analysisId: string, submissionId: string) =>
  requestJson<AnalysisResponse>(
    `/api/analyses/${encodeURIComponent(analysisId)}/share-replies/${encodeURIComponent(submissionId)}/analyse`,
    { method: "POST" },
    100000
  );
