"use client";

import type { ExtractionResponse, FieldResult } from "@/types";

const FIELD_LABELS: Record<string, string> = {
  owner_name: "Owner Name",
  survey_number: "Survey Number",
  khata_number: "Khata Number",
  area: "Area",
  village: "Village",
  taluk: "Taluk",
  district: "District",
  state: "State",
  mutation_number: "Mutation Number",
  mutation_date: "Mutation Date",
  land_type: "Land Type",
};

const FIELD_ORDER = [
  "owner_name",
  "survey_number",
  "khata_number",
  "area",
  "village",
  "taluk",
  "district",
  "state",
  "mutation_number",
  "mutation_date",
  "land_type",
];

function confColor(c: number): string {
  if (c >= 0.85) return "bg-emerald-50 text-emerald-700 ring-emerald-200";
  if (c >= 0.6) return "bg-amber-50 text-amber-700 ring-amber-200";
  if (c > 0) return "bg-red-50 text-red-700 ring-red-200";
  return "bg-slate-100 text-slate-500 ring-slate-200";
}

function methodBadge(method: string): string {
  const map: Record<string, string> = {
    regex: "bg-sky-50 text-sky-700 ring-sky-200",
    dictionary: "bg-violet-50 text-violet-700 ring-violet-200",
    rule: "bg-teal-50 text-teal-700 ring-teal-200",
    nlp: "bg-indigo-50 text-indigo-700 ring-indigo-200",
    fallback: "bg-slate-100 text-slate-600 ring-slate-200",
    none: "bg-slate-100 text-slate-400 ring-slate-200",
  };
  return map[method] || "bg-slate-100 text-slate-600 ring-slate-200";
}

export function ExtractionTable({
  extraction,
  ocrText,
}: {
  extraction: ExtractionResponse | null;
  ocrText?: string;
}) {
  if (!extraction) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No extraction yet</p>
        <p className="mt-1 text-xs text-slate-500">Run extraction to get structured fields from fused OCR text. Each field shows confidence.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm font-semibold">Extracted Fields</p>
        <span className={`rounded-full px-2.5 py-1 text-xs font-bold ring-1 ${confColor(extraction.overall_confidence)}`}>
          Overall {(extraction.overall_confidence * 100).toFixed(0)}% · {extraction.ocr_source} · {extraction.language}
        </span>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-3 py-2">Field</th>
              <th className="px-3 py-2">Value</th>
              <th className="px-3 py-2">Conf</th>
              <th className="px-3 py-2">Method</th>
              <th className="px-3 py-2">Source</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {FIELD_ORDER.map((key) => {
              const f: FieldResult | undefined = extraction.fields[key];
              if (!f) return null;
              const hasValue = f.value !== null && f.value !== "" && f.value !== undefined;
              return (
                <tr key={key} className={hasValue ? "bg-white" : "bg-slate-50/50"}>
                  <td className="px-3 py-2 font-medium text-slate-700">{FIELD_LABELS[key] || key}</td>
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
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${confColor(f.confidence)}`}>
                      {(f.confidence * 100).toFixed(0)}%
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    <span className={`rounded-full px-2 py-0.5 text-xs ring-1 ${methodBadge(f.method)}`}>{f.method}</span>
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-slate-500 max-w-[200px] truncate" title={f.source}>
                    {f.source || "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <details className="rounded-xl border border-slate-200 bg-white p-4">
        <summary className="cursor-pointer text-sm font-medium">OCR text → extracted field (inspect)</summary>
        <div className="mt-3 grid gap-4 md:grid-cols-2">
          <div>
            <p className="text-xs font-semibold text-slate-600">OCR text used ({extraction.ocr_source})</p>
            <pre className="mt-1 max-h-64 overflow-auto rounded bg-slate-50 p-3 text-xs leading-relaxed whitespace-pre-wrap">{extraction.ocr_text || "(empty)"}</pre>
            <p className="mt-1 text-xs text-slate-500">Language: {extraction.language} · {extraction.elapsed_seconds}s</p>
          </div>
          <div>
            <p className="text-xs font-semibold text-slate-600">Field mapping</p>
            <ul className="mt-1 space-y-1 text-xs">
              {FIELD_ORDER.map((k) => {
                const f = extraction.fields[k];
                if (!f || !f.value) return null;
                return (
                  <li key={k} className="flex justify-between rounded bg-slate-50 px-2 py-1">
                    <span className="font-medium">{FIELD_LABELS[k]}</span>
                    <span className="font-mono text-slate-600">
                      ← <em>{String(f.source).slice(0, 30)}</em>
                    </span>
                  </li>
                );
              })}
            </ul>
            <p className="mt-2 text-xs text-slate-500">Arrows show which OCR snippet produced each field.</p>
          </div>
        </div>
      </details>

      {ocrText && ocrText !== extraction.ocr_text && (
        <details className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <summary className="cursor-pointer text-sm font-medium text-amber-800">Raw OCR vs extraction input</summary>
          <p className="mt-2 text-xs text-amber-700">Extraction used fused OCR; raw OCR may differ.</p>
        </details>
      )}
    </div>
  );
}
