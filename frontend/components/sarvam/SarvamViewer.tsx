"use client";

import { useState } from "react";
import type { SarvamOcrResponse } from "@/types";

function confColor(c: number): string {
  if (c >= 0.8) return "text-emerald-700 bg-emerald-50 ring-emerald-200";
  if (c >= 0.5) return "text-amber-700 bg-amber-50 ring-amber-200";
  return "text-red-700 bg-red-50 ring-red-200";
}

export function SarvamViewer({
  ocr,
  imageUrl,
  onHighlight,
  highlightedBlockIds,
}: {
  ocr: SarvamOcrResponse | null;
  imageUrl: string;
  onHighlight?: (blockIds: string[]) => void;
  highlightedBlockIds?: string[];
}) {
  const [page, setPage] = useState(1);
  const [showBoxes, setShowBoxes] = useState(true);
  const [hovered, setHovered] = useState<string | null>(null);

  if (!ocr) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No Sarvam OCR result yet</p>
        <p className="mt-1 text-xs text-slate-500">
          Run Sarvam OCR to extract visible text with bounding boxes. Raw OCR output is preserved — semantic fields are extracted by Gemini next.
        </p>
        <p className="mt-2 text-xs font-mono text-slate-400">Architecture: DOCUMENT → PREPROCESSING → SARVAM OCR → RAW OCR OUTPUT → GEMINI</p>
      </div>
    );
  }

  const current = ocr.pages.find((p) => p.page_number === page) || ocr.pages[0];
  const blocks = current?.blocks || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Sarvam OCR — {ocr.provider}</h3>
          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">sarvam</span>
          <span className="text-xs text-slate-500">
            {ocr.page_count} page(s) · {ocr.total_blocks} blocks · {ocr.elapsed_seconds}s
          </span>
          {ocr.raw_response && (ocr.raw_response as any)._mock && (
            <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700 ring-1 ring-amber-200">mock (no API key)</span>
          )}
        </div>
        <div className="flex gap-1">
          {ocr.pages.map((p) => (
            <button
              key={p.page_number}
              onClick={() => setPage(p.page_number)}
              className={`rounded px-2.5 py-1 text-xs font-medium ${page === p.page_number ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
            >
              Page {p.page_number}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-slate-600">Page {page} — Sarvam blocks (visible text only, no field understanding)</p>
            <label className="flex items-center gap-1 text-xs">
              <input type="checkbox" checked={showBoxes} onChange={(e) => setShowBoxes(e.target.checked)} />
              Show boxes
            </label>
          </div>
          <div className="relative mt-2 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            <img src={imageUrl} alt={`page ${page}`} className="max-h-[600px] w-full object-contain bg-white" />
            {showBoxes && (
              <div className="pointer-events-none absolute inset-0">
                <svg className="absolute inset-0 h-full w-full" viewBox="0 0 1000 1100" preserveAspectRatio="none">
                  {blocks.map((b) => {
                    const [x1, y1, x2, y2] = b.bbox;
                    const isHovered = hovered === b.block_id;
                    const isHighlighted = highlightedBlockIds?.includes(b.block_id);
                    const scaleX = 1000 / 800;
                    const scaleY = 1100 / 1100;
                    const rx = x1 * scaleX;
                    const ry = y1 * scaleY;
                    const rw = (x2 - x1) * scaleX;
                    const rh = (y2 - y1) * scaleY;
                    return (
                      <g key={b.block_id}>
                        <rect
                          x={rx}
                          y={ry}
                          width={rw}
                          height={rh}
                          fill={isHighlighted ? "rgba(168,85,247,0.30)" : isHovered ? "rgba(16,185,129,0.25)" : "rgba(59,130,246,0.12)"}
                          stroke={isHighlighted ? "#7c3aed" : isHovered ? "#059669" : "#3b82f6"}
                          strokeWidth={isHighlighted || isHovered ? 3 : 1.5}
                          rx={2}
                        />
                        <text x={rx + 2} y={ry - 2} fontSize={10} fill={isHighlighted ? "#5b21b6" : isHovered ? "#065f46" : "#1e40af"} fontWeight={isHighlighted || isHovered ? 700 : 500}>
                          {b.block_id} {b.confidence.toFixed(2)}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Blocks: {blocks.length} · avg conf {(current?.page_confidence ?? 0).toFixed(2)} · hover list to highlight · click field → highlight block
          </p>
          <details className="mt-2 rounded-lg border border-slate-200 bg-white p-3">
            <summary className="cursor-pointer text-xs font-medium text-slate-700">Raw concatenated text (sent to Gemini)</summary>
            <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap text-xs text-slate-600">{ocr.concatenated_text || "(empty)"}</pre>
          </details>
        </div>

        <div className="lg:col-span-2">
          <div className="rounded-xl border border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-4 py-2">
              <p className="text-xs font-semibold text-slate-700">Page {page} blocks — raw Sarvam output</p>
              <p className="text-xs text-slate-500">provider sarvam · never discarded · bbox preserved for Gemini evidence</p>
            </div>
            <div className="max-h-[420px] overflow-auto">
              <ul className="divide-y divide-slate-100">
                {blocks.map((b) => (
                  <li
                    key={b.block_id}
                    onMouseEnter={() => setHovered(b.block_id)}
                    onMouseLeave={() => setHovered(null)}
                    onClick={() => onHighlight?.([b.block_id])}
                    className={`flex cursor-pointer items-start justify-between gap-2 px-3 py-2 hover:bg-slate-50 ${hovered === b.block_id ? "bg-emerald-50" : ""} ${highlightedBlockIds?.includes(b.block_id) ? "bg-violet-50 ring-1 ring-inset ring-violet-300" : ""}`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-slate-900">{b.text}</p>
                      <p className="font-mono text-xs text-slate-500">
                        {b.block_id} [{b.bbox.join(",")}] {b.language || ""}
                      </p>
                    </div>
                    <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${confColor(b.confidence)}`}>{(b.confidence * 100).toFixed(0)}%</span>
                  </li>
                ))}
                {blocks.length === 0 && <li className="p-4 text-center text-xs text-slate-500">No blocks</li>}
              </ul>
            </div>
          </div>

          <details className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
            <summary className="cursor-pointer text-xs font-medium text-slate-700">Complete raw Sarvam response (never discarded)</summary>
            <pre className="mt-2 max-h-64 overflow-auto rounded bg-slate-50 p-2 text-[11px] leading-relaxed text-slate-700">{JSON.stringify(ocr.raw_response, null, 2).slice(0, 4000)}</pre>
            <p className="mt-1 text-xs text-slate-400">Truncated for display; full stored in ocr_results collection.</p>
          </details>
        </div>
      </div>
    </div>
  );
}
