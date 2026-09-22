"use client";

import type { TriageResponse, Document } from "@/types";

function Badge({ children, variant = "neutral" }: { children: React.ReactNode; variant?: "ok" | "warn" | "neutral" | "accent" }) {
  const styles = {
    ok: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    warn: "bg-amber-50 text-amber-700 ring-amber-200",
    neutral: "bg-slate-100 text-slate-700 ring-slate-200",
    accent: "bg-sky-50 text-sky-700 ring-sky-200",
  }[variant];
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${styles}`}>{children}</span>;
}

function StepCard({
  title,
  value,
  subtitle,
  confidence,
  reason,
  icon,
}: {
  title: string;
  value: React.ReactNode;
  subtitle?: string;
  confidence?: number;
  reason?: string;
  icon: string;
}) {
  return (
    <div className="relative rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm text-white">{icon}</div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{title}</p>
            <div className="mt-1 text-sm font-semibold text-slate-900">{value}</div>
            {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
          </div>
        </div>
        {confidence !== undefined && (
          <Badge variant={confidence > 0.75 ? "ok" : confidence > 0.5 ? "warn" : "neutral"}>
            {(confidence * 100).toFixed(0)}%
          </Badge>
        )}
      </div>
      {reason && <p className="mt-2 rounded bg-slate-50 px-2 py-1 font-mono text-xs text-slate-500">{reason}</p>}
    </div>
  );
}

export function TriageFlow({ doc, triage }: { doc: Document; triage: TriageResponse | null }) {
  if (!triage) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No triage yet</p>
        <p className="mt-1 text-xs text-slate-500">Run triage to determine language, handwriting, quality and recommended OCR.</p>
      </div>
    );
  }

  const hwLabel = triage.handwriting_probability > 0.6 ? "Handwritten" : triage.handwriting_probability > 0.4 ? "Mixed" : "Printed";
  const qualityLabel = triage.quality_score > 0.75 ? "High" : triage.quality_score > 0.5 ? "Medium" : "Low";
  const recColor = triage.recommended_ocr === "handwritten" ? "warn" : triage.recommended_ocr === "regional" ? "accent" : "ok";

  return (
    <div className="space-y-4">
      {/* Vertical flow */}
      <div className="relative pl-6">
        {/* vertical line */}
        <div className="absolute bottom-6 left-3 top-6 w-0.5 bg-slate-200" />

        <div className="space-y-4">
          {/* Document */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-slate-900 ring-4 ring-white" />
            <StepCard title="Document" value={doc.original_filename} subtitle={`${doc.file_type} · ${(doc.file_size / 1024).toFixed(1)} KB`} icon="📄" />
          </div>

          {/* Triage */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-sky-500 ring-4 ring-white" />
            <div className="rounded-xl border border-sky-200 bg-sky-50 p-4">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-600 text-white">◆</div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-sky-700">Triage</p>
                  <p className="text-sm font-semibold text-sky-900">Analyzed in {triage.elapsed_seconds}s</p>
                </div>
                <Badge variant="accent">{triage.document_type}</Badge>
              </div>
              <p className="mt-2 text-xs text-sky-700">Determines routing before OCR — replaceable detectors.</p>
            </div>
          </div>

          {/* Language */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-violet-500 ring-4 ring-white" />
            <StepCard
              title="Language / Script"
              value={`${triage.language} — ${triage.script}`}
              subtitle={`Confidence ${(triage.language_confidence * 100).toFixed(0)}%`}
              confidence={triage.language_confidence}
              reason={triage.language === "en" ? "Latin fallback / filename hint" : `Detected ${triage.script}`}
              icon="A"
            />
          </div>

          {/* Document Type */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-emerald-500 ring-4 ring-white" />
            <StepCard
              title="Document Type"
              value={triage.document_type}
              confidence={triage.document_type_confidence}
              reason={triage.document_type_reason}
              icon="◧"
            />
          </div>

          {/* Handwriting */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-amber-500 ring-4 ring-white" />
            <StepCard
              title="Handwriting vs Printed"
              value={
                <span className="flex items-center gap-2">
                  {hwLabel}
                  <span className="text-xs font-normal text-slate-500">({(triage.handwriting_probability * 100).toFixed(0)}% handwritten)</span>
                </span>
              }
              confidence={1 - Math.abs(triage.handwriting_probability - 0.5) * 2}
              reason={triage.handwriting_reason}
              icon="✎"
            />
            <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200">
              <div className="h-full bg-amber-500 transition-all" style={{ width: `${triage.handwriting_probability * 100}%` }} />
            </div>
          </div>

          {/* Quality */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-teal-500 ring-4 ring-white" />
            <StepCard
              title="Image Quality"
              value={`${qualityLabel} — ${(triage.quality_score * 100).toFixed(0)}%`}
              confidence={triage.quality_score}
              reason={triage.quality_reason}
              icon="◉"
            />
          </div>

          {/* Orientation */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-indigo-500 ring-4 ring-white" />
            <StepCard
              title="Orientation"
              value={`${triage.orientation}°`}
              confidence={triage.orientation_confidence}
              reason={triage.orientation_reason}
              icon="↻"
            />
          </div>

          {/* Recommended OCR */}
          <div className="relative">
            <div className="absolute -left-6 top-6 h-3 w-3 rounded-full bg-slate-900 ring-4 ring-white" />
            <div className={`rounded-xl border p-4 shadow-sm ${recColor === "warn" ? "border-amber-200 bg-amber-50" : recColor === "accent" ? "border-sky-200 bg-sky-50" : "border-emerald-200 bg-emerald-50"}`}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className={`flex h-8 w-8 items-center justify-center rounded-lg text-white ${recColor === "warn" ? "bg-amber-600" : recColor === "accent" ? "bg-sky-600" : "bg-emerald-600"}`}>
                    →
                  </div>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider opacity-70">Recommended OCR</p>
                    <p className="text-sm font-bold">
                      {triage.recommended_ocr === "handwritten" ? "Handwritten OCR (TrOCR)" : triage.recommended_ocr === "regional" ? "Regional OCR (PaddleOCR)" : "Printed OCR (PaddleOCR)"}
                    </p>
                  </div>
                </div>
                <Badge variant={recColor as any}>{triage.recommended_ocr}</Badge>
              </div>
              <p className="mt-2 text-xs opacity-80">
                {triage.recommended_ocr === "handwritten" && "Handwriting prob >0.6 — route to TrOCR / handwritten model"}
                {triage.recommended_ocr === "regional" && `Regional script ${triage.script} — route to multilingual OCR`}
                {triage.recommended_ocr === "printed" && "Printed Latin — route to fast printed OCR"}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
