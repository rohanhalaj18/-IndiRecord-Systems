"use client";

import { FileText } from "@phosphor-icons/react";
import type { TriageResponse } from "@/services/api";
import type { Document } from "@/types";
import { formatBytes, formatDate } from "@/components/documents/DocumentList";
import {
  docTypeLabel,
  isOrientedCorrectly,
  languageName,
  pct,
  qualityBucket,
} from "@/components/triage/triageLabels";

function MiniStat({
  label,
  value,
  conf,
}: {
  label: string;
  value: string;
  conf?: string;
}) {
  return (
    <div className="min-w-0 flex-1 rounded-lg border border-[#E2E8F0] bg-white px-3 py-2">
      <p className="truncate text-[11px] font-medium uppercase tracking-wide text-slate-500">
        {label}
      </p>
      <p className="mt-0.5 flex items-baseline justify-between gap-2">
        <span className="truncate text-[13px] font-semibold text-[#0F1B2D]">
          {value}
        </span>
        {conf && (
          <span className="shrink-0 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-[#16A34A] ring-1 ring-emerald-200">
            {conf}
          </span>
        )}
      </p>
    </div>
  );
}

export function DocumentSummaryBar({
  doc,
  triage,
}: {
  doc: Document;
  triage: TriageResponse | null;
}) {
  const idShort = doc.id.length > 18 ? `${doc.id.slice(0, 18)}…` : doc.id;
  return (
    <section
      aria-label="Document summary"
      className="flex flex-col gap-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-sm lg:flex-row lg:items-center"
    >
      <div className="flex min-w-0 items-center gap-3 lg:w-72 lg:shrink-0">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-[#F7F9FC] text-[#0F1B2D] ring-1 ring-[#E2E8F0]">
          <FileText size={22} weight="regular" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-[#0F1B2D]" title={doc.original_filename}>
            {doc.original_filename}
          </p>
          <p className="truncate font-mono text-[11px] text-slate-500" title={doc.id}>
            {idShort}
          </p>
          <p className="text-[11px] text-slate-500">
            {formatBytes(doc.file_size)} · {formatDate(doc.uploaded_at)}
          </p>
        </div>
      </div>
      <div className="grid min-w-0 flex-1 grid-cols-2 gap-2 xl:grid-cols-4">
        <MiniStat
          label="Document Type"
          value={triage ? docTypeLabel(triage.document_type) : "Not checked"}
          conf={triage ? pct(triage.document_type_confidence) : undefined}
        />
        <MiniStat
          label="Language"
          value={triage ? languageName(triage.language) : "Not checked"}
          conf={triage ? pct(triage.language_confidence) : undefined}
        />
        <MiniStat
          label="Image Quality"
          value={triage ? qualityBucket(triage.quality_score) : "Not checked"}
          conf={triage ? pct(triage.quality_score) : undefined}
        />
        <MiniStat
          label="Orientation"
          value={
            triage
              ? isOrientedCorrectly(triage.orientation)
                ? "Correct"
                : "Rotated"
              : "Not checked"
          }
          conf={triage ? pct(triage.orientation_confidence) : undefined}
        />
      </div>
    </section>
  );
}
