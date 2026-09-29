export type HealthResponse = {
  status: "ok";
  service: "land-record-digitization";
  version: string;
  environment: string;
};

export type LandRecordFields = {
  owner_name?: string;
  survey_number?: string;
  khata_number?: string;
  area?: string;
  village?: string;
  district?: string;
  taluk?: string;
  state?: string;
  mutation_number?: string;
  mutation_date?: string;
  land_type?: string;
  document_type?: string;
  language?: string;
  source_document?: string;
  ocr_confidence?: number;
};

export type DocumentStatus =
  | "UPLOADED"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED"
  | "REVIEW_REQUIRED";

export type Document = {
  id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  storage_path: string;
  uploaded_at: string; // ISO
  status: DocumentStatus;
  created_by: string;
};

export type DocumentListResponse = {
  items: Document[];
  total: number;
};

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

export type FieldResult = {
  value: any;
  confidence: number;
  source: string;
  method: string;
  unit?: string | null;
};

export type ExtractionResponse = {
  document_id: string;
  fields: Record<string, FieldResult>;
  overall_confidence: number;
  ocr_text: string;
  ocr_source: string;
  language: string;
  elapsed_seconds: number;
};

// ---- Stage: Sarvam OCR + Gemini Extraction (spec) ----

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
