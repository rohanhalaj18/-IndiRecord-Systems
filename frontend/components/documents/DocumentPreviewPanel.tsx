"use client";

import { useEffect, useRef, useState } from "react";
import {
  CornersOut,
  DownloadSimple,
  Minus,
  Plus,
} from "@phosphor-icons/react";

type TabId = "preview" | "text" | "logs";

const tabs: { id: TabId; label: string }[] = [
  { id: "preview", label: "Document Preview" },
  { id: "text", label: "Extracted Text" },
  { id: "logs", label: "Logs" },
];

export function DocumentPreviewPanel({
  pages,
  currentPage,
  onPageChange,
  imageUrl,
  thumbUrls,
  downloadUrl,
  ocrText,
  logs,
  summary,
  focusLogsKey,
}: {
  pages: number;
  currentPage: number;
  onPageChange: (page: number) => void;
  imageUrl: string;
  thumbUrls: string[];
  downloadUrl: string;
  ocrText: string | null;
  logs: string[];
  summary: string;
  /** Bump to switch to the Logs tab (e.g. from a "View logs" button). */
  focusLogsKey: number;
}) {
  const [tab, setTab] = useState<TabId>("preview");
  const [zoom, setZoom] = useState(100);
  const [imgSrc, setImgSrc] = useState(imageUrl);
  const frameRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setImgSrc(imageUrl);
  }, [imageUrl]);

  useEffect(() => {
    if (focusLogsKey > 0) setTab("logs");
  }, [focusLogsKey]);

  const enterFullscreen = () => {
    frameRef.current?.requestFullscreen?.().catch(() => {});
  };

  return (
    <div>
      <section
        aria-label="Document preview"
        className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-white shadow-sm"
      >
        {/* Tabs */}
        <div role="tablist" aria-label="Preview panels" className="flex border-b border-[#E2E8F0]">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => setTab(t.id)}
              className={`flex-1 px-2 py-2.5 text-[13px] font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#2563EB] ${
                tab === t.id
                  ? "border-b-2 border-[#0F1B2D] text-[#0F1B2D]"
                  : "text-slate-500 hover:text-[#0F1B2D]"
              }`}
            >
              {t.label}
              {t.id === "logs" && logs.length > 0 && (
                <span className="ml-1.5 rounded-full bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600">
                  {logs.length}
                </span>
              )}
            </button>
          ))}
        </div>

        {tab === "preview" && (
          <div>
            {/* Toolbar */}
            <div className="flex flex-wrap items-center gap-2 border-b border-[#E2E8F0] bg-[#F7F9FC] px-3 py-2">
              <label className="sr-only" htmlFor="preview-page">Page</label>
              <select
                id="preview-page"
                value={currentPage}
                onChange={(e) => onPageChange(Number(e.target.value))}
                className="rounded-md border border-[#E2E8F0] bg-white px-2 py-1.5 text-[13px] text-[#0F1B2D] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
              >
                {Array.from({ length: Math.max(pages, 1) }, (_, i) => (
                  <option key={i + 1} value={i + 1}>
                    Page {i + 1} of {Math.max(pages, 1)}
                  </option>
                ))}
              </select>
              <div className="ml-auto flex items-center gap-1">
                <button
                  type="button"
                  title="Zoom out"
                  aria-label="Zoom out"
                  onClick={() => setZoom((z) => Math.max(25, z - 25))}
                  className="rounded-md p-1.5 text-slate-600 hover:bg-slate-200/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
                >
                  <Minus size={16} weight="regular" aria-hidden />
                </button>
                <button
                  type="button"
                  title="Reset zoom to 100%"
                  aria-label={`Zoom ${zoom} percent. Activate to reset to 100 percent.`}
                  onClick={() => setZoom(100)}
                  className="w-14 rounded-md px-1 py-1 text-center font-mono text-[12px] text-slate-700 hover:bg-slate-200/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
                >
                  {zoom}%
                </button>
                <button
                  type="button"
                  title="Zoom in"
                  aria-label="Zoom in"
                  onClick={() => setZoom((z) => Math.min(300, z + 25))}
                  className="rounded-md p-1.5 text-slate-600 hover:bg-slate-200/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
                >
                  <Plus size={16} weight="regular" aria-hidden />
                </button>
                <button
                  type="button"
                  title="Fullscreen"
                  aria-label="View fullscreen"
                  onClick={enterFullscreen}
                  className="rounded-md p-1.5 text-slate-600 hover:bg-slate-200/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
                >
                  <CornersOut size={16} weight="regular" aria-hidden />
                </button>
                <a
                  href={downloadUrl}
                  download
                  title="Download document"
                  aria-label="Download document"
                  className="rounded-md p-1.5 text-slate-600 hover:bg-slate-200/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
                >
                  <DownloadSimple size={16} weight="regular" aria-hidden />
                </a>
              </div>
            </div>

            {/* Viewer */}
            <div ref={frameRef} className="max-h-[520px] overflow-auto bg-[#F7F9FC] p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={imgSrc}
                alt={`Scanned document, page ${currentPage}`}
                style={{ width: `${zoom}%` }}
                className="mx-auto min-w-24 rounded border border-[#E2E8F0] bg-white object-contain"
                onError={() => {
                  if (imgSrc !== downloadUrl) setImgSrc(downloadUrl);
                }}
              />
            </div>

            {/* Thumbnails */}
            {thumbUrls.length > 1 && (
              <div className="flex gap-2 overflow-x-auto border-t border-[#E2E8F0] px-3 py-2.5">
                {thumbUrls.map((src, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => onPageChange(i + 1)}
                    aria-label={`Go to page ${i + 1}`}
                    aria-current={currentPage === i + 1}
                    className={`w-16 shrink-0 overflow-hidden rounded-md border bg-white transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB] ${
                      currentPage === i + 1
                        ? "border-[#2563EB] ring-1 ring-[#2563EB]"
                        : "border-[#E2E8F0] hover:border-slate-300"
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={src} alt="" className="h-16 w-full object-cover" loading="lazy" />
                    <span className="block py-0.5 text-center text-[11px] text-slate-600">
                      Page {i + 1}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === "text" && (
          <div className="max-h-[520px] overflow-auto p-4">
            {ocrText ? (
              <pre className="whitespace-pre-wrap font-mono text-[12px] leading-relaxed text-slate-700">
                {ocrText}
              </pre>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center">
                <p className="text-sm font-medium text-slate-600">No text extracted yet</p>
                <p className="mt-1 text-[12px] text-slate-500">
                  Run OCR below to extract the visible text of this document.
                </p>
              </div>
            )}
          </div>
        )}

        {tab === "logs" && (
          <div className="max-h-[520px] overflow-auto p-4">
            {logs.length > 0 ? (
              <ul className="space-y-1 rounded-lg bg-[#0F1B2D] p-3 font-mono text-[11px] leading-relaxed text-slate-200">
                {logs.map((l, i) => (
                  <li key={i} className="break-words">
                    {l}
                  </li>
                ))}
              </ul>
            ) : (
              <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center">
                <p className="text-sm font-medium text-slate-600">No logs yet</p>
                <p className="mt-1 text-[12px] text-slate-500">
                  Processing output for this document will appear here.
                </p>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Summary */}
      <section
        aria-label="Summary"
        className="mt-3 rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-sm"
      >
        <h2 className="text-sm font-semibold text-[#0F1B2D]">Summary</h2>
        <p className="mt-1 text-[13px] leading-relaxed text-slate-600">{summary}</p>
      </section>
    </div>
  );
}
