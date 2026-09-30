"use client";

import type { FusionResponse } from "@/types";

function statusStyle(status: string): string {
  if (status === "HIGH_CONFIDENCE") return "bg-emerald-50 text-emerald-700 ring-emerald-200";
  if (status === "MEDIUM") return "bg-sky-50 text-sky-700 ring-sky-200";
  if (status === "LOW") return "bg-amber-50 text-amber-700 ring-amber-200";
  if (status === "CONFLICT") return "bg-red-50 text-red-700 ring-red-200";
  return "bg-slate-100 text-slate-700 ring-slate-200";
}

export function FusionView({ fusion }: { fusion: FusionResponse | null }) {
  if (!fusion) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No fusion yet</p>
        <p className="mt-1 text-xs text-slate-500">Run fusion to compare PaddleOCR, Tesseract, TrOCR, Regional and see transparent confidence.</p>
      </div>
    );
  }

  const engines = Object.keys(fusion.raw_results || {});

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold">Fusion Result</h3>
          <span className={`rounded-full px-2.5 py-1 text-xs font-bold ring-1 ${statusStyle(fusion.overall_status)}`}>
            {fusion.overall_status} · {(fusion.overall_confidence * 100).toFixed(0)}%
          </span>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {fusion.pages} page(s) · {fusion.language}
          </span>
        </div>
        <span className="text-xs text-slate-500">{fusion.elapsed_seconds?.toFixed(2)}s</span>
      </div>

      {/* Engine comparison per page */}
      {fusion.fused.map((page) => (
        <div key={page.page} className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold">Page {page.page}</p>
            <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${statusStyle(page.status)}`}>
              {page.status} · {(page.confidence * 100).toFixed(0)}%
            </span>
          </div>

          {/* Engine columns */}
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            {engines.map((eng) => {
              const boxes = (fusion.raw_results[eng] || []).filter((b: any) => b.page === page.page);
              const text = boxes.map((b: any) => b.text).join(" ") || "(no text)";
              const avgConf = boxes.length ? (boxes.reduce((s: number, b: any) => s + b.confidence, 0) / boxes.length).toFixed(2) : "—";
              return (
                <div key={eng} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-600">{eng}</p>
                  <p className="mt-1 text-xs text-slate-500">{boxes.length} boxes · avg {avgConf}</p>
                  <div className="mt-2 max-h-32 overflow-auto rounded bg-white p-2 text-xs leading-relaxed">
                    {boxes.slice(0, 8).map((b: any, i: number) => (
                      <div key={i} className="border-b border-slate-100 py-1 last:border-0">
                        <span className="font-medium">{b.text}</span> <span className="text-slate-400">({(b.confidence * 100).toFixed(0)}%)</span>
                        <span className="font-mono text-[10px] text-slate-400"> [{b.bbox.join(",")}]</span>
                      </div>
                    ))}
                    {boxes.length === 0 && <span className="text-slate-400">No boxes</span>}
                  </div>
                  <p className="mt-2 truncate text-xs text-slate-600" title={text}>
                    → {text.slice(0, 80)}
                    {text.length > 80 ? "…" : ""}
                  </p>
                </div>
              );
            })}
          </div>

          <div className="my-3 flex justify-center">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span>Engine A</span>
              <span>→</span>
              <span>Engine B</span>
              <span>→</span>
              <span>Engine C</span>
              <span>→</span>
              <span className="font-bold text-slate-900">Fusion Engine</span>
            </div>
          </div>

          {/* Fused */}
          <div className="rounded-lg border-2 border-slate-900 bg-slate-900 p-3 text-white">
            <div className="flex items-center justify-between">
              <p className="text-xs font-bold uppercase tracking-wider">Fused Result</p>
              <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${page.status === "HIGH_CONFIDENCE" ? "bg-emerald-500" : page.status === "CONFLICT" ? "bg-red-500" : "bg-amber-500"}`}>
                {page.status}
              </span>
            </div>
            <p className="mt-2 rounded bg-white p-2 text-sm leading-relaxed text-slate-900">{page.fused_text || "(empty)"}</p>
            <p className="mt-1 text-xs opacity-70">Confidence {(page.confidence * 100).toFixed(0)}% · {page.boxes.length} fused boxes</p>
          </div>

          {/* Fused boxes detail */}
          <div className="mt-3 max-h-64 overflow-auto rounded-lg border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[10px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-2 py-1">Text</th>
                  <th className="px-2 py-1">Conf</th>
                  <th className="px-2 py-1">Agree</th>
                  <th className="px-2 py-1">Engines</th>
                  <th className="px-2 py-1">Status</th>
                  <th className="px-2 py-1">BBOX</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {page.boxes.map((b, i) => (
                  <tr key={i} className={b.disagreement ? "bg-red-50/50" : ""}>
                    <td className="px-2 py-1 font-medium">{b.text}</td>
                    <td className="px-2 py-1">
                      <span className={`rounded px-1.5 py-0.5 text-xs ring-1 ${statusStyle(b.status)}`}>{(b.confidence * 100).toFixed(0)}%</span>
                    </td>
                    <td className="px-2 py-1 text-center">{b.agreement}</td>
                    <td className="px-2 py-1 font-mono text-[10px]">{b.engines.join(",")}</td>
                    <td className="px-2 py-1">
                      <span className={`rounded px-1 py-0.5 text-[10px] font-bold ring-1 ${statusStyle(b.status)}`}>{b.status}</span>
                    </td>
                    <td className="px-2 py-1 font-mono text-[10px]">[{b.bbox.join(",")}]</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Raw disagreement detail */}
          <details className="mt-2">
            <summary className="cursor-pointer text-xs font-medium text-slate-600">Raw texts per region (disagreement)</summary>
            <div className="mt-1 space-y-1">
              {page.boxes
                .filter((b) => b.disagreement)
                .slice(0, 3)
                .map((b, i) => (
                  <div key={i} className="rounded bg-amber-50 p-2 text-xs">
                    <p className="font-medium">Fused: {b.text}</p>
                    <p className="font-mono text-[11px]">Raw: {Object.entries(b.raw_texts).map(([eng, txt]) => `${eng}:"${txt}"`).join(" | ")}</p>
                    <p className="font-mono text-[11px]">Conf: {Object.entries(b.raw_confidences).map(([eng, c]) => `${eng}:${(c as number).toFixed(2)}`).join(" | ")}</p>
                  </div>
                ))}
              {page.boxes.filter((b) => b.disagreement).length === 0 && <p className="text-xs text-slate-500">No disagreement (all engines agreed)</p>}
            </div>
          </details>
        </div>
      ))}

      <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
        <p className="font-medium">Transparent confidence (not blind avg):</p>
        <p className="mt-1 font-mono">wmean(weighted by engine) + agreement_bonus(0.05 per extra) - disagreement_penalty(0.10 per distinct) → clamp 0.05-0.98</p>
        <p className="mt-1">HIGH: agree≥2 &amp; conf≥0.80 &amp; no dispute · MEDIUM: agree≥2 &amp; conf≥0.55 · LOW: single/low · CONFLICT: different texts, similar conf</p>
      </div>
    </div>
  );
}
