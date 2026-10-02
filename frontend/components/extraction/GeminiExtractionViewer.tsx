"use client";

import { useMemo, useState } from "react";
import {
  Check,
  Copy,
  DownloadSimple,
  MagnifyingGlass,
  Sparkle,
  WarningCircle,
  CheckCircle,
  Question,
} from "@phosphor-icons/react";
import type { GeminiExtractionResponse, GeminiField } from "@/types";

function docTypeBadge(v: string) {
  if (v === "RTC") return "bg-emerald-50 text-emerald-800 ring-emerald-300";
  if (v === "MUTATION") return "bg-purple-50 text-purple-800 ring-purple-300";
  if (v === "SURVEY_SKETCH") return "bg-sky-50 text-sky-800 ring-sky-300";
  if (v === "SALE_DEED") return "bg-amber-50 text-amber-800 ring-amber-300";
  return "bg-slate-100 text-slate-700 ring-slate-300";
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
  const [filter, setFilter] = useState<"all" | "extracted" | "review" | "missing">("all");
  const [search, setSearch] = useState("");
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [verifiedFields, setVerifiedFields] = useState<Record<string, boolean>>({});

  if (!extraction) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-10 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-purple-50 text-purple-600">
          <Sparkle size={24} weight="bold" />
        </div>
        <p className="mt-3 text-base font-semibold text-slate-800">No Semantic Extraction Yet</p>
        <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-500">
          Run Gemini Semantic Extraction to map recognized OCR text into verified land-record fields
          with verifiable bounding-box provenance and anti-hallucination guarantees.
        </p>
        <p className="mt-3 text-[11px] font-mono text-slate-400">
          Requires Sarvam OCR result first
        </p>
      </div>
    );
  }

  const docType = extraction.document_type;
  const conf = extraction.confidence || ({} as any);

  const fieldsFiltered = useMemo(() => {
    let list = extraction.fields || [];

    if (filter === "extracted") {
      list = list.filter((f) => f.value !== null && f.value !== "");
    } else if (filter === "review") {
      list = list.filter((f) =>
        ["UNCERTAIN", "AMBIGUOUS", "UNREADABLE"].includes(f.status) ||
        (f.value !== null && f.confidence < 0.7)
      );
    } else if (filter === "missing") {
      list = list.filter((f) => f.value === null || f.status === "MISSING");
    }

    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (f) =>
          f.name.toLowerCase().includes(q) ||
          (f.value && String(f.value).toLowerCase().includes(q)) ||
          (f.evidence && f.evidence.toLowerCase().includes(q))
      );
    }

    return list;
  }, [extraction.fields, filter, search]);

  const handleCopy = async (val: string, name: string) => {
    try {
      await navigator.clipboard.writeText(val);
      setCopiedField(name);
      setTimeout(() => setCopiedField(null), 1800);
    } catch {}
  };

  const toggleVerify = (name: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setVerifiedFields((prev) => ({
      ...prev,
      [name]: !prev[name],
    }));
  };

  const handleExportJSON = () => {
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(extraction, null, 2));
    const a = document.createElement("a");
    a.setAttribute("href", dataStr);
    a.setAttribute("download", `land_record_${extraction.document_id || "extracted"}.json`);
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  const extractedCount = extraction.fields.filter((f) => f.value !== null && f.value !== "").length;
  const needsReviewCount = extraction.fields.filter(
    (f) => ["UNCERTAIN", "AMBIGUOUS", "UNREADABLE"].includes(f.status) || (f.value !== null && f.confidence < 0.7)
  ).length;

  return (
    <div className="space-y-4">
      {/* Top Header Card */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span
              className={`rounded-full px-3 py-1 text-xs font-bold ring-1 ${docTypeBadge(
                docType.value
              )}`}
            >
              {docType.value} ({(docType.confidence * 100).toFixed(0)}% match)
            </span>
            {extraction.additional_fields?.find((a) => a.name === "sale_deed_pattern_family")?.value && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-[11px] font-bold text-indigo-700 ring-1 ring-indigo-200">
                Pattern: {String(extraction.additional_fields.find((a) => a.name === "sale_deed_pattern_family")?.value).replace(/_/g, " ")}
              </span>
            )}
            <span className="flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1 text-xs font-medium text-white shadow-sm">
              <Sparkle size={13} weight="fill" className="text-amber-300" />
              System Confidence: {(extraction.system_confidence * 100).toFixed(0)}%
            </span>
            <span className="text-xs text-slate-500">
              {extractedCount}/{extraction.fields.length} extracted · {extraction.elapsed_seconds}s
            </span>
          </div>

          <button
            type="button"
            onClick={handleExportJSON}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <DownloadSimple size={14} weight="bold" />
            Export JSON
          </button>
        </div>

        {/* Confidence Weights Visual Bar */}
        <div className="mt-3.5 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200/60">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-700">Weighted Pipeline Confidence</span>
            <span className="font-mono text-slate-500">
              OCR {(extraction.ocr_confidence * 100).toFixed(0)}% (×0.4) + Gemini{" "}
              {(extraction.gemini_confidence * 100).toFixed(0)}% (×0.6)
            </span>
          </div>
          <div className="mt-2 flex h-2 w-full overflow-hidden rounded-full bg-slate-200">
            <div
              className="bg-emerald-500 transition-all duration-500"
              style={{ width: `${Math.round(extraction.system_confidence * 100)}%` }}
            />
          </div>
        </div>
      </div>

      {/* Warnings Banner if any */}
      {extraction.warnings && extraction.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs">
          <div className="flex items-start gap-2">
            <WarningCircle size={16} weight="bold" className="shrink-0 text-amber-700" />
            <div className="space-y-0.5">
              {extraction.warnings.map((w, i) => (
                <p key={i} className="text-amber-800 font-medium">{w}</p>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Structured Fields Workspace */}
      <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm">
        {/* Table Controls Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 bg-slate-50/70 p-3.5">
          {/* Status Tabs */}
          <div className="flex flex-wrap gap-1">
            <button
              type="button"
              onClick={() => setFilter("all")}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                filter === "all" ? "bg-slate-900 text-white" : "bg-white text-slate-600 hover:bg-slate-100"
              }`}
            >
              All Fields ({extraction.fields.length})
            </button>
            <button
              type="button"
              onClick={() => setFilter("extracted")}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                filter === "extracted"
                  ? "bg-slate-900 text-white"
                  : "bg-white text-slate-600 hover:bg-slate-100"
              }`}
            >
              Extracted ({extractedCount})
            </button>
            {needsReviewCount > 0 && (
              <button
                type="button"
                onClick={() => setFilter("review")}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                  filter === "review"
                    ? "bg-amber-700 text-white"
                    : "bg-amber-50 text-amber-800 ring-1 ring-amber-200 hover:bg-amber-100"
                }`}
              >
                Needs Review ({needsReviewCount})
              </button>
            )}
            <button
              type="button"
              onClick={() => setFilter("missing")}
              className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                filter === "missing"
                  ? "bg-slate-900 text-white"
                  : "bg-white text-slate-600 hover:bg-slate-100"
              }`}
            >
              Missing ({extraction.fields.length - extractedCount})
            </button>
          </div>

          {/* Search Box */}
          <div className="relative min-w-[200px]">
            <MagnifyingGlass
              size={13}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search field or value…"
              className="h-8 w-full rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Fields Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50/80 font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-3.5 py-2.5">Field Name</th>
                <th className="px-3.5 py-2.5">Extracted Value</th>
                <th className="px-3.5 py-2.5 text-center">Confidence</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Document Evidence</th>
                <th className="px-3.5 py-2.5 text-center">Verify</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {fieldsFiltered.map((f) => {
                const hasValue = f.value !== null && f.value !== "" && f.value !== undefined;
                const ci = confIndicator(f.confidence);
                const isVerified = verifiedFields[f.name];
                const isCopied = copiedField === f.name;

                return (
                  <tr
                    key={f.name}
                    onMouseEnter={() =>
                      onFieldHover?.(f.source_block_ids?.length ? f.source_block_ids : null)
                    }
                    onMouseLeave={() => onFieldHover?.(null)}
                    onClick={() => f.source_block_ids?.length && onFieldClick?.(f.source_block_ids)}
                    className={`group cursor-pointer transition ${
                      isVerified
                        ? "bg-emerald-50/40 hover:bg-emerald-50/70"
                        : hasValue
                        ? "hover:bg-purple-50/60"
                        : "bg-slate-50/40 hover:bg-slate-100/60"
                    }`}
                  >
                    {/* Field Name */}
                    <td className="px-3.5 py-3 font-semibold text-slate-800">
                      <span className="capitalize">{f.name.replace(/_/g, " ")}</span>
                      {f.source_block_ids?.length > 0 && (
                        <span className="ml-1.5 font-mono text-[10px] text-purple-600 font-normal">
                          [{f.source_block_ids.join(", ")}]
                        </span>
                      )}
                    </td>

                    {/* Extracted Value with Copy Tool */}
                    <td className="px-3.5 py-3">
                      {hasValue ? (
                        <div className="flex items-center gap-1.5">
                          <span className="font-semibold text-slate-900">
                            {String(f.value)}
                            {f.unit ? ` ${f.unit}` : ""}
                          </span>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleCopy(String(f.value), f.name);
                            }}
                            className="rounded p-1 text-slate-400 opacity-0 transition group-hover:opacity-100 hover:bg-slate-200 hover:text-slate-800"
                            title="Copy value"
                          >
                            {isCopied ? (
                              <Check size={12} className="text-emerald-600" />
                            ) : (
                              <Copy size={12} />
                            )}
                          </button>
                        </div>
                      ) : (
                        <span className="italic text-slate-400">Not detected in OCR</span>
                      )}
                    </td>

                    {/* Confidence Indicator */}
                    <td className="px-3.5 py-3 text-center">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${ci.cls}`}
                      >
                        {ci.label} {(f.confidence * 100).toFixed(0)}%
                      </span>
                    </td>

                    {/* Status Pill */}
                    <td className="px-3.5 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ring-1 ${statusBadge(
                          f.status
                        )}`}
                      >
                        {f.status}
                      </span>
                      {f.page && (
                        <span className="ml-1 text-[10px] text-slate-400">p.{f.page}</span>
                      )}
                    </td>

                    {/* Grounded Evidence */}
                    <td className="max-w-[200px] truncate px-3.5 py-3 font-mono text-[11px] text-slate-600" title={f.evidence || ""}>
                      {f.evidence ? (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5">
                          &ldquo;{f.evidence}&rdquo;
                        </span>
                      ) : (
                        <span className="text-slate-300">—</span>
                      )}
                    </td>

                    {/* User Verification Checkbox */}
                    <td className="px-3.5 py-3 text-center">
                      <button
                        type="button"
                        onClick={(e) => toggleVerify(f.name, e)}
                        className={`rounded-md p-1 transition ${
                          isVerified
                            ? "bg-emerald-600 text-white"
                            : "text-slate-300 hover:bg-slate-200 hover:text-slate-700"
                        }`}
                        title={isVerified ? "Verified by officer" : "Mark as verified"}
                      >
                        <CheckCircle size={16} weight={isVerified ? "fill" : "regular"} />
                      </button>
                    </td>
                  </tr>
                );
              })}

              {fieldsFiltered.length === 0 && (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-xs text-slate-400">
                    No fields match filter &ldquo;{filter}&rdquo;
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Additional Fields Section */}
      {extraction.additional_fields && extraction.additional_fields.length > 0 && (
        <div className="rounded-2xl border border-purple-200 bg-purple-50/60 p-4 shadow-sm">
          <p className="text-xs font-bold text-purple-900">
            Additional Detected Fields (Non-standard Land Record Attributes)
          </p>
          <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
            {extraction.additional_fields.map((f) => (
              <div
                key={f.name}
                className="flex items-center justify-between rounded-xl bg-white px-3 py-2 text-xs shadow-sm ring-1 ring-purple-100"
              >
                <span className="font-semibold text-slate-800 capitalize">
                  {f.name.replace(/_/g, " ")}:
                </span>
                <span className="font-medium text-purple-700">{String(f.value ?? "—")}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
