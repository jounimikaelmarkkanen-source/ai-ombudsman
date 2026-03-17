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
  systemsByRisk: Record<RiskLevel, number>;
  recentComplaints: Array<{
    referenceCode: string;
    type: ComplaintType;
    status: ComplaintStatus;
    municipalityName: string;
    createdAt: string;
  }>;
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

async function fetchJson<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    ...options,
  });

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

// ─── Admin ────────────────────────────────────────────────────────────────────

export async function getStats(apiKey: string): Promise<Stats> {
  return fetchJson<Stats>("/admin/stats", {
    headers: {
      "X-API-Key": apiKey,
    },
  });
}

export async function seedData(apiKey: string): Promise<{ message: string }> {
  return fetchJson<{ message: string }>("/admin/seed", {
    method: "POST",
    headers: {
      "X-API-Key": apiKey,
    },
  });
}

export async function exportRegistry(
  apiKey: string
): Promise<{ url: string }> {
  return fetchJson<{ url: string }>("/admin/export", {
    headers: {
      "X-API-Key": apiKey,
    },
  });
}
