import { getSupabaseClient } from "@/lib/supabase";

const activeTenantKey = "rolesync.activeTenantId";

export type Organization = {
  organization_id: string;
  name: string;
  role: "owner" | "recruiter" | "reviewer";
};

export type Job = {
  job_id: string;
  version_id: string | null;
  title: string;
  status: string;
  version: number | null;
  approved: boolean;
  created_at: string;
};

export type Candidate = {
  candidate_id: string;
  document_id: string;
  job_version_id: string;
  filename: string;
  status: string;
  parser: string | null;
  submitted_at: string;
};

export type ResumeUploadResponse = {
  job_version_id: string;
  accepted: {
    candidate_id: string;
    extraction_job_id: string;
    filename: string;
    status: string;
    parser: string;
    warning: string | null;
  }[];
  rejected: {
    filename: string;
    code: string;
    message: string;
  }[];
};

export type Evidence = {
  criterion: string;
  status: "supported" | "unknown";
  evidence: string;
  source: string;
};

export type ScreenResult = {
  candidate_id: string;
  filename: string;
  score: number;
  decision: string;
  evidence: Evidence[];
};

export function getActiveTenantId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(activeTenantKey);
}

export function setActiveTenantId(tenantId: string): void {
  window.localStorage.setItem(activeTenantKey, tenantId);
}

export function clearActiveTenantId(): void {
  window.localStorage.removeItem(activeTenantKey);
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");
  if (!apiUrl) throw new Error("The RoleSync API URL is not configured.");

  const supabase = getSupabaseClient();
  if (!supabase) {
    throw new Error("Supabase is not configured. Add its public URL and publishable key.");
  }

  const { data, error } = await supabase.auth.getSession();
  if (error) throw new Error(`Could not read the sign-in session: ${error.message}`);
  if (!data.session) throw new Error("Sign in before using the workspace.");

  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${data.session.access_token}`);
  const tenantId = getActiveTenantId();
  if (tenantId) headers.set("X-Tenant-ID", tenantId);
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${apiUrl}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.text();
    let message = `Request failed (${response.status}).`;
    if (body) {
      try {
        const payload: unknown = JSON.parse(body);
        if (
          typeof payload === "object" &&
          payload !== null &&
          "detail" in payload
        ) {
          const detail = payload.detail;
          if (typeof detail === "string") message = detail;
          else if (
            typeof detail === "object" &&
            detail !== null &&
            "message" in detail &&
            typeof detail.message === "string"
          ) {
            message = detail.message;
          }
        } else {
          message = body;
        }
      } catch {
        message = body;
      }
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}
