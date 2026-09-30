"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowsClockwise,
  CaretDown,
  CheckCircle,
  CircleNotch,
  FileText,
  Globe,
  Image,
  List,
  PenNib,
  Scan,
  Translate,
  TreeStructure,
  WarningCircle,
  XCircle,
} from "@phosphor-icons/react";
import type { TriageResponse } from "@/services/api";
import type { Document } from "@/types";
import {
  docTypeLabel,
  hwBucket,
  isOrientedCorrectly,
  languageName,
  ocrRecommendation,
  pct,
  qualityBucket,
} from "@/components/triage/triageLabels";

/* ============================================================
   Normalized triage model — the tree renders dynamically from
   the triage API response. No hardcoded step components.
   ============================================================ */

type NodeStatus = "pending" | "processing" | "completed" | "warning" | "failed";

type TriageOption = {
  id: string;
  label: string;
  sub?: string;
  icon: typeof FileText;
  /** 0..1 where known; null when the backend reports no value */
  confidence: number | null;
  confidenceLabel: string;
  selected: boolean;
  explanation: string;
};

type TriageStep = {
  id: string;
  index: number;
  title: string;
  question: string;
  icon: typeof FileText;
  status: NodeStatus;
  selectedOption: string;
  confidence: number | null;
  options: TriageOption[];
  explanation: string;
};

function residualLabel(residual: number): string {
  if (residual <= 0.005) return "–";
  return `<${Math.max(1, Math.round(residual * 100))}%`;
}

