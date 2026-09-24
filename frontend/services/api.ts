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
  if (!res.ok) throw new Error(`Failed to fetch document ${id}`);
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
