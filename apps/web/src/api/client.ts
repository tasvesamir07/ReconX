import type { components } from "./generated";

export type UserPublic = components["schemas"]["UserPublic"];
export type LoginRequest = components["schemas"]["LoginRequest"];
export type LoginResponse = components["schemas"]["LoginResponse"];
export type MfaEnrollVerifyRequest = components["schemas"]["MfaEnrollVerifyRequest"];
export type InvitationValidateResponse = components["schemas"]["InvitationValidateResponse"];
export type RegisterWithInviteRequest = components["schemas"]["RegisterWithInviteRequest"];
export type AuthorizationPublic = components["schemas"]["AuthorizationPublic"];
export type ApprovedDomainPublic = components["schemas"]["ApprovedDomainPublic"];
export type ModeratorReviewRequest = components["schemas"]["ModeratorReviewRequest"];
export type DomainRevokeResponse = components["schemas"]["DomainRevokeResponse"];
export type ScanCreateRequest = components["schemas"]["ScanCreateRequest"];
export type ScanPublic = components["schemas"]["ScanPublic"];
export type ScanEventPublic = components["schemas"]["ScanEventPublic"];
export type ReportBundlePublic = components["schemas"]["ReportBundlePublic"];
export type FindingPublic = components["schemas"]["FindingPublic"];
export type EvidencePublic = components["schemas"]["EvidencePublic"];
export type ScanDiffResponse = components["schemas"]["ScanDiffResponse"];
export type AdminOverviewResponse = components["schemas"]["AdminOverviewResponse"];
export type PolicyPublic = components["schemas"]["PolicyPublic"];
export type CommandLogPublic = components["schemas"]["CommandLogPublic"];
export type LiveOperationScan = components["schemas"]["LiveOperationScan"];
export type AuditLogEntry = components["schemas"]["AuditLogEntry"];
export type AuditChainVerifyResponse = components["schemas"]["AuditChainVerifyResponse"];

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const parts = document.cookie.split(";").map((p) => p.trim());
  for (const part of parts) {
    if (part.startsWith(`${name}=`)) {
      return decodeURIComponent(part.slice(name.length + 1));
    }
  }
  return null;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers);
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (!headers.has("Content-Type") && init.body && !isFormData) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = getCookie("reconx_csrf");
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON error
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
