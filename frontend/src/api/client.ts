import type {
  DraftResponse,
  MatchItem,
  MatchesResponse,
  OutreachRecord,
  PDFUploadResponse,
  Profile,
  ProfileUpdatePayload,
  StartupsDirectoryResponse,
  SystemConfig,
} from "../types";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const payload = await response.json();
      if (typeof payload.detail === "string") {
        message = payload.detail;
      } else if (payload.detail && typeof payload.detail === "object") {
        message = payload.detail.message || message;
        code = payload.detail.code;
      }
    } catch {
      // Ignore JSON parse failures on non-JSON error responses.
    }
    throw new ApiError(message, response.status, code);
  }
  return response.json() as Promise<T>;
}

export const api = {
  getConfig: () => request<SystemConfig>("/api/config"),

  getProfile: () => request<Profile | null>("/api/profile"),

  loadSampleProfile: (confirm = false) =>
    request<Profile>(`/api/profile/sample?confirm=${confirm ? "true" : "false"}`, {
      method: "POST",
    }),

  saveProfile: (payload: ProfileUpdatePayload) =>
    request<Profile>("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  discardProfileDraft: () =>
    request<Profile>("/api/profile/discard-draft", {
      method: "POST",
    }),

  uploadProfilePdf: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return request<PDFUploadResponse>("/api/profile/upload", {
      method: "POST",
      body: formData,
    });
  },

  resetSession: () =>
    request<{ reset: boolean }>("/api/session/reset", {
      method: "POST",
    }),

  listStartups: () => request<StartupsDirectoryResponse>("/api/startups"),

  getMatches: () => request<MatchesResponse>("/api/matches"),

  getFounderDetail: (founderId: number) => request<MatchItem>(`/api/founders/${founderId}`),

  getFounderDraft: async (founderId: number): Promise<DraftResponse | null> => {
    const res = await request<{ draft: DraftResponse | null }>(`/api/drafts/founder/${founderId}`);
    return res.draft;
  },

  generateDraft: (founderId: number, replaceManualEdits = false) =>
    request<DraftResponse>("/api/drafts/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        founder_id: founderId,
        replace_manual_edits: replaceManualEdits,
      }),
    }),

  saveDraft: (founderId: number, subject: string, body: string) =>
    request<DraftResponse>("/api/drafts", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ founder_id: founderId, subject, body }),
    }),

  listOutreach: () => request<OutreachRecord[]>("/api/outreach"),

  testSendOutreach: (
    outreachId: number,
    confirmedReview: boolean,
    idempotencyKey: string,
    reviewedSubject: string,
    reviewedBody: string
  ) =>
    request<OutreachRecord>(`/api/outreach/${outreachId}/test-send`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        confirmed_review: confirmedReview,
        idempotency_key: idempotencyKey,
        reviewed_subject: reviewedSubject,
        reviewed_body: reviewedBody,
      }),
    }),

  updateOutreachTracking: (outreachId: number, outcome: string, notes: string) =>
    request<OutreachRecord>(`/api/outreach/${outreachId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ outcome, notes }),
    }),
};
