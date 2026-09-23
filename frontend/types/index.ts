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
