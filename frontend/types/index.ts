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