function buildSteps(triage: TriageResponse): { steps: TriageStep[]; recommendation: { title: string; detail: string } } {
  const typeConf = triage.document_type_confidence;
  const langConf = triage.language_confidence;
  const p = triage.handwriting_probability;
  const hw = hwBucket(p);
  const hwConf = hw === "Mostly Printed" ? 1 - p : p;
  const q = triage.quality_score;
  const qb = qualityBucket(q);
  const oriented = isOrientedCorrectly(triage.orientation);
  const lang = languageName(triage.language);

  const steps: TriageStep[] = [
    {
      id: "type",
      index: 1,
      title: "Document Type",
      question: "What type of land record is this?",
      icon: FileText,
      status: "completed",
      selectedOption: docTypeLabel(triage.document_type),
      confidence: typeConf,
      explanation: triage.document_type_reason || "Top classification result.",
      options: [
        {
          id: "type-winner",
          label: docTypeLabel(triage.document_type),
          icon: FileText,
          confidence: typeConf,
          confidenceLabel: pct(typeConf),
          selected: true,
          explanation: triage.document_type_reason || "Top classification result.",
        },
        {
          id: "type-other",
          label: "Other types",
          icon: FileText,
          confidence: null,
          confidenceLabel: residualLabel(1 - typeConf),
          selected: false,
          explanation: "Remaining probability shared by all other document types.",
        },
      ],
    },
    {
      id: "language",
      index: 2,
      title: "Language",
      question: "Which language(s) are present?",
      icon: Translate,
      status: "completed",
      selectedOption: lang,
      confidence: langConf,
      explanation:
        triage.language === "en"
          ? "Latin script detected."
          : `Detected ${triage.script || "regional"} script.`,
      options: [
        {
          id: "lang-winner",
          label: lang,
          sub: triage.script || undefined,
          icon: Translate,
          confidence: langConf,
          confidenceLabel: pct(langConf),
          selected: true,
          explanation:
            triage.language === "en"
              ? "Latin script detected."
              : `Detected ${triage.script || "regional"} script.`,
        },
        {
          id: "lang-other",
          label: "Other languages",
          icon: Globe,
          confidence: null,
          confidenceLabel: residualLabel(1 - langConf),
          selected: false,
          explanation: "Remaining probability shared by all other languages.",
        },
      ],
    },
    {
      id: "writing",
      index: 3,
      title: "Writing Type",
      question: "Is the document printed or handwritten?",
      icon: PenNib,
      status: "completed",
      selectedOption: hw,
      confidence: hwConf,
      explanation: triage.handwriting_reason || `${pct(p)} handwritten content.`,
      options: (["Mostly Printed", "Mixed", "Mostly Handwritten"] as const).map((b) => {
        const selected = hw === b;
        return {
          id: `hw-${b}`,
          label: b,
          icon: PenNib,
          confidence: selected ? (b === "Mostly Printed" ? 1 - p : p) : null,
          confidenceLabel: selected ? pct(b === "Mostly Printed" ? 1 - p : p) : "–",
          selected,
          explanation: selected
            ? triage.handwriting_reason || `${pct(p)} handwritten content.`
            : "Not observed in this document.",
        };
      }),
    },
    {
      id: "quality",
      index: 4,
      title: "Image Quality",
      question: "Is the scan readable?",
      icon: Image,
      status: qb === "Good" ? "completed" : "warning",
      selectedOption: qb,
      confidence: q,
      explanation: triage.quality_reason || "Measured from the scanned image.",
      options: (["Good", "Average", "Poor"] as const).map((b) => ({
        id: `q-${b}`,
        label: b,
        icon: b === "Good" ? Image : b === "Average" ? WarningCircle : XCircle,
        confidence: qb === b ? q : null,
        confidenceLabel: qb === b ? pct(q) : "–",
        selected: qb === b,
        explanation:
          qb === b
            ? triage.quality_reason || "Measured from the scanned image."
            : "Not observed in this document.",
      })),
    },
    {
      id: "orientation",
      index: 5,
      title: "Orientation",
      question: "Is the document correctly oriented?",
      icon: ArrowsClockwise,
      status: oriented ? "completed" : "warning",
      selectedOption: oriented ? "Correct" : "Needs straightening",
      confidence: triage.orientation_confidence,
      explanation: oriented
        ? triage.orientation_reason || "No significant rotation detected."
        : triage.orientation_reason || "Rotation detected — deskew before OCR.",
      options: [
        {
          id: "o-correct",
          label: "Correct",
          sub: oriented ? `${triage.orientation}°` : undefined,
          icon: ArrowsClockwise,
          confidence: oriented ? triage.orientation_confidence : null,
          confidenceLabel: oriented ? pct(triage.orientation_confidence) : "–",
          selected: oriented,
          explanation: oriented
            ? triage.orientation_reason || "No significant rotation detected."
            : "Not observed in this document.",
        },
        {
          id: "o-rotated",
          label: "Rotated",
          sub: !oriented ? `${triage.orientation}°` : undefined,
          icon: ArrowsClockwise,
          confidence: !oriented ? triage.orientation_confidence : null,
          confidenceLabel: !oriented ? pct(triage.orientation_confidence) : "–",
          selected: !oriented,
          explanation: !oriented
            ? triage.orientation_reason || "Rotation detected — deskew before OCR."
            : "Not observed in this document.",
        },
      ],
    },
  ];

  return {
    steps,
    recommendation: ocrRecommendation(triage.recommended_ocr, lang, triage.script),
  };
}

/** Skeleton steps while triage is processing: step 1 active, rest pending. */
function buildPendingSteps(): TriageStep[] {
  const meta = [
    { id: "type", title: "Document Type", question: "What type of land record is this?", icon: FileText },
    { id: "language", title: "Language", question: "Which language(s) are present?", icon: Translate },
    { id: "writing", title: "Writing Type", question: "Is the document printed or handwritten?", icon: PenNib },
    { id: "quality", title: "Image Quality", question: "Is the scan readable?", icon: Image },
    { id: "orientation", title: "Orientation", question: "Is the document correctly oriented?", icon: ArrowsClockwise },
  ];
  return meta.map((m, i) => ({
    ...m,
    index: i + 1,
    status: (i === 0 ? "processing" : "pending") as NodeStatus,
    selectedOption: "",
    confidence: null,
    explanation: "",
    options: [],
  }));
}

function formatBytes(n: number): string {
  if (!Number.isFinite(n) || n < 0) return "–";
  if (n < 1024) return `${n} B`;
  const units = ["KB", "MB", "GB"];
  let v = n / 1024;
  let u = 0;
  while (v >= 1024 && u < units.length - 1) {
    v /= 1024;
    u += 1;
  }
  return `${v.toFixed(1)} ${units[u]}`;
}

