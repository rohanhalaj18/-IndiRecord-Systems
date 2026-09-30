"use client";

import { useState } from "react";
import type { GeminiExtractionResponse } from "@/types";

function docTypeBadge(v: string) {
  if (v === "RTC") return "bg-emerald-50 text-emerald-700 ring-emerald-200";
  if (v === "MUTATION") return "bg-violet-50 text-violet-700 ring-violet-200";
  if (v === "SURVEY_SKETCH") return "bg-sky-50 text-sky-700 ring-sky-200";
  return "bg-slate-100 text-slate-600 ring-slate-200";
}

function statusBadge(s: string) {
  if (s === "EXTRACTED") return "bg-emerald-50 text-emerald-700 ring-emerald-200";
  if (s === "MISSING") return "bg-slate-100 text-slate-500 ring-slate-200";
  if (s === "UNCERTAIN") return "bg-amber-50 text-amber-700 ring-amber-200";
  if (s === "AMBIGUOUS") return "bg-orange-50 text-orange-700 ring-orange-200";
  if (s === "UNREADABLE") return "bg-red-50 text-red-700 ring-red-200";
  return "bg-slate-100 text-slate-600 ring-slate-200";
}

function confIndicator(c: number): { label: string; cls: string } {
  if (c >= 0.85) return { label: "HIGH", cls: "text-emerald-700 bg-emerald-50 ring-emerald-200" };
  if (c >= 0.6) return { label: "MEDIUM", cls: "text-amber-700 bg-amber-50 ring-amber-200" };
  if (c > 0) return { label: "LOW", cls: "text-red-700 bg-red-50 ring-red-200" };
  return { label: "—", cls: "text-slate-500 bg-slate-100 ring-slate-200" };
}

