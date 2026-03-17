const API_BASE = "/api/v1";

// ─── Types ────────────────────────────────────────────────────────────────────

export type RiskLevel = "minimal" | "limited" | "high" | "unacceptable";
export type SystemStatus = "active" | "pilot" | "retired" | "planned";
export type ComplaintType =
  | "information_request"
  | "explanation_request"
  | "complaint"
  | "correction_request";
export type ComplaintStatus =
  | "received"
  | "processing"
  | "resolved"
  | "rejected";

export interface Municipality {
  id: string;
  name: string;
  region: string;
  population: number;
  website?: string;
  contactEmail?: string;
  systemCount: number;
}

export interface AISystem {
  id: string;
  municipalityId: string;
  name: string;
  department: string;
  description: string;
  purpose: string;
  riskLevel: RiskLevel;
  status: SystemStatus;
  vendor?: string;
  deployedAt?: string;
  lastReviewedAt?: string;
  dataSubjects?: string[];
  dataSources?: string[];
  humanOversight: string;
  transparencyMeasures?: string[];
  documentationUrl?: string;
  sourceCodeUrl?: string;
  euAiActArticles?: string[];
  tags?: string[];
  makesAutomatedDecisions?: boolean;
}

export interface FRIARightsCategory {
  id: string;
  name: string;
  score: number; // 0–100, higher = more risk
  summary: string;
  findings: string[];
  mitigations: string[];
}

export interface FRIAAssessment {
  systemId: string;
  overallRisk: RiskLevel;
  overallScore: number;
  assessedAt: string;
  nextReviewAt: string;
  assessor: string;
  summary: string;
  categories: FRIARightsCategory[];
  recommendations: string[];
  approvedBy?: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
}

export interface ChatResponse {
  sessionId: string;
  message: ChatMessage;
  referencedSystems?: Pick<AISystem, "id" | "name" | "municipalityId">[];
  suggestedActions?: Array<{
    label: string;
    href: string;
  }>;
  euArticleRefs?: string[];
}

export interface ComplaintCreate {
  type: ComplaintType;
  systemId?: string;
  description: string;
  contactEmail?: string;
  language?: string;
}

export interface ComplaintResponse {
  referenceCode: string;
  type: ComplaintType;
  status: ComplaintStatus;
  estimatedResponseDays: number;
  routedTo: string;
  createdAt: string;
  message: string;
}

export interface ComplaintStatusResponse {
  referenceCode: string;
  type: ComplaintType;
  status: ComplaintStatus;
  createdAt: string;
  updatedAt: string;
  resolution?: string;
  estimatedResponseDays: number;
}

export interface Stats {
  totalMunicipalities: number;
  totalSystems: number;
  totalComplaints: number;
  openComplaints: number;
  resolvedComplaints: number;
  chatSessions: number;
  friaAssessments?: number;
  systemsByRisk: Record<RiskLevel, number>;
  complaintsByStatus?: Record<ComplaintStatus, number>;
  recentComplaints: Array<{
    referenceCode: string;
    type: ComplaintType;
    status: ComplaintStatus;
    municipalityName: string;
    createdAt: string;
  }>;
  recentActivity?: Array<{
    timestamp: string;
    action: string;
    subject?: string;
    user?: string;
  }>;
  languageDistribution?: Record<string, number>;
}

export interface AdminUser {
  id: string;
  email: string;
  name: string;
  role: "admin" | "user";
  active: boolean;
  createdAt: string;
  lastLoginAt?: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  action: string;
  user?: string;
  subject?: string;
  details?: string;
  ipAddress?: string;
}

// ─── Error handling ───────────────────────────────────────────────────────────

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string
  ) {
    super(detail);
    this.name = "ApiError";
  }
}

// ─── Token management ─────────────────────────────────────────────────────────

const TOKEN_KEY = "admin-jwt-token";
const API_KEY_SESSION = "admin-api-key";

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(API_KEY_SESSION);
}

export function isAuthenticated(): boolean {
  return !!getToken() || !!sessionStorage.getItem(API_KEY_SESSION);
}

