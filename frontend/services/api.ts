import type { Document, DocumentListResponse } from "@/types";

export type HealthResponse = {
  status: string;
  service: string;
  version: string;
  environment: string;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, {
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    throw new Error(`Health check failed: ${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<HealthResponse>;
}

export async function listDocuments(): Promise<DocumentListResponse> {
  const res = await fetch(`${API_BASE}/api/documents`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to list documents: ${res.status}`);
  return res.json();
}

export async function getDocument(id: string): Promise<Document> {
  const res = await fetch(`${API_BASE}/api/documents/${id}`, { cache: "no-store" });
  if (!res.ok) {
    let detail = `Failed to fetch document ${id}`;
    try {
      const err = await res.json();
      if (err.detail) detail = err.detail;
    } catch {}
    const e = new Error(`${detail} (status ${res.status})`) as Error & { status?: number };
    e.status = res.status;
    throw e;
  }
  return res.json();
}

export async function deleteDocument(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/documents/${id}`, { method: "DELETE" });
  if (!res.ok && res.status !== 204) throw new Error(`Failed to delete ${id}: ${res.status}`);
}

export type VariantScore = { name: string; score: number };
export type PagePreprocessResult = {
  page: number;
  selected_variant: string;
  variants: VariantScore[];
  quality: Record<string, unknown>;
  profile: string;
  logs: string[];
};
export type PreprocessResponse = {
  document_id: string;
  pages_processed: number;
  status: string;
  processed_images: string[];
  original_images: string[];
  debug_images?: string[];
  pages?: PagePreprocessResult[];
  logs: string[];
  errors: string[];
  elapsed_seconds: number;
  profile?: string;
};

export async function preprocessDocument(id: string): Promise<PreprocessResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/preprocess`, {
    method: "POST",
  });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `Preprocess failed: ${res.status}`);
    } catch {
      throw new Error(`Preprocess failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export function getOriginalImageUrl(id: string, page: number = 1): string {
  return `${API_BASE}/api/documents/${id}/image/original/${page}`;
}
export function getProcessedImageUrl(id: string, page: number = 1): string {
  return `${API_BASE}/api/documents/${id}/image/processed/${page}`;
}
export function getFileUrl(id: string): string {
  return `${API_BASE}/api/documents/${id}/file`;
}
export async function listImages(id: string): Promise<{
  processed_images: string[];
  original_images: string[];
  pages_processed?: number;
}> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/images`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to list images: ${res.status}`);
  return res.json();
}

export type TriageResponse = {
  document_id: string;
  document_type: string;
  document_type_confidence: number;
  document_type_reason: string;
  language: string;
  script: string;
  language_confidence: number;
  handwriting_probability: number;
  handwriting_reason: string;
  quality_score: number;
  quality_reason: string;
  orientation: number;
  orientation_confidence: number;
  orientation_reason: string;
  recommended_ocr: string;
  elapsed_seconds: number;
};

export async function triageDocument(id: string): Promise<TriageResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/triage`, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `Triage failed: ${res.status}`);
    } catch {
      throw new Error(`Triage failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export async function getTriage(id: string): Promise<TriageResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/triage`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch triage: ${res.status}`);
  return res.json();
}

export type OcrBox = {
  text: string;
  confidence: number;
  bbox: [number, number, number, number];
  page: number;
  engine: string;
  language: string;
};

export type OcrPageResult = {
  page: number;
  text: string;
  boxes: OcrBox[];
  confidence: number;
  engine: string;
  language: string;
};

export type OcrResponse = {
  document_id: string;
  pages: number;
  engine_used: string;
  language: string;
  script?: string | null;
  recommended_ocr?: string | null;
  results: OcrPageResult[];
  raw_boxes: OcrBox[];
  elapsed_seconds: number;
  fallback_used: boolean;
};

// --- Sarvam OCR (sole provider, stage spec) ---
export type SarvamBlock = {
  block_id: string;
  text: string;
  bbox: [number, number, number, number];
  confidence: number;
  language?: string | null;
  script?: string | null;
};
export type SarvamPage = {
  page_number: number;
  blocks: SarvamBlock[];
  block_count: number;
  page_confidence: number;
};
export type SarvamOcrResponse = {
  document_id: string;
  provider: string;
  raw_response: Record<string, any>;
  pages: SarvamPage[];
  concatenated_text: string;
  all_boxes: Array<{
    block_id: string;
    text: string;
    bbox: [number, number, number, number];
    confidence: number;
    page: number;
    engine?: string;
    language?: string | null;
  }>;
  page_count: number;
  total_blocks: number;
  elapsed_seconds: number;
  timestamp: string;
};

export async function runOcr(id: string, force = false): Promise<SarvamOcrResponse> {
  const params = new URLSearchParams();
  if (force) params.set("force", "true");
  const url = `${API_BASE}/api/documents/${id}/ocr${params.toString() ? `?${params.toString()}` : ""}`;
  const res = await fetch(url, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `OCR failed: ${res.status}`);
    } catch {
      throw new Error(`OCR failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export async function getOcr(id: string): Promise<SarvamOcrResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/ocr`, { cache: "no-store" });
  if (!res.ok) throw new Error(`OCR not found: ${res.status}`);
  return res.json();
}

export async function getOcrRaw(id: string): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/ocr/raw`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Raw OCR not found: ${res.status}`);
  return res.json();
}

// --- Gemini Extraction (stage spec) ---
export type GeminiField = {
  name: string;
  value: any;
  confidence: number;
  status: "EXTRACTED" | "UNCERTAIN" | "UNREADABLE" | "AMBIGUOUS" | "MISSING";
  page: number | null;
  evidence: string | null;
  source_block_ids: string[];
  unit?: string | null;
};
export type GeminiExtractionResponse = {
  document_id: string;
  document_type: { value: "RTC" | "MUTATION" | "SURVEY_SKETCH" | "UNKNOWN"; confidence: number };
  fields: GeminiField[];
  additional_fields: GeminiField[];
  warnings: string[];
  confidence: { ocr_confidence: number; gemini_confidence: number; system_confidence: number; weights: { ocr: number; gemini: number }; label: string; note: string };
  system_confidence: number;
  ocr_confidence: number;
  gemini_confidence: number;
  providers: { ocr: string; extraction: string; gemini_model: string };
  elapsed_seconds: number;
  gemini_elapsed_seconds?: number;
  timestamp: string;
  raw_gemini?: Record<string, any> | null;
};

export type FieldResult = {
  value: any;
  confidence: number;
  source: string;
  method: string;
  unit?: string | null;
};
// Keep legacy type for compat (now superseded by GeminiField)
export type ExtractionResponse = GeminiExtractionResponse;

export async function extractFields(id: string, force = false): Promise<GeminiExtractionResponse> {
  const url = `${API_BASE}/api/documents/${id}/extract${force ? "?force=true" : ""}`;
  const res = await fetch(url, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `Extract failed: ${res.status}`);
    } catch {
      throw new Error(`Extract failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export async function getExtraction(id: string): Promise<GeminiExtractionResponse> {
  let res = await fetch(`${API_BASE}/api/documents/${id}/extraction`, { cache: "no-store" });
  if (!res.ok) {
    // fallback to /extract alias
    res = await fetch(`${API_BASE}/api/documents/${id}/extract`, { cache: "no-store" });
  }
  if (!res.ok) throw new Error(`Extraction not found: ${res.status}`);
  return res.json();
}

// --- Auto Pipeline (preprocess → sarvam → gemini) ---
export type PipelineStageStatus = {
  status: "pending" | "running" | "completed" | "failed";
  elapsed_seconds: number;
  error?: string | null;
  started_at?: string | null;
};
export type PipelinePageStatus = {
  page: number;
  preprocess: PipelineStageStatus;
  ocr: PipelineStageStatus;
  extract: PipelineStageStatus;
  blocks?: number;
};
export type PipelineStatus = {
  document_id: string;
  job_id: string;
  overall_status: "queued" | "running" | "completed" | "failed" | "partial" | "not_started";
  stage: "queued" | "preprocess" | "ocr" | "extract" | "completed" | "failed" | "not_started";
  stages: {
    preprocess: PipelineStageStatus;
    ocr: PipelineStageStatus;
    extract: PipelineStageStatus;
  };
  pages?: PipelinePageStatus[];
  pages_processed?: number;
  created_at: string;
  updated_at: string;
  auto?: boolean;
  error?: string | null;
  elapsed_seconds?: number;
};

export async function runPipeline(id: string, opts: { force?: boolean; profile?: string } = {}): Promise<PipelineStatus> {
  const params = new URLSearchParams();
  if (opts.force) params.set("force", "true");
  if (opts.profile) params.set("profile", opts.profile);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await fetch(`${API_BASE}/api/documents/${id}/pipeline${qs}`, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `Pipeline start failed: ${res.status}`);
    } catch {
      throw new Error(`Pipeline start failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export async function getPipelineStatus(id: string): Promise<PipelineStatus> {
  const res = await fetch(`${API_BASE}/api/documents/${id}/pipeline/status`, { cache: "no-store" });
  if (!res.ok) {
    const text = await res.text();
    let detail = `Pipeline status failed: ${res.status}`;
    try {
      const err = JSON.parse(text);
      if (err.detail) detail = err.detail;
    } catch {
      if (text) detail = `${detail} ${text}`;
    }
    const e = new Error(detail) as Error & { status?: number };
    e.status = res.status;
    throw e;
  }
  return res.json();
}

// Keep fusion types for legacy display (deprecated)
export type FusionBox = {
  text: string;
  confidence: number;
  agreement: number;
  engines: string[];
  status: string;
  bbox: number[];
  page: number;
  language: string;
  raw_texts: Record<string, string>;
  raw_confidences: Record<string, number>;
  disagreement: boolean;
};
export type FusionPage = {
  page: number;
  fused_text: string;
  boxes: FusionBox[];
  confidence: number;
  status: string;
};
export type FusionResponse = {
  document_id: string;
  pages: number;
  language: string;
  raw_results: Record<string, any[]>;
  fused: FusionPage[];
  overall_confidence: number;
  overall_status: string;
  elapsed_seconds?: number;
};
export async function fuseOcr(id: string, force = false, language?: string): Promise<FusionResponse> {
  throw new Error("Fusion deprecated — use Sarvam OCR + Gemini extraction");
}
export async function getFusion(id: string): Promise<FusionResponse> {
  throw new Error("Fusion deprecated — use Sarvam OCR + Gemini extraction");
}

// Upload with progress callback using XHR
export function uploadDocument(
  file: File,
  onProgress?: (percent: number) => void
): Promise<Document> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/documents/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const data = JSON.parse(xhr.responseText) as Document;
          resolve(data);
        } catch (e) {
          reject(new Error("Invalid JSON response"));
        }
      } else {
        try {
          const err = JSON.parse(xhr.responseText);
          reject(new Error(err.detail || `Upload failed: ${xhr.status}`));
        } catch {
          reject(new Error(`Upload failed: ${xhr.status} ${xhr.statusText}`));
        }
      }
    };

    xhr.onerror = () => reject(new Error("Network error during upload"));
    xhr.onabort = () => reject(new Error("Upload aborted"));

    const formData = new FormData();
    formData.append("file", file, file.name);
    xhr.send(formData);
  });
}

export const apiBase = API_BASE;

// ---- GIS / Cadastral (Stage 10: MongoDB GeoJSON 2dsphere, not PostGIS) ----
export type CadastralParcel = {
  parcel_id: string;
  survey_number: string;
  village: string;
  taluk: string;
  district: string;
  owner_name: string;
  area: { value: number; unit: string };
  geometry: { type: string; coordinates: any };
  id?: string;
};

export type ParcelListResponse = {
  items: CadastralParcel[];
  total: number;
  filters: Record<string, any>;
  limit: number;
  offset: number;
};

export async function listParcels(params: {
  village?: string;
  taluk?: string;
  district?: string;
  owner?: string;
  survey_number?: string;
  limit?: number;
  offset?: number;
} = {}): Promise<ParcelListResponse> {
  const qs = new URLSearchParams();
  if (params.village) qs.set("village", params.village);
  if (params.taluk) qs.set("taluk", params.taluk);
  if (params.district) qs.set("district", params.district);
  if (params.owner) qs.set("owner", params.owner);
  if (params.survey_number) qs.set("survey_number", params.survey_number);
  if (params.limit) qs.set("limit", String(params.limit));
  if (params.offset) qs.set("offset", String(params.offset));
  const url = `${API_BASE}/api/parcels${qs.toString() ? `?${qs.toString()}` : ""}`;
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to list parcels: ${res.status}`);
  return res.json();
}

export async function getParcelBySurvey(survey_number: string): Promise<CadastralParcel> {
  const res = await fetch(`${API_BASE}/api/parcels/${encodeURIComponent(survey_number)}`, { cache: "no-store" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `Parcel not found: ${res.status}`);
    } catch {
      throw new Error(`Parcel not found: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export type GISValidateRequest = {
  survey_number: string;
  latitude: number;
  longitude: number;
  document_id?: string;
};

export type GISValidateResponse = {
  parcel_found: boolean;
  parcel_id?: string | null;
  survey_number?: string;
  survey_number_match?: boolean | null;
  location_inside_parcel?: boolean | null;
  geometry?: { type: string; coordinates: any } | null;
  validation?: any;
};

export async function validateGisPoint(payload: GISValidateRequest): Promise<GISValidateResponse> {
  const res = await fetch(`${API_BASE}/api/gis/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `GIS validate failed: ${res.status}`);
    } catch {
      throw new Error(`GIS validate failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export type GISDocumentValidation = {
  document_id?: string | null;
  survey_number: { document: string | null; database: string | null; status: string; normalized_document?: string | null; normalized_database?: string | null };
  area: { document: number | null; document_unit?: string | null; document_raw?: string | null; cadastral: number | null; cadastral_unit?: string | null; difference: number | null; difference_percentage: number | null; status: string; tolerance_percent: number };
  owner: { document: string | null; cadastral: string | null; status: string; normalized_document?: string | null; normalized_cadastral?: string | null };
  village: { document: string | null; cadastral: string | null; status: string; taluk?: any; district?: any };
  spatial: { status: string; parcel_found: boolean; location_inside_parcel: boolean | null; parcel_id: string | null; method?: string | null; details?: string | null };
  overall_status: string;
  warnings: string[];
  elapsed_seconds?: number;
  timestamp?: string;
  cadastral_parcel?: CadastralParcel | null;
};

export async function validateDocumentGis(
  document_id: string,
  latitude?: number,
  longitude?: number,
  tolerance?: number
): Promise<GISDocumentValidation> {
  const params = new URLSearchParams();
  if (latitude !== undefined) params.set("latitude", String(latitude));
  if (longitude !== undefined) params.set("longitude", String(longitude));
  if (tolerance !== undefined) params.set("tolerance", String(tolerance));
  const url = `${API_BASE}/api/gis/validate/${document_id}${params.toString() ? `?${params.toString()}` : ""}`;
  const res = await fetch(url, { method: "POST" });
  if (!res.ok) {
    const text = await res.text();
    try {
      const err = JSON.parse(text);
      throw new Error(err.detail || `GIS validation failed: ${res.status}`);
    } catch {
      throw new Error(`GIS validation failed: ${res.status} ${text}`);
    }
  }
  return res.json();
}

export async function findParcelByPoint(latitude: number, longitude: number): Promise<CadastralParcel> {
  const res = await fetch(`${API_BASE}/api/gis/point?latitude=${latitude}&longitude=${longitude}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`No parcel at point: ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------------------
// Human-in-the-Loop (HITL) Review & Verification
// ---------------------------------------------------------------------------

export type HITLFieldAction = {
  field_name: string;
  action: "VERIFIED" | "CORRECTED" | "FLAGGED" | "REJECTED";
  original_value?: any;
  corrected_value?: any;
  comment?: string;
};

export type HITLReviewSubmission = {
  decision: "APPROVED" | "FLAGGED_FOR_REINSPECTION" | "REJECTED" | "IN_PROGRESS";
  reviewer_name: string;
  reviewer_designation?: string;
  review_notes?: string;
  field_actions: HITLFieldAction[];
};

export type HITLReviewResponse = {
  document_id: string;
  status: string;
  reviewer_name?: string | null;
  reviewer_designation?: string | null;
  reviewed_at?: string | null;
  review_notes?: string | null;
  verified_fields: Record<string, { verified: boolean; verified_by?: string; timestamp?: string; comment?: string }>;
  corrected_fields: Record<string, { original: any; corrected: any; corrected_by?: string; timestamp?: string; comment?: string }>;
  flagged_fields: string[];
  audit_trail: Array<{ event: string; timestamp: string; by?: string; field?: string; reason?: string; details?: string; notes?: string; decision?: string }>;
  updated_at?: string;
};

export async function getHitlStatus(documentId: string): Promise<HITLReviewResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${documentId}/hitl`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch HITL review status: ${res.status}`);
  return res.json();
}

export async function submitHitlReview(documentId: string, payload: HITLReviewSubmission): Promise<HITLReviewResponse> {
  const res = await fetch(`${API_BASE}/api/documents/${documentId}/hitl/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Failed to submit HITL review: ${text}`);
  }
  return res.json();
}