export function GeminiExtractionViewer({
  extraction,
  onFieldHover,
  onFieldClick,
}: {
  extraction: GeminiExtractionResponse | null;
  onFieldHover?: (blockIds: string[] | null) => void;
  onFieldClick?: (blockIds: string[]) => void;
}) {
  const [filter, setFilter] = useState<"all" | "extracted" | "missing">("all");
  if (!extraction) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No Gemini extraction yet</p>
        <p className="mt-1 text-xs text-slate-500">Run Gemini extraction (requires Sarvam OCR first). Gemini will classify document type and map OCR text → semantic fields without hallucination.</p>
        <p className="mt-2 text-xs font-mono text-slate-400">SARVAM OCR → GEMINI → fields + evidence + confidence + source_block_ids</p>
      </div>
    );
  }

  const fieldsFiltered =
    filter === "extracted"
      ? extraction.fields.filter((f) => f.value !== null && f.value !== "")
      : filter === "missing"
        ? extraction.fields.filter((f) => f.value === null)
        : extraction.fields;

  const conf = extraction.confidence || ({} as any);
  const docType = extraction.document_type;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`rounded-full px-2.5 py-1 text-xs font-bold ring-1 ${docTypeBadge(docType.value)}`}>
            {docType.value} {(docType.confidence * 100).toFixed(0)}%
          </span>
          <span className="rounded-full bg-slate-900 px-2.5 py-1 text-xs font-medium text-white">
            system {(extraction.system_confidence * 100).toFixed(0)}% · OCR {(extraction.ocr_confidence * 100).toFixed(0)}% + Gemini {(extraction.gemini_confidence * 100).toFixed(0)}%
          </span>
          <span className="text-xs text-slate-500">{extraction.fields.filter((f) => f.value !== null).length}/{extraction.fields.length} fields · {extraction.elapsed_seconds}s</span>
        </div>
        <div className="flex gap-1">
          {(["all", "extracted", "missing"] as const).map((v) => (
            <button
              key={v}
              onClick={() => setFilter(v)}
              className={`rounded px-2 py-1 text-xs ${filter === v ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
            >
              {v}
            </button>
          ))}
        </div>
      </div>

      {/* Warnings */}
      {extraction.warnings && extraction.warnings.length > 0 && (
        <div className="rounded-lg bg-amber-50 px-3 py-2 ring-1 ring-amber-200">
          {extraction.warnings.map((w, i) => (
            <p key={i} className="text-xs text-amber-800">⚠ {w}</p>
          ))}
        </div>
      )}

      {/* Extraction viewer — spec layout: DOCUMENT IMAGE (left) implied via parent, structured data (right) */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="border-b border-slate-200 bg-slate-50 px-4 py-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-600">LAND RECORD EXTRACTION — Gemini semantic fields</p>
          <p className="text-xs text-slate-500">
            Every field has evidence + page + source_block_ids (→ highlight on document). Never hallucinated.
          </p>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-3 py-2">Field</th>
              <th className="px-3 py-2">Value</th>
              <th className="px-3 py-2">Conf</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Evidence</th>
              <th className="px-3 py-2">Blocks</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {fieldsFiltered.map((f) => {
              const hasValue = f.value !== null && f.value !== "" && f.value !== undefined;
              const ci = confIndicator(f.confidence);
              return (
                <tr
                  key={f.name}
                  onMouseEnter={() => onFieldHover?.(f.source_block_ids?.length ? f.source_block_ids : null)}
                  onMouseLeave={() => onFieldHover?.(null)}
                  onClick={() => f.source_block_ids?.length && onFieldClick?.(f.source_block_ids)}
                  className={`cursor-pointer hover:bg-violet-50/60 ${hasValue ? "bg-white" : "bg-slate-50/50"}`}
                  title={f.source_block_ids?.length ? `Click to highlight blocks ${f.source_block_ids.join(", ")}` : undefined}
                >
                  <td className="px-3 py-2 font-medium text-slate-700">{f.name}</td>
                  <td className="px-3 py-2">
                    {hasValue ? (
                      <span className="font-medium text-slate-900">
                        {String(f.value)}
                        {f.unit ? ` ${f.unit}` : ""}
                      </span>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${ci.cls}`}>
                      {ci.label} {(f.confidence * 100).toFixed(0)}%
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    <span className={`rounded-full px-2 py-0.5 text-xs ring-1 ${statusBadge(f.status)}`}>{f.status}</span>
                    {f.page && <span className="ml-1 text-xs text-slate-400">p{f.page}</span>}
                  </td>
                  <td className="max-w-[180px] truncate px-3 py-2 font-mono text-xs text-slate-500" title={f.evidence || ""}>
                    {f.evidence || "—"}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-violet-600">
                    {f.source_block_ids?.length ? f.source_block_ids.join(", ") : "—"}
                  </td>
                </tr>
              );
            })}
            {fieldsFiltered.length === 0 && (
              <tr>
                <td colSpan={6} className="p-6 text-center text-xs text-slate-400">
                  No fields in this filter
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Additional fields */}
      {extraction.additional_fields && extraction.additional_fields.length > 0 && (
        <div className="rounded-xl border border-violet-200 bg-violet-50 p-4">
          <p className="text-xs font-semibold text-violet-800">Additional fields (not in predefined schema, preserved)</p>
          <ul className="mt-2 space-y-1">
            {extraction.additional_fields.map((f) => (
              <li key={f.name} className="flex justify-between rounded bg-white px-2 py-1 text-xs">
                <span className="font-medium">{f.name}</span>
                <span className="text-slate-600">{String(f.value ?? "—")} {f.evidence ? `← ${f.evidence.slice(0, 40)}` : ""}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Confidence breakdown */}
      <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
        <p className="font-medium">Confidence breakdown (transparent, not calibrated):</p>
        <p className="mt-1 font-mono">
          ocr_confidence={(conf.ocr_confidence ?? extraction.ocr_confidence ?? 0).toFixed(2)} · gemini_confidence={(conf.gemini_confidence ?? extraction.gemini_confidence ?? 0).toFixed(2)} → system_confidence=
          {(conf.system_confidence ?? extraction.system_confidence ?? 0).toFixed(2)} (weighted {conf.weights?.ocr ?? 0.4}·OCR + {conf.weights?.gemini ?? 0.6}·Gemini)
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Label: <code className="rounded bg-white px-1">system_confidence</code>. Later stages will incorporate DB, GIS, cross-document agreement.
        </p>
        <p className="mt-1 text-xs text-slate-500">Providers: ocr={extraction.providers?.ocr} · extraction={extraction.providers?.extraction} ({extraction.providers?.gemini_model})</p>
      </div>
    </div>
  );
}
