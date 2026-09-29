import type { TriageResponse } from "@/services/api";

/** Shared, operator-friendly labels derived from the raw triage response. */

export function docTypeLabel(code: string | null | undefined): string {
  const map: Record<string, string> = {
    SALE_DEED: "Sale Deed",
    MUTATION: "Mutation Record",
    MUTATION_RECORD: "Mutation Record",
    LAND_TAX_RECEIPT: "Land Tax Receipt",
    TAX_RECEIPT: "Land Tax Receipt",
    RTC: "RTC / Pahani",
    PAHANI: "RTC / Pahani",
    SURVEY_SKETCH: "Survey Sketch",
    SURVEY: "Survey Document",
    VILLAGE_MAP: "Village Map",
    OWNERSHIP: "Ownership Record",
    UNKNOWN: "Unknown",
  };
  if (!code) return "Unknown";
  const key = code.toUpperCase();
  if (map[key]) return map[key];
  return code
    .toLowerCase()
    .split(/[_\s]+/)
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : w))
    .join(" ");
}

export function languageName(code: string | null | undefined): string {
  const map: Record<string, string> = {
    en: "English",
    hi: "Hindi",
    kn: "Kannada",
    ta: "Tamil",
    te: "Telugu",
    gu: "Gujarati",
    bn: "Bengali",
    ml: "Malayalam",
    mr: "Marathi",
    pa: "Punjabi",
  };
  if (!code) return "Unknown";
  return map[code.toLowerCase()] || code.toUpperCase();
}

export type QualityBucket = "Good" | "Average" | "Poor";

export function qualityBucket(score: number): QualityBucket {
  if (score >= 0.75) return "Good";
  if (score >= 0.5) return "Average";
  return "Poor";
}

export type HwBucket = "Mostly Printed" | "Mixed" | "Mostly Handwritten";

export function hwBucket(probability: number): HwBucket {
  if (probability > 0.6) return "Mostly Handwritten";
  if (probability > 0.4) return "Mixed";
  return "Mostly Printed";
}

export function isOrientedCorrectly(degrees: number): boolean {
  const normalized = ((degrees % 360) + 360) % 360;
  const deviation = Math.min(normalized, 360 - normalized);
  return deviation <= 5;
}

export function pct(value: number): string {
  if (!Number.isFinite(value)) return "–";
  return `${Math.round(value * 100)}%`;
}

export function ocrRecommendation(
  recommended: string | null | undefined,
  lang: string,
  script: string | null | undefined
): { title: string; detail: string } {
  const langPart =
    lang && lang.toLowerCase() !== "en" ? ` with ${lang} support` : "";
  switch ((recommended || "printed").toLowerCase()) {
    case "handwritten":
      return {
        title: "Handwritten OCR",
        detail: "Best match for handwritten content in this document.",
      };
    case "regional":
      return {
        title: `Regional OCR${langPart}`,
        detail: `Best match for ${script || lang || "regional"} script detected in this document.`,
      };
    default:
      return {
        title: `Printed OCR${langPart}`,
        detail:
          "Best match based on detected document type, language and image quality.",
      };
  }
}

/** Short, plain-language line describing the full triage outcome. */
export function triageSummaryLine(triage: TriageResponse): string {
  const parts = [
    `${docTypeLabel(triage.document_type)} detected`,
    languageName(triage.language),
    hwBucket(triage.handwriting_probability).toLowerCase(),
    `${qualityBucket(triage.quality_score).toLowerCase()} scan quality`,
  ];
  const orientation = isOrientedCorrectly(triage.orientation)
    ? "orientation correct"
    : "needs rotation";
  return `${parts.join(" · ")} · ${orientation}.`;
}
