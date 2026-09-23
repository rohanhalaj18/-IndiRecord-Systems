"use client";

import { useState } from "react";
import type { OcrResponse } from "@/types";

function confidenceColor(c: number): string {
  if (c >= 0.8) return "text-emerald-700 bg-emerald-50 ring-emerald-200";
  if (c >= 0.5) return "text-amber-700 bg-amber-50 ring-amber-200";
  return "text-red-700 bg-red-50 ring-red-200";
}

export function OcrViewer({ ocr, imageUrl }: { ocr: OcrResponse | null; imageUrl: string }) {
  const [page, setPage] = useState(1);
  const [showBoxes, setShowBoxes] = useState(true);
  const [hovered, setHovered] = useState<number | null>(null);

  if (!ocr) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No OCR result yet</p>
        <p className="mt-1 text-xs text-slate-500">Run OCR to generate text, boxes, confidence and engine info. Triage routes to the right engine.</p>
      </div>
    );
  }

  const current = ocr.results.find((r) => r.page === page) || ocr.results[0];
  const boxes = current?.boxes || [];

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-slate-900">OCR Result — {ocr.engine_used}</h3>
          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${ocr.fallback_used ? "bg-amber-50 text-amber-700 ring-amber-200" : "bg-emerald-50 text-emerald-700 ring-emerald-200"}`}>
            {ocr.fallback_used ? "fallback/mock" : ocr.engine_used}
          </span>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {ocr.language} {ocr.script ? `· ${ocr.script}` : ""}
          </span>
          <span className="text-xs text-slate-500">{ocr.pages} page(s) · {ocr.elapsed_seconds}s</span>
        </div>
        <div className="flex gap-1">
          {ocr.results.map((r) => (
            <button
              key={r.page}
              onClick={() => setPage(r.page)}
              className={`rounded px-2.5 py-1 text-xs font-medium ${page === r.page ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
            >
              Page {r.page}
            </button>
          ))}
        </div>
      </div>

      {/* Page selector for triage hint */}
      {ocr.recommended_ocr && (
        <p className="text-xs text-slate-500">
          Routed via triage <b>{ocr.recommended_ocr}</b> → engine <b>{ocr.engine_used}</b> · language <b>{ocr.language}</b>
        </p>
      )}

      {/* Image with boxes */}
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-slate-600">Page {page} — detected text boxes</p>
            <label className="flex items-center gap-1 text-xs">
              <input type="checkbox" checked={showBoxes} onChange={(e) => setShowBoxes(e.target.checked)} />
              Show boxes
            </label>
          </div>
          <div className="relative mt-2 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            {/* Image */}
            <img src={imageUrl} alt={`page ${page}`} className="w-full object-contain max-h-[600px]" />
            {/* Overlay boxes */}
            {showBoxes && (
              <div className="pointer-events-none absolute inset-0">
                {/* We need to map bbox to percent - assume image is displayed as contain; for demo use absolute with scaling via % */}
                {/* To keep simple, render boxes as absolute positioned divs using bbox coords scaled to image size.
                    For prototype, we approximate by using the image's natural dimensions via CSS overlay with percentages.
                    Instead, we render boxes relative to a 1000x1000 virtual canvas and use inline style percentages.
                */}
                <svg className="absolute inset-0 h-full w-full" viewBox="0 0 1000 1000" preserveAspectRatio="none">
                  {boxes.map((b, i) => {
                    const [x1, y1, x2, y2] = b.bbox;
                    // Assume original image is ~800x1000; we normalize to 1000
                    // For more accurate, we would need image dimensions, but use bbox as is with scaling factor
                    // We treat bbox as already in image coords; map to 0-1000 via estimate
                    // Use heuristic: scale x to % of 800, y to % of 1100
                    // Instead, just render as is with stroke, using viewBox that matches image dims via JS? Simplified: use percent of bbox/800
                    const scaleX = 1000 / 800;
                    const scaleY = 1000 / 1100;
                    const rx = x1 * scaleX;
                    const ry = y1 * scaleY;
                    const rw = (x2 - x1) * scaleX;
                    const rh = (y2 - y1) * scaleY;
                    const isHovered = hovered === i;
                    return (
                      <g key={i}>
                        <rect
                          x={rx}
                          y={ry}
                          width={rw}
                          height={rh}
                          fill={isHovered ? "rgba(16,185,129,0.25)" : "rgba(59,130,246,0.12)"}
                          stroke={isHovered ? "#059669" : "#3b82f6"}
                          strokeWidth={isHovered ? 3 : 1.5}
                          rx={2}
                        />
                        <text x={rx + 2} y={ry - 2} fontSize={10} fill={isHovered ? "#065f46" : "#1e40af"} fontWeight={isHovered ? 700 : 500}>
                          {b.confidence.toFixed(2)}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">Boxes: {boxes.length} · confidence avg {(current?.confidence ?? 0).toFixed(2)} · hover list to highlight</p>
        </div>

        <div className="lg:col-span-2">
          <div className="rounded-xl border border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-4 py-2">
              <p className="text-xs font-semibold text-slate-700">Page {page} text</p>
              <p className="text-xs text-slate-500">
                Engine <b>{current?.engine}</b> · lang <b>{current?.language}</b> · conf {current?.confidence.toFixed(2)}
              </p>
            </div>
            <div className="max-h-[300px] overflow-auto p-3">
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
                {current?.text || "(no text)"}
              </p>
            </div>
          </div>

          <div className="mt-3 max-h-[320px] overflow-auto rounded-xl border border-slate-200 bg-white">
            <div className="sticky top-0 border-b border-slate-200 bg-white px-3 py-2">
              <p className="text-xs font-semibold text-slate-700">Detected boxes ({boxes.length})</p>
            </div>
            <ul className="divide-y divide-slate-100">
              {boxes.map((b, i) => (
                <li
                  key={i}
                  onMouseEnter={() => setHovered(i)}
                  onMouseLeave={() => setHovered(null)}
                  className={`flex items-start justify-between gap-2 px-3 py-2 hover:bg-slate-50 ${hovered === i ? "bg-emerald-50" : ""}`}
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{b.text}</p>
                    <p className="font-mono text-xs text-slate-500">
                      [{b.bbox.join(",")}] · p{b.page} · {b.engine}
                    </p>
                  </div>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${confidenceColor(b.confidence)}`}>
                    {(b.confidence * 100).toFixed(0)}%
                  </span>
                </li>
              ))}
              {boxes.length === 0 && <li className="p-4 text-center text-xs text-slate-500">No boxes</li>}
            </ul>
          </div>

          <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
            <p className="font-medium">Raw OCR preserved</p>
            <p className="mt-1">Boxes, confidence and engine stored exactly as returned. Low confidence → human review in Stage 5. Do not assume correct.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
