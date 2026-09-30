"use client";

import type { PipelineStatus } from "@/services/api";

type Props = {
  status: PipelineStatus | null;
  autoRunning: boolean;
  onRunPipeline: (force?: boolean) => void;
  onCancel?: () => void;
};

const STAGES = [
  { key: "preprocess" as const, label: "Preprocess", desc: "Adaptive variants → best" },
  { key: "ocr" as const, label: "Sarvam OCR", desc: "Visible text + bbox" },
  { key: "extract" as const, label: "Gemini Extract", desc: "Fields + confidence" },
];

export function PipelineProgress({ status, autoRunning, onRunPipeline }: Props) {
  const overall = status?.overall_status || "not_started";
  const stage = status?.stage || "not_started";
  const isRunning = overall === "running" || overall === "queued";
  const isCompleted = overall === "completed";
  const isFailed = overall === "failed" || overall === "partial";

  return (
    <div className="mb-6 rounded-xl border border-violet-200 bg-gradient-to-br from-violet-50 to-indigo-50 p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-violet-800">Auto Pipeline — Preheat → OCR → Extract</p>
          <p className="mt-1 text-xs text-violet-700">
            {isRunning
              ? `Running ${stage}…`
              : isCompleted
                ? `Completed in ${status?.elapsed_seconds ?? status?.stages?.extract?.elapsed_seconds ?? "?"}s`
                : isFailed
                  ? `Failed at ${stage}: ${status?.error || status?.stages?.[stage as keyof typeof status.stages]?.error || "check logs"}`
                  : "Idle — will auto-run after upload, or click Run Pipeline"}
          </p>
          {status?.job_id && <p className="mt-1 font-mono text-[11px] text-violet-500">job {status.job_id} · {overall} · {stage}</p>}
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => onRunPipeline(false)}
            disabled={autoRunning || isRunning}
            className="rounded-lg bg-violet-600 px-5 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-60"
          >
            {autoRunning || isRunning ? "Running…" : isCompleted ? "Re-run Pipeline" : "Run Pipeline"}
          </button>
          <button
            onClick={() => onRunPipeline(true)}
            disabled={autoRunning || isRunning}
            className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-60"
          >
            Force
          </button>
        </div>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        {STAGES.map((s) => {
          const st = status?.stages?.[s.key];
          const state = st?.status || "pending";
          const isActive = stage === s.key && isRunning;
          const isDone = state === "completed";
          const isErr = state === "failed";
          return (
            <div
              key={s.key}
              className={`rounded-lg border px-3 py-3 ${isDone ? "border-emerald-200 bg-emerald-50" : isErr ? "border-red-200 bg-red-50" : isActive ? "border-violet-300 bg-white shadow" : "border-slate-200 bg-white"}`}
            >
              <div className="flex items-center gap-2">
                <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${isDone ? "bg-emerald-600 text-white" : isErr ? "bg-red-600 text-white" : isActive ? "bg-violet-600 text-white animate-pulse" : "bg-slate-200 text-slate-600"}`}>
                  {isDone ? "✓" : isErr ? "✕" : isActive ? "●" : "○"}
                </span>
                <span className="text-sm font-semibold text-slate-900">{s.label}</span>
                {st?.elapsed_seconds ? <span className="ml-auto font-mono text-xs text-slate-500">{st.elapsed_seconds}s</span> : null}
              </div>
              <p className="mt-1 text-xs text-slate-500">{s.desc}</p>
              {isActive && <p className="mt-2 text-xs font-medium text-violet-600">Running…</p>}
              {isErr && <p className="mt-2 text-xs text-red-600 break-words">{st?.error}</p>}
            </div>
          );
        })}
      </div>

      {status?.pages && status.pages.length > 0 && (
        <div className="mt-4 overflow-hidden rounded-lg border border-slate-200 bg-white">
          <div className="border-b border-slate-200 bg-slate-50 px-3 py-2">
            <p className="text-xs font-semibold text-slate-700">Per-page tracking — preprocess + OCR streaming, then extract</p>
            <p className="text-[11px] text-slate-500">Each page preprocess → OCR immediately (parallel), while next pages still preprocessing — keeps track on pages</p>
          </div>
          <div className="max-h-[240px] overflow-auto">
            <table className="w-full text-xs">
              <thead className="sticky top-0 bg-slate-50 text-[11px] font-semibold text-slate-600">
                <tr>
                  <th className="px-2 py-1 text-left">Page</th>
                  <th className="px-2 py-1 text-left">Preprocess</th>
                  <th className="px-2 py-1 text-left">OCR</th>
                  <th className="px-2 py-1 text-left">Extract</th>
                  <th className="px-2 py-1 text-right">Blocks</th>
                </tr>
              </thead>
              <tbody>
                {status.pages.map((p) => (
                  <tr key={p.page} className="border-t border-slate-100">
                    <td className="px-2 py-1 font-mono font-medium text-slate-900">{p.page}</td>
                    <td className="px-2 py-1">
                      <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${p.preprocess.status === "completed" ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200" : p.preprocess.status === "failed" ? "bg-red-50 text-red-700 ring-1 ring-red-200" : p.preprocess.status === "running" ? "bg-violet-50 text-violet-700 ring-1 ring-violet-200" : "bg-slate-100 text-slate-600"}`}>
                        {p.preprocess.status} {p.preprocess.elapsed_seconds ? `· ${p.preprocess.elapsed_seconds}s` : ""}
                      </span>
                    </td>
                    <td className="px-2 py-1">
                      <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${p.ocr.status === "completed" ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200" : p.ocr.status === "failed" ? "bg-red-50 text-red-700 ring-1 ring-red-200" : p.ocr.status === "running" ? "bg-amber-50 text-amber-700 ring-1 ring-amber-200" : "bg-slate-100 text-slate-600"}`}>
                        {p.ocr.status} {p.ocr.elapsed_seconds ? `· ${p.ocr.elapsed_seconds}s` : ""}
                      </span>
                    </td>
                    <td className="px-2 py-1">
                      <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${p.extract.status === "completed" ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200" : p.extract.status === "failed" ? "bg-red-50 text-red-700" : p.extract.status === "running" ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200" : "bg-slate-100 text-slate-600"}`}>
                        {p.extract.status} {p.extract.elapsed_seconds ? `· ${p.extract.elapsed_seconds}s` : ""}
                      </span>
                    </td>
                    <td className="px-2 py-1 text-right font-mono text-slate-600">{p.blocks ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <p className="mt-3 text-xs text-violet-600">
        API: <code className="bg-white px-1 ring-1 ring-violet-200">POST /api/documents/{"{id}"}/pipeline</code> → poll{" "}
        <code className="bg-white px-1 ring-1 ring-violet-200">GET /pipeline/status</code> every 3s. Progress persists in <code className="bg-white px-1">pipeline_jobs</code>.
      </p>
    </div>
  );
}