/* ============================================================
   TreeConnector — a vertical branch segment.
   tone: muted (pending) | active (processing) | done (completed) | warn
   flow:  "loop"   — pulse travels continuously (current work)
          "once"   — single travelling pulse, then rests in done color
          "none"   — static line
   ============================================================ */

function FlowIndicator({ tone, mode, delayMs }: { tone: "active" | "done"; mode: "once" | "loop"; delayMs: number }) {
  return (
    <span
      aria-hidden
      className="triage-flow-dot"
      style={{
        backgroundColor: tone === "active" ? "#38bdf8" : "#10b981",
        animationDelay: `${delayMs}ms`,
        animationIterationCount: mode === "loop" ? "infinite" : 1,
      }}
    />
  );
}

function TreeConnector({
  tone,
  heightClass = "h-6",
  flow = "none",
  flowDelayMs = 0,
  endDot = true,
}: {
  tone: "muted" | "active" | "done" | "warn";
  heightClass?: string;
  flow?: "none" | "once" | "loop";
  flowDelayMs?: number;
  endDot?: boolean;
}) {
  const line =
    tone === "done"
      ? "bg-emerald-500"
      : tone === "active"
        ? "bg-sky-400"
        : tone === "warn"
          ? "bg-amber-500"
          : "bg-slate-300";
  const dot =
    tone === "done"
      ? "bg-emerald-600"
      : tone === "active"
        ? "bg-sky-500"
        : tone === "warn"
          ? "bg-amber-500"
          : "bg-slate-300";
  return (
    <div aria-hidden className={`relative w-1 ${heightClass} ${line}`}>
      {flow !== "none" && (
        <FlowIndicator tone={tone === "active" ? "active" : "done"} mode={flow} delayMs={flowDelayMs} />
      )}
      {endDot && (
        <span className={`absolute -bottom-1 left-1/2 h-2.5 w-2.5 -translate-x-1/2 rounded-full ${dot}`} />
      )}
    </div>
  );
}

/* ============================================================
   TriageRoot — dark navy document node at the top of the tree.
   ============================================================ */

function TriageRoot({ doc, tone }: { doc: Document; tone: "muted" | "active" | "done" }) {
  return (
    <div className="flex flex-col items-center">
      <div className="w-fit max-w-full rounded-xl bg-slate-900 px-5 py-3 text-center shadow-sm">
        <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-400">Document</p>
        <p className="mt-1 flex max-w-72 items-center justify-center gap-1.5 truncate text-sm font-semibold text-white" title={doc.original_filename}>
          <FileText size={15} weight="regular" aria-hidden className="shrink-0 text-slate-300" />
          <span className="truncate">{doc.original_filename}</span>
        </p>
        <p className="mt-0.5 text-[11px] tabular-nums text-slate-400">
          {formatBytes(doc.file_size)} · {doc.file_type}
        </p>
      </div>
    </div>
  );
}

/* ============================================================
   TriageOption — one compact result node.
   ============================================================ */