// ─── HTTP helper ──────────────────────────────────────────────────────────────

async function fetchJson<T>(
  path: string,
  options?: RequestInit & { apiKey?: string }
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  if (options?.apiKey) {
    headers["X-API-Key"] = options.apiKey;
  }

  // Copy extra headers from options
  if (options?.headers) {
    const extra = options.headers as Record<string, string>;
    Object.assign(headers, extra);
  }

  const { apiKey: _unused, headers: _headers, ...rest } = options ?? {};
  void _unused;
  void _headers;

  const response = await fetch(`${API_BASE}${path}`, {
    headers,
    ...rest,
  });

  if (response.status === 401) {
    clearToken();
    throw new ApiError(401, "Unauthorized");
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      detail = body.detail ?? detail;
    } catch {
      // ignore parse error
    }
    throw new ApiError(response.status, detail);
  }

  return response.json() as Promise<T>;
}

// ─── Auth ─────────────────────────────────────────────────────────────────────

export interface LoginResponse {
  token: string;
  user: AdminUser;
}

export async function login(email: string, password: string): Promise<LoginResponse> {
  const res = await fetchJson<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setToken(res.token);
  return res;
}

export async function getMe(): Promise<AdminUser> {
  return fetchJson<AdminUser>("/auth/me");
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  await fetchJson<void>("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

// ─── Municipalities ───────────────────────────────────────────────────────────

export async function getMunicipalities(): Promise<Municipality[]> {
  return fetchJson<Municipality[]>("/municipalities");
}

export async function getMunicipality(id: string): Promise<Municipality> {
  return fetchJson<Municipality>(`/municipalities/${id}`);
}

// ─── Registry ─────────────────────────────────────────────────────────────────

export async function getSystems(municipalityId: string): Promise<AISystem[]> {
  return fetchJson<AISystem[]>(`/municipalities/${municipalityId}/systems`);
}

export async function getSystem(
  municipalityId: string,
  systemId: string
): Promise<AISystem> {
  return fetchJson<AISystem>(
    `/municipalities/${municipalityId}/systems/${systemId}`
  );
}

export async function getSystemFRIA(
  municipalityId: string,
  systemId: string
): Promise<FRIAAssessment> {
  return fetchJson<FRIAAssessment>(
    `/municipalities/${municipalityId}/systems/${systemId}/fria`
  );
}

export async function searchSystems(query: string): Promise<AISystem[]> {
  const params = new URLSearchParams({ q: query });
  return fetchJson<AISystem[]>(`/systems/search?${params.toString()}`);
}

export async function createSystem(
  municipalityId: string,
  data: Omit<AISystem, "id" | "municipalityId">
): Promise<AISystem> {
  return fetchJson<AISystem>(`/municipalities/${municipalityId}/systems`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function updateSystem(
  municipalityId: string,
  systemId: string,
  data: Partial<AISystem>
): Promise<AISystem> {
  return fetchJson<AISystem>(
    `/municipalities/${municipalityId}/systems/${systemId}`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    }
  );
}

export async function deleteSystem(
  municipalityId: string,
  systemId: string
): Promise<void> {
  await fetchJson<void>(`/municipalities/${municipalityId}/systems/${systemId}`, {
    method: "DELETE",
  });
}

// ─── Chat ─────────────────────────────────────────────────────────────────────

export async function sendMessage(
  municipalityId: string,
  message: string,
  sessionId?: string,
  language?: string
): Promise<ChatResponse> {
  return fetchJson<ChatResponse>(`/municipalities/${municipalityId}/chat`, {
    method: "POST",
    body: JSON.stringify({
      message,
      session_id: sessionId,
      language: language ?? "fi",
    }),
  });
}

// ─── Complaints ───────────────────────────────────────────────────────────────

export async function fileComplaint(
  municipalityId: string,
  complaint: ComplaintCreate
): Promise<ComplaintResponse> {
  return fetchJson<ComplaintResponse>(
    `/municipalities/${municipalityId}/complaints`,
    {
      method: "POST",
      body: JSON.stringify(complaint),
    }
  );
}

export async function getComplaintStatus(
  referenceCode: string
): Promise<ComplaintStatusResponse> {
  return fetchJson<ComplaintStatusResponse>(
    `/complaints/${referenceCode}/status`
  );
}

export async function getComplaints(apiKey: string): Promise<ComplaintStatusResponse[]> {
  return fetchJson<ComplaintStatusResponse[]>("/admin/complaints", { apiKey });
}

export async function updateComplaintStatus(
  referenceCode: string,
  status: ComplaintStatus,
  resolution?: string,
  apiKey?: string
): Promise<ComplaintStatusResponse> {
  return fetchJson<ComplaintStatusResponse>(
    `/complaints/${referenceCode}/status`,
    {
      method: "PUT",
      body: JSON.stringify({ status, resolution }),
      apiKey,
    }
  );
}

// ─── FRIA ─────────────────────────────────────────────────────────────────────

export async function createFRIA(
  municipalityId: string,
  systemId: string,
  data: Partial<FRIAAssessment>
): Promise<FRIAAssessment> {
  return fetchJson<FRIAAssessment>(
    `/municipalities/${municipalityId}/systems/${systemId}/fria`,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export async function updateFRIA(
  municipalityId: string,
  systemId: string,
  data: Partial<FRIAAssessment>
): Promise<FRIAAssessment> {
  return fetchJson<FRIAAssessment>(
    `/municipalities/${municipalityId}/systems/${systemId}/fria`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    }
  );
}

// ─── Admin ────────────────────────────────────────────────────────────────────

export async function getStats(apiKey: string): Promise<Stats> {
  return fetchJson<Stats>("/admin/stats", { apiKey });
}

export async function seedData(apiKey: string): Promise<{ message: string }> {
  return fetchJson<{ message: string }>("/admin/seed", {
    method: "POST",
    apiKey,
  });
}

export async function exportRegistry(
  apiKey: string
): Promise<{ url: string }> {
  return fetchJson<{ url: string }>("/admin/export", { apiKey });
}

export async function exportSystemsCSV(apiKey: string): Promise<Blob> {
  const response = await fetch(`${API_BASE}/admin/export/systems.csv`, {
    headers: { "X-API-Key": apiKey },
  });
  return response.blob();
}

export async function exportComplaintsCSV(apiKey: string): Promise<Blob> {
  const response = await fetch(`${API_BASE}/admin/export/complaints.csv`, {
    headers: { "X-API-Key": apiKey },
  });
  return response.blob();
}

// ─── Users ────────────────────────────────────────────────────────────────────

export async function getUsers(apiKey: string): Promise<AdminUser[]> {
  return fetchJson<AdminUser[]>("/admin/users", { apiKey });
}

export async function createUser(
  apiKey: string,
  data: { email: string; name: string; role: "admin" | "user"; password: string }
): Promise<AdminUser> {
  return fetchJson<AdminUser>("/admin/users", {
    method: "POST",
    body: JSON.stringify(data),
    apiKey,
  });
}

export async function deactivateUser(apiKey: string, userId: string): Promise<void> {
  await fetchJson<void>(`/admin/users/${userId}/deactivate`, {
    method: "POST",
    apiKey,
  });
}

// ─── Analytics ────────────────────────────────────────────────────────────────

export async function getDashboardStats(apiKey: string): Promise<Stats> {
  return getStats(apiKey);
}

export async function getAuditLog(
  apiKey: string,
  params?: { action?: string; user?: string; from?: string; to?: string; page?: number }
): Promise<{ entries: AuditLogEntry[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.action) query.set("action", params.action);
  if (params?.user) query.set("user", params.user);
  if (params?.from) query.set("from", params.from);
  if (params?.to) query.set("to", params.to);
  if (params?.page) query.set("page", String(params.page));
  const qs = query.toString();
  return fetchJson<{ entries: AuditLogEntry[]; total: number }>(
    `/admin/audit-log${qs ? `?${qs}` : ""}`,
    { apiKey }
  );
}
