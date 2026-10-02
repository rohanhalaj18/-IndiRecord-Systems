"use client";

import { useMemo, useRef, useState } from "react";
import {
  Check,
  Copy,
  MagnifyingGlass,
  Minus,
  Plus,
  ArrowsIn,
  Eye,
  EyeSlash,
} from "@phosphor-icons/react";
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
  const [zoom, setZoom] = useState(100);
  const [search, setSearch] = useState("");
  const [copiedAll, setCopiedAll] = useState(false);
  const [copiedBlock, setCopiedBlock] = useState<string | null>(null);
  const [imageDims, setImageDims] = useState<{ width: number; height: number }>({
    width: 1000,
    height: 1400,
  });

  const imgRef = useRef<HTMLImageElement>(null);

  if (!ocr) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-10 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
          <Eye size={24} weight="bold" />
        </div>
        <p className="mt-3 text-base font-semibold text-slate-800">No Sarvam OCR Result Yet</p>
        <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-500">
          Run Sarvam Document AI to extract visible multilingual text, geometry bounding boxes,
          and reading order without semantic distortion.
        </p>
        <div className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-slate-50 px-3 py-1.5 font-mono text-[11px] text-slate-500 ring-1 ring-slate-200">
          Pipeline: Upload → Preprocess → Sarvam OCR → Gemini Understanding
        </div>
      </div>
    );
  }

  const current = ocr.pages.find((p) => p.page_number === page) || ocr.pages[0];
  const blocks = current?.blocks || [];

  const filteredBlocks = useMemo(() => {
    if (!search.trim()) return blocks;
    const q = search.toLowerCase();
    return blocks.filter(
      (b) =>
        b.text.toLowerCase().includes(q) ||
        b.block_id.toLowerCase().includes(q) ||
        (b.language && b.language.toLowerCase().includes(q))
    );
  }, [blocks, search]);

  const handleCopyAll = async () => {
    if (!ocr.concatenated_text) return;
    try {
      await navigator.clipboard.writeText(ocr.concatenated_text);
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 2000);
    } catch {}
  };

  const handleCopyBlock = async (text: string, id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(text);
      setCopiedBlock(id);
      setTimeout(() => setCopiedBlock(null), 1800);
    } catch {}
  };

  return (
    <div className="space-y-4">
      {/* Top Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 bg-white px-4 py-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-200">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>
            Sarvam Document AI
          </span>
          <span className="text-xs font-medium text-slate-600">
            {ocr.page_count} page{ocr.page_count > 1 ? "s" : ""} · {ocr.total_blocks} text blocks · {ocr.elapsed_seconds}s
          </span>
          {ocr.raw_response && (ocr.raw_response as any)._mock && (
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700 ring-1 ring-amber-200">
              Mock Engine (Offline mode)
            </span>
          )}
        </div>

        {/* Page Switcher */}
        {ocr.pages.length > 1 && (
          <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1">
            {ocr.pages.map((p) => (
              <button
                key={p.page_number}
                type="button"
                onClick={() => setPage(p.page_number)}
                className={`rounded px-2.5 py-1 text-xs font-medium transition ${
                  page === p.page_number
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Page {p.page_number}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Main 2-Column Inspector */}
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left Column: Interactive Document Canvas */}
        <div className="flex flex-col rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm lg:col-span-7">
          {/* Canvas Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-700">
                Page {page} Overlay
              </span>
              <button
                type="button"
                onClick={() => setShowBoxes((v) => !v)}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                  showBoxes
                    ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
                title="Toggle bounding boxes"
              >
                {showBoxes ? <Eye size={14} weight="bold" /> : <EyeSlash size={14} weight="bold" />}
                {showBoxes ? "Boxes ON" : "Boxes OFF"}
              </button>
            </div>

            {/* Zoom Controls */}
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(50, z - 15))}
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                title="Zoom Out"
              >
                <Minus size={13} weight="bold" />
              </button>
              <span className="w-12 text-center font-mono text-xs font-medium text-slate-700">
                {zoom}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(250, z + 15))}
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                title="Zoom In"
              >
                <Plus size={13} weight="bold" />
              </button>
              <button
                type="button"
                onClick={() => setZoom(100)}
                className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                title="Reset Zoom"
              >
                <ArrowsIn size={13} weight="bold" />
              </button>
            </div>
          </div>

          {/* Interactive Document Image Container */}
          <div className="relative mt-3 flex min-h-[500px] flex-1 items-center justify-center overflow-auto rounded-xl border border-slate-100 bg-slate-900/5 p-2">
            <div
              className="relative inline-block transition-transform duration-200 ease-out"
              style={{
                transform: `scale(${zoom / 100})`,
                transformOrigin: "top center",
              }}
            >
              <img
                ref={imgRef}
                src={imageUrl}
                alt={`Document Page ${page}`}
                onLoad={(e) => {
                  const img = e.currentTarget;
                  if (img.naturalWidth && img.naturalHeight) {
                    setImageDims({
                      width: img.naturalWidth,
                      height: img.naturalHeight,
                    });
                  }
                }}
                className="block max-h-[700px] w-auto max-w-full rounded-lg bg-white shadow-md object-contain"
              />

              {/* Exact-scale SVG overlay mapped 1:1 with natural pixel space */}
              {showBoxes && imageDims.width > 0 && (
                <svg
                  className="pointer-events-auto absolute inset-0 h-full w-full"
                  viewBox={`0 0 ${imageDims.width} ${imageDims.height}`}
                  preserveAspectRatio="none"
                >
                  {blocks.map((b) => {
                    const [x1, y1, x2, y2] = b.bbox;
                    const isHovered = hovered === b.block_id;
                    const isHighlighted = highlightedBlockIds?.includes(b.block_id);
                    const rw = Math.max(x2 - x1, 4);
                    const rh = Math.max(y2 - y1, 4);

                    return (
                      <g
                        key={b.block_id}
                        className="cursor-pointer transition-colors duration-150"
                        onMouseEnter={() => setHovered(b.block_id)}
                        onMouseLeave={() => setHovered(null)}
                        onClick={() => onHighlight?.([b.block_id])}
                      >
                        <rect
                          x={x1}
                          y={y1}
                          width={rw}
                          height={rh}
                          fill={
                            isHighlighted
                              ? "rgba(147, 51, 234, 0.35)"
                              : isHovered
                              ? "rgba(16, 185, 129, 0.35)"
                              : "rgba(59, 130, 246, 0.12)"
                          }
                          stroke={
                            isHighlighted
                              ? "#7e22ce"
                              : isHovered
                              ? "#059669"
                              : "#2563eb"
                          }
                          strokeWidth={isHighlighted || isHovered ? 3.5 : 1.5}
                          rx={3}
                        />
                        {(isHovered || isHighlighted) && (
                          <g>
                            <rect
                              x={x1}
                              y={Math.max(y1 - 18, 0)}
                              width={Math.min(rw + 20, 160)}
                              height={16}
                              fill={isHighlighted ? "#581c87" : "#065f46"}
                              rx={3}
                            />
                            <text
                              x={x1 + 4}
                              y={Math.max(y1 - 6, 11)}
                              fontSize={10}
                              fill="#ffffff"
                              fontWeight={700}
                              fontFamily="monospace"
                            >
                              {b.block_id} ({(b.confidence * 100).toFixed(0)}%)
                            </text>
                          </g>
                        )}
                      </g>
                    );
                  })}
                </svg>
              )}
            </div>
          </div>

          <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
            <span>
              Showing {blocks.length} blocks · Page avg conf:{" "}
              {((current?.page_confidence ?? 0) * 100).toFixed(0)}%
            </span>
            <span className="text-[11px] text-slate-400">
              Hover to preview · Click block to highlight
            </span>
          </div>
        </div>

        {/* Right Column: OCR Text & Block Inspector */}
        <div className="flex flex-col space-y-4 lg:col-span-5">
          {/* Blocks List Card */}
          <div className="flex flex-1 flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-sm">
            <div className="border-b border-slate-100 bg-slate-50/70 p-3.5">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    Recognized Text Blocks
                  </h4>
                  <p className="text-[11px] text-slate-500">
                    {filteredBlocks.length} of {blocks.length} visible on page {page}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleCopyAll}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
                  title="Copy full document OCR text"
                >
                  {copiedAll ? <Check size={13} className="text-emerald-600" /> : <Copy size={13} />}
                  {copiedAll ? "Copied All" : "Copy Full Text"}
                </button>
              </div>

              {/* Block Search Filter */}
              <div className="relative mt-2.5">
                <MagnifyingGlass
                  size={14}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter text snippet or block ID…"
                  className="h-8 w-full rounded-lg border border-slate-200 bg-white pl-8 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>

            {/* Scrollable Block Items */}
            <div className="max-h-[460px] flex-1 divide-y divide-slate-100 overflow-y-auto">
              {filteredBlocks.map((b) => {
                const isHovered = hovered === b.block_id;
                const isHighlighted = highlightedBlockIds?.includes(b.block_id);
                const isBlockCopied = copiedBlock === b.block_id;

                return (
                  <div
                    key={b.block_id}
                    onMouseEnter={() => setHovered(b.block_id)}
                    onMouseLeave={() => setHovered(null)}
                    onClick={() => onHighlight?.([b.block_id])}
                    className={`group flex cursor-pointer items-start justify-between gap-3 px-3.5 py-2.5 transition ${
                      isHighlighted
                        ? "bg-purple-50 ring-1 ring-inset ring-purple-200"
                        : isHovered
                        ? "bg-emerald-50/70"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold text-slate-900 leading-snug">
                        {b.text}
                      </p>
                      <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[11px] text-slate-500">
                        <span className="font-semibold text-indigo-600">{b.block_id}</span>
                        <span>[{b.bbox.join(", ")}]</span>
                        {b.language && (
                          <span className="rounded bg-slate-100 px-1 text-[10px] text-slate-600">
                            {b.language}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex shrink-0 items-center gap-1.5">
                      <button
                        type="button"
                        onClick={(e) => handleCopyBlock(b.text, b.block_id, e)}
                        className="rounded p-1 text-slate-400 opacity-0 transition group-hover:opacity-100 hover:bg-white hover:text-slate-700"
                        title="Copy block text"
                      >
                        {isBlockCopied ? (
                          <Check size={13} className="text-emerald-600" />
                        ) : (
                          <Copy size={13} />
                        )}
                      </button>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ${confColor(
                          b.confidence
                        )}`}
                      >
                        {(b.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                  </div>
                );
              })}

              {filteredBlocks.length === 0 && (
                <div className="p-8 text-center text-xs text-slate-400">
                  No text blocks matched &ldquo;{search}&rdquo;
                </div>
              )}
            </div>
          </div>

          {/* Collapsible Complete Raw Sarvam Response */}
          <details className="rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-sm">
            <summary className="cursor-pointer font-medium text-slate-700 hover:text-slate-900">
              Raw Sarvam Response JSON (Preserved for Auditing)
            </summary>
            <pre className="mt-2 max-h-56 overflow-auto rounded-lg bg-slate-900 p-3 font-mono text-[11px] text-emerald-400">
              {JSON.stringify(ocr.raw_response, null, 2)}
            </pre>
          </details>
        </div>
      </div>
    </div>
  );
}