function TriageOption({
  option,
  status,
  open,
  onToggle,
}: {
  option: TriageOption;
  status: NodeStatus;
  open: boolean;
  onToggle: () => void;
}) {
  const Icon = option.icon;
  const warn = status === "warning";

  if (!option.selected) {
    return (
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-label={`${option.label}, ${option.confidenceLabel}, ruled out. Activate for details.`}
        className={`block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-left transition hover:border-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 ${
          open ? "border-slate-400 ring-1 ring-slate-300" : ""
        }`}
      >
        <span className="flex items-center gap-2">
          <Icon size={16} weight="regular" aria-hidden className="shrink-0 text-slate-400" />
          <span className="min-w-0 flex-1 truncate text-[13px] font-medium text-slate-500">{option.label}</span>
          <span className="shrink-0 text-[12px] tabular-nums text-slate-400">{option.confidenceLabel}</span>
        </span>
        {option.sub && <span className="mt-0.5 block pl-6 text-[11px] text-slate-400">{option.sub}</span>}
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-expanded={open}
      aria-label={`${option.label}, ${option.confidenceLabel}, selected. Activate for details.`}
      className={`block w-full rounded-lg border bg-white px-3 py-2 text-left shadow-sm transition hover:shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 ${
        warn ? "border-amber-500 bg-amber-50/40" : "border-emerald-600 bg-emerald-50/40"
      } ${open ? (warn ? "ring-1 ring-amber-500" : "ring-1 ring-emerald-600") : ""}`}
    >
      <span className="flex items-center gap-2">
        {warn ? (
          <WarningCircle size={17} weight="bold" aria-hidden className="shrink-0 text-amber-600" />
        ) : (
          <CheckCircle size={17} weight="bold" aria-hidden className="shrink-0 text-emerald-600" />
        )}
        <span className="min-w-0 flex-1 truncate text-[13px] font-semibold text-slate-900">{option.label}</span>
        <span className={`shrink-0 text-[13px] font-bold tabular-nums ${warn ? "text-amber-700" : "text-emerald-700"}`}>
          {option.confidenceLabel}
        </span>
      </span>
      {option.sub && <span className="mt-0.5 block pl-6 text-[11px] text-slate-500">{option.sub}</span>}
    </button>
  );
}

/* ============================================================
   TriageStep — one decision level: gutter label + branch rails.
   Desktop: horizontal branch rail with drops into each option.
   Mobile: vertical chain, alternatives behind a toggle.
   ============================================================ */

function TriageStep({
  step,
  flow,
  flowBaseDelayMs,
  openId,
  onToggle,
}: {
  step: TriageStep;
  flow: "none" | "once" | "loop";
  flowBaseDelayMs: number;
  openId: string | null;
  onToggle: (id: string) => void;
}) {
  const [showOthers, setShowOthers] = useState(false);
  const StepIcon = step.icon;
  const n = Math.max(step.options.length, 1);
  const railInset = `${50 / n}%`;
  const processing = step.status === "processing";
  const pending = step.status === "pending";
  const warn = step.status === "warning";
  const others = step.options.filter((o) => !o.selected);
  const winner = step.options.find((o) => o.selected);
  const openOption = step.options.find((o) => o.id === openId) ?? null;

  const numberBadge =
    processing || pending
      ? "border-slate-300 bg-white text-slate-400"
      : warn
        ? "border-amber-500 bg-amber-500 text-white"
        : "border-emerald-600 bg-emerald-600 text-white";

  return (
    <div className="flex items-start gap-3">
      {/* Narrow left column: sequence number + step label */}
      <div className="w-36 shrink-0 pt-7 sm:w-44">
        <div className="flex items-center gap-2">
          <span
            aria-hidden
            className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold tabular-nums ${numberBadge}`}
          >
            {step.index}
          </span>
          <StepIcon
            size={16}
            weight={processing || pending ? "regular" : "bold"}
            aria-hidden
            className={processing ? "text-sky-600" : pending ? "text-slate-300" : warn ? "text-amber-600" : "text-slate-700"}
          />
        </div>
        <p className={`mt-1.5 text-[13px] font-semibold ${pending ? "text-slate-400" : "text-slate-900"}`}>
          {step.title}
        </p>
        <p className="mt-0.5 hidden text-[12px] leading-snug text-slate-500 sm:block">{step.question}</p>
        {processing && (
          <p className="mt-1 flex items-center gap-1 text-[12px] font-medium text-sky-700">
            <CircleNotch size={13} weight="bold" aria-hidden className="animate-spin" />
            Checking…
          </p>
        )}
      </div>

      {/* Tree area */}
      <div className="min-w-0 flex-1">
        {processing || pending ? (
          <div className="mt-7 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 py-2.5 text-[13px] text-slate-400">
            {processing ? "Analyzing this step…" : "Waiting for the previous step…"}
          </div>
        ) : (
          <>
            {/* Desktop branch rail */}
            <div className="relative hidden sm:block" aria-hidden={false}>
              <div className="relative">
                <div className="absolute left-0 right-0 top-0 h-0.5 rounded-full bg-slate-300" style={{ left: railInset, right: railInset }} />
                <div
                  className="grid items-start gap-3"
                  style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}
                >
                  {step.options.map((o) => (
                    <div key={o.id} className="relative flex flex-col items-center">
                      {/* junction dot on the rail */}
                      <span
                        className={`absolute -top-1 left-1/2 h-2 w-2 -translate-x-1/2 rounded-full ${
                          o.selected ? (warn ? "bg-amber-500" : "bg-emerald-600") : "bg-slate-300"
                        }`}
                      />
                      {/* drop line + arrow head into the option */}
                      <div className={`h-3.5 w-0.5 ${o.selected ? (warn ? "bg-amber-500" : "bg-emerald-500") : "bg-slate-300"}`} />
                      <div
                        className="h-0 w-0 border-x-[6px] border-t-[7px] border-x-transparent"
                        style={{ borderTopColor: o.selected ? (warn ? "#f59e0b" : "#10b981") : "#cbd5e1" }}
                      />
                      <div className="mt-1 w-full">
                        <TriageOption option={o} status={step.status} open={openId === o.id} onToggle={() => onToggle(o.id)} />
                      </div>
                      {/* continuing selected path down to the next rail */}
                      {o.selected && (
                        <TreeConnector
                          tone={warn ? "warn" : "done"}
                          heightClass="h-8"
                          flow={flow}
                          flowDelayMs={flowBaseDelayMs}
                        />
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Mobile vertical chain */}
            <div className="sm:hidden">
              {winner && (
                <div className="flex flex-col items-stretch">
                  <TriageOption option={winner} status={step.status} open={openId === winner.id} onToggle={() => onToggle(winner.id)} />
                  <div className="flex justify-center py-0.5">
                    <TreeConnector
                      tone={warn ? "warn" : "done"}
                      heightClass="h-5"
                      flow={flow}
                      flowDelayMs={flowBaseDelayMs}
                      endDot={false}
                    />
                  </div>
                </div>
              )}
              {others.length > 0 && (
                <>
                  <button
                    type="button"
                    onClick={() => setShowOthers((v) => !v)}
                    aria-expanded={showOthers}
                    className="flex w-full items-center justify-center gap-1 rounded-lg border border-dashed border-slate-300 bg-white px-3 py-1.5 text-[12px] font-medium text-slate-500 transition hover:border-slate-400 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500"
                  >
                    {others.length} other {others.length === 1 ? "possibility" : "possibilities"}
                    <CaretDown size={13} weight="bold" aria-hidden className={`transition-transform ${showOthers ? "rotate-180" : ""}`} />
                  </button>
                  {showOthers && (
                    <div className="mt-1.5 space-y-1.5">
                      {others.map((o) => (
                        <TriageOption key={o.id} option={o} status={step.status} open={openId === o.id} onToggle={() => onToggle(o.id)} />
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Inline details for the tapped option */}
            {openOption && (
              <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[12px] leading-relaxed text-slate-600">
                <span className="font-semibold text-slate-800">{openOption.label}: </span>
                {openOption.explanation}
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/* ============================================================
   TriageRecommendation — the end of the tree.
   ============================================================ */

function TriageRecommendation({
  title,
  detail,
  confidence,
  onContinue,
}: {
  title: string;
  detail: string;
  confidence: string;
  onContinue?: () => void;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm" aria-live="polite">
      <div className="flex flex-wrap items-start gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-white">
          <CheckCircle size={19} weight="bold" aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">Recommended OCR</p>
          <p className="mt-0.5 text-[15px] font-semibold text-slate-900">{title}</p>
          <p className="mt-0.5 text-[13px] leading-relaxed text-slate-600">{detail}</p>
        </div>
        <div className="shrink-0 rounded-lg bg-slate-50 px-3 py-2 text-center ring-1 ring-slate-200">
          <p className="text-[11px] font-medium text-slate-500">Confidence</p>
          <p className="text-lg font-bold tabular-nums text-emerald-700">{confidence}</p>
        </div>
      </div>
      {onContinue && (
        <div className="mt-3 flex justify-end border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={onContinue}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 focus-visible:ring-offset-2"
          >
            Continue to OCR
            <ArrowRight size={15} weight="bold" aria-hidden />
          </button>
        </div>
      )}
    </div>
  );
}

/* ============================================================
   DocumentTriageTree (exported as TriageTree for compatibility)
   ============================================================ */

export function DocumentTriageTree({
  doc,
  triage,
  running,
  onRunTriage,
  onContinue,
}: {
  doc: Document;
  triage: TriageResponse | null;
  running: boolean;
  onRunTriage: () => void;
  onContinue?: () => void;
}) {
  const [view, setView] = useState<"tree" | "list">("tree");
  const [openId, setOpenId] = useState<string | null>(null);
  /** One-shot cascade: pulses travel down the selected path once, then rest. */
  const [cascade, setCascade] = useState(false);
  const cascadeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const seenDoc = useRef<string | null>(null);

  const openDetail = (id: string) => setOpenId((prev) => (prev === id ? null : id));

  useEffect(() => {
    if (triage && seenDoc.current !== triage.document_id) {
      seenDoc.current = triage.document_id;
      setCascade(true);
      if (cascadeTimer.current) clearTimeout(cascadeTimer.current);
      cascadeTimer.current = setTimeout(() => setCascade(false), 4200);
    }
    return () => {
      if (cascadeTimer.current) clearTimeout(cascadeTimer.current);
    };
  }, [triage]);

  const processingMode = running && !triage;
  const steps = triage ? buildSteps(triage).steps : buildPendingSteps();
  const recommendation = triage ? buildSteps(triage).recommendation : null;
  const flow: "none" | "once" | "loop" = processingMode ? "loop" : cascade ? "once" : "none";
  const rootTone: "muted" | "active" | "done" = processingMode ? "active" : triage ? "done" : "muted";

  const confidences = steps.map((s) => s.confidence).filter((c): c is number => typeof c === "number");
  const overallConfidence =
    confidences.length > 0 ? pct(confidences.reduce((a, b) => a + b, 0) / confidences.length) : "–";

  return (
    <section aria-label="Document triage" className="rounded-xl border border-slate-200 bg-white p-5">
      <style>{`@keyframes triage-flow{0%{top:-4px;opacity:0}18%{opacity:1}78%{opacity:1}100%{top:calc(100% - 4px);opacity:0}}.triage-flow-dot{position:absolute;left:50%;top:-4px;width:9px;height:9px;margin-left:-4.5px;border-radius:9999px;animation-name:triage-flow;animation-duration:1.1s;animation-timing-function:ease-in-out;animation-fill-mode:both}@media (prefers-reduced-motion:reduce){.triage-flow-dot{animation:none;display:none}}`}</style>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-[15px] font-semibold text-slate-900">
            <TreeStructure size={18} weight="regular" aria-hidden className="text-slate-500" />
            Document Triage
          </h2>
          <p className="mt-0.5 text-[13px] text-slate-500">
            Follow the highlighted path from the document to the recommended OCR method.
          </p>
        </div>
        <div role="group" aria-label="View" className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
          {(
            [
              { id: "tree", label: "Tree", icon: TreeStructure },
              { id: "list", label: "List", icon: List },
            ] as const
          ).map((v) => (
            <button
              key={v.id}
              type="button"
              aria-pressed={view === v.id}
              onClick={() => setView(v.id)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[13px] font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 ${
                view === v.id ? "bg-slate-900 text-white" : "text-slate-500 hover:text-slate-900"
              }`}
            >
              <v.icon size={15} weight="regular" aria-hidden />
              {v.label}
            </button>
          ))}
        </div>
      </div>

      {triage && (
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-slate-500" aria-label="Legend">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1 w-5 rounded-full bg-emerald-500" />
            Selected path
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1 w-5 rounded-full bg-slate-300" />
            Ruled out
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-sky-500" />
            Processing
          </span>
        </div>
      )}

      {processingMode || !triage ? (
        processingMode ? (
          <div className="mt-5">
            <TriageRoot doc={doc} tone={rootTone} />
            <div className="flex justify-center">
              <TreeConnector tone="active" heightClass="h-6" flow="loop" flowDelayMs={0} />
            </div>
            <div className="mt-2 space-y-5" role="status" aria-label="Triage in progress">
              {steps.map((s) => (
                <TriageStep key={s.id} step={s} flow="none" flowBaseDelayMs={0} openId={null} onToggle={() => {}} />
              ))}
            </div>
          </div>
        ) : (
          <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
            <TreeStructure size={26} weight="light" aria-hidden className="mx-auto text-slate-300" />
            <p className="mt-2 text-sm font-medium text-slate-900">No triage results yet</p>
            <p className="mx-auto mt-1 max-w-sm text-[13px] text-slate-500">
              Run triage to check document type, language, writing type, quality and orientation.
            </p>
            <button
              type="button"
              onClick={onRunTriage}
              className="mt-4 rounded-lg bg-slate-900 px-5 py-2 text-sm font-medium text-white transition hover:bg-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 focus-visible:ring-offset-2"
            >
              Run triage
            </button>
          </div>
        )
      ) : view === "list" ? (
        <ListView triage={triage} openId={openId} onToggle={openDetail} />
      ) : (
        <div className="mt-5">
          <TriageRoot doc={doc} tone={rootTone} />
          <div className="flex justify-center">
            <TreeConnector tone="done" heightClass="h-6" flow={flow} flowDelayMs={0} />
          </div>
          <div className="mt-1 space-y-6">
            {steps.map((s, i) => (
              <TriageStep
                key={s.id}
                step={s}
                flow={flow}
                flowBaseDelayMs={(i + 1) * 450}
                openId={openId}
                onToggle={openDetail}
              />
            ))}
          </div>
          {recommendation && (
            <div className="mt-1">
              <TriageRecommendation
                title={recommendation.title}
                detail={recommendation.detail}
                confidence={overallConfidence}
                onContinue={onContinue}
              />
            </div>
          )}
          <p className="mt-3 text-[11px] tabular-nums text-slate-400">
            Checked in {triage.elapsed_seconds}s · tap any option for details.
          </p>
        </div>
      )}

      {triage && running && (
        <p className="mt-3 flex items-center gap-1.5 text-[12px] font-medium text-sky-700" role="status">
          <CircleNotch size={13} weight="bold" aria-hidden className="animate-spin" />
          Re-checking document…
        </p>
      )}
    </section>
  );
}

/** Compatibility alias — the document page imports { TriageTree }. */
export const TriageTree = DocumentTriageTree;

function ListView({
  triage,
  openId,
  onToggle,
}: {
  triage: TriageResponse;
  openId: string | null;
  onToggle: (id: string) => void;
}) {
  const { steps, recommendation } = buildSteps(triage);
  return (
    <ul className="mt-6 divide-y divide-slate-100 rounded-xl border border-slate-200">
      {steps.map((step) => {
        const selected = step.options.find((o) => o.selected) ?? step.options[0];
        const StepIcon = step.icon;
        const open = openId === `list-${step.id}`;
        const warn = step.status === "warning";
        return (
          <li key={step.id}>
            <button
              type="button"
              onClick={() => onToggle(`list-${step.id}`)}
              aria-expanded={open}
              className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-slate-500"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-50 text-slate-700 ring-1 ring-slate-200">
                <StepIcon size={15} weight="regular" aria-hidden />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-500">
                  {step.index}. {step.title}
                </span>
                <span className="block truncate text-sm font-semibold text-slate-900">
                  {selected.label}
                </span>
              </span>
              {selected.confidenceLabel !== "–" && (
                <span
                  className={`shrink-0 rounded-full px-2 py-0.5 text-[12px] font-semibold tabular-nums ring-1 ${
                    warn ? "bg-amber-50 text-amber-700 ring-amber-200" : "bg-emerald-50 text-emerald-700 ring-emerald-200"
                  }`}
                >
                  {selected.confidenceLabel}
                </span>
              )}
              {warn ? (
                <WarningCircle size={17} weight="regular" aria-hidden className="shrink-0 text-amber-600" />
              ) : (
                <CheckCircle size={17} weight="regular" aria-hidden className="shrink-0 text-emerald-600" />
              )}
            </button>
            {open && (
              <p className="border-t border-slate-100 bg-slate-50 px-4 py-2 text-[12px] text-slate-600">
                {selected.explanation}
              </p>
            )}
          </li>
        );
      })}
      <li className="flex items-center gap-3 bg-slate-50 px-4 py-3">
        {recommendation && (
          <>
            <Scan size={17} weight="regular" aria-hidden className="shrink-0 text-slate-600" />
            <div>
              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">Recommended OCR</p>
              <p className="text-sm font-semibold text-slate-900">{recommendation.title}</p>
            </div>
          </>
        )}
      </li>
    </ul>
  );
}
