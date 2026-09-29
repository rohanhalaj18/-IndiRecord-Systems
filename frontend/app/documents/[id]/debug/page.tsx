"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { getDocument, getProcessedImageUrl } from "@/services/api";
import type { Document } from "@/types";

type VariantScore = { name: string; score: number };
type PageDebug = {
  page: number;
  selected_variant: string;
  variants: VariantScore[];
  quality: Record<string, unknown>;
  profile: string;
  logs: string[];
};

type DebugResponse = {
  document_id: string;
  pages_processed: number;
  status: string;
  processed_images: string[];
  original_images: string[];
  debug_images: string[];
  pages: PageDebug[];
  logs: string[];
  elapsed_seconds: number;
  profile: string;
};

export default function DebugPage() {
  const params = useParams();
  const id = params.id as string;

  const [doc, setDoc] = useState<Document | null>(null);
  const [debug, setDebug] = useState<DebugResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedPage, setSelectedPage] = useState(1);

  const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      const d = await getDocument(id);
      setDoc(d);
      // Try preprocess debug - if not yet preprocessed, it will 404
      const res = await fetch(`${apiBase}/api/documents/${id}/preprocess/debug`, { cache: "no-store" });
      if (!res.ok) throw new Error(`Debug not found: ${res.status} - run preprocess first`);
      const dbg: DebugResponse = await res.json();
      // Also try POST preprocess debug fallback - if no debug, try GET preprocess result
      if (!dbg.pages || dbg.pages.length === 0) {
        const alt = await fetch(`${apiBase}/api/documents/${id}/preprocess`, { method: "POST" });
        if (alt.ok) {
          const jd = await alt.json();
          // Convert to debug-like
          setDebug({
            document_id: id,
            pages_processed: jd.pages_processed,
            status: jd.status,
            processed_images: jd.processed_images,
            original_images: jd.original_images,
            debug_images: jd.debug_images || [],
            pages: jd.pages,
            logs: jd.logs,
            elapsed_seconds: jd.elapsed_seconds,
            profile: jd.profile,
          });
          setLoading(false);
          return;
        }
      }
      setDebug(dbg);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [id, apiBase]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  if (loading) {
    return (
      <AppShell mainClassName="flex-1 p-8">
            <div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" />
            <p className="mt-3 text-center text-sm text-slate-500">Loading debug…</p>
      </AppShell>
    );
  }

  if (error || !debug) {
    return (
      <AppShell mainClassName="flex-1 p-8">
            <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{error || "No debug"}</div>
            <button onClick={fetchAll} className="mt-3 rounded-lg bg-slate-900 px-4 py-2 text-sm text-white">
              Retry
            </button>
            <Link href={`/documents/${id}`} className="ml-2 text-sm text-slate-600 hover:text-slate-900">
              ← Back to document
            </Link>
      </AppShell>
    );
  }

  const page = debug.pages.find((p) => p.page === selectedPage) || debug.pages[0];

  return (
    <AppShell active="Upload" mainClassName="flex-1 p-6 lg:p-8">
          <div className="mb-6">
            <nav aria-label="Breadcrumb">
              <ol className="flex min-w-0 flex-wrap items-center gap-1.5 text-xs text-slate-500">
                <li>
                  <Link href="/documents" className="hover:text-slate-700 hover:underline">
                    Documents
                  </Link>
                </li>
                <li aria-hidden className="text-slate-300">/</li>
                <li className="min-w-0">
                  <Link href={`/documents/${id}`} className="hover:text-slate-700 hover:underline">
                    {doc?.original_filename || "Document"}
                  </Link>
                </li>
                <li aria-hidden className="text-slate-300">/</li>
                <li aria-current="page" className="font-medium text-slate-700">
                  Preprocessing debug
                </li>
              </ol>
            </nav>
            <h1 className="mt-1 text-xl font-semibold">Preprocessing Debug — {doc?.original_filename}</h1>
            <p className="mt-1 font-mono text-xs text-slate-500">
              ID: {id} · Profile: {debug.profile} · {debug.pages_processed} page(s) · {debug.elapsed_seconds}s
            </p>
          </div>

          {/* Page selector */}
          <div className="mb-4 flex gap-2">
            {debug.pages.map((p) => (
              <button
                key={p.page}
                onClick={() => setSelectedPage(p.page)}
                className={`rounded-lg px-3 py-1.5 text-sm ${selectedPage === p.page ? "bg-slate-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}
              >
                Page {p.page} — {p.selected_variant} ✓
              </button>
            ))}
          </div>

          {/* Quality */}
          <div className="mb-6 rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Image Quality Analysis (before preprocessing)</p>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs md:grid-cols-4">
              {Object.entries(page.quality).map(([k, v]) => (
                <div key={k} className="rounded bg-slate-50 px-2 py-1.5">
                  <span className="font-medium text-slate-600">{k}:</span> <span className="font-mono">{String(v)}</span>
                </div>
              ))}
            </div>
            <p className="mt-2 text-xs text-slate-500">Profile: {page.profile} · Deskew threshold 0.5° (conservative), denoise only if noise&gt;0.08, binarize only if contrast&gt;45.</p>
          </div>

          {/* ORIGINAL */}
          <div className="mb-8">
            <div className="rounded-xl border-2 border-slate-900 bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-bold">ORIGINAL (always preserved)</p>
                  <p className="text-xs text-slate-500">uploads/{id} · never modified · always available</p>
                </div>
                <span className="rounded-full bg-slate-900 px-3 py-1 text-xs font-bold text-white">Score: --</span>
              </div>
              <div className="mt-3 overflow-hidden rounded-lg border bg-slate-50 p-2">
                <img
                  src={`${apiBase}/api/documents/${id}/image/original/${selectedPage}`}
                  alt="original"
                  className="max-h-[500px] w-full object-contain"
                  onError={(e) => ((e.target as HTMLImageElement).style.display = "none")}
                />
              </div>
              <p className="mt-2 text-center text-xs font-medium text-slate-700">SELECTED ✓ if best (never worse than original)</p>
            </div>
          </div>

          {/* Variants */}
          <div className="grid gap-6 md:grid-cols-2">
            {page.variants
              .slice()
              .sort((a, b) => b.score - a.score)
              .map((v) => {
                const isBest = v.name === page.selected_variant;
                const isThreshold = v.name === "adaptive_threshold";
                return (
                  <div
                    key={v.name}
                    className={`rounded-xl border-2 bg-white p-4 shadow-sm ${isBest ? "border-emerald-500 ring-1 ring-emerald-200" : isThreshold ? "border-amber-200" : "border-slate-200"}`}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm font-semibold capitalize">{v.name.replace("_", " ")}</p>
                        <p className="text-xs text-slate-500">
                          {v.name === "original" && "Lightly corrected base"}
                          {v.name === "grayscale" && "Grayscale only"}
                          {v.name === "contrast" && "Grayscale + CLAHE (conservative)"}
                          {v.name === "light_denoise" && "Median 3 + mild CLAHE (preserves handwriting)"}
                          {v.name === "adaptive_threshold" && "Adaptive Gaussian (only if high contrast, not handwriting)"}
                          {v.name === "illumination" && "Background normalization (uneven lighting)"}
                        </p>
                      </div>
                      <div className="text-right">
                        <span className={`rounded-full px-2.5 py-1 text-xs font-bold ring-1 ${isBest ? "bg-emerald-50 text-emerald-700 ring-emerald-200" : v.score < 0.5 ? "bg-red-50 text-red-700 ring-red-200" : "bg-amber-50 text-amber-700 ring-amber-200"}`}>
                          Score: {v.score.toFixed(3)}
                        </span>
                        <p className={`mt-1 text-xs font-bold ${isBest ? "text-emerald-600" : "text-slate-500"}`}>{isBest ? "SELECTED ✓" : "REJECTED"}</p>
                      </div>
                    </div>

                    <div className="mt-3 overflow-hidden rounded-lg border bg-slate-50 p-2">
                      <img
                        src={`${apiBase}/api/documents/${id}/image/${v.name}/${selectedPage}`}
                        alt={v.name}
                        className="max-h-[300px] w-full object-contain bg-white"
                        onError={(e) => {
                          const img = e.target as HTMLImageElement;
                          // Fallback to processed/original if variant not found
                          img.style.display = "none";
                        }}
                      />
                    </div>

                    <div className="mt-2 grid grid-cols-2 gap-1 text-xs">
                      <span className="rounded bg-slate-50 px-1.5 py-1 font-mono text-slate-600">store: debug/{id}/page_{String(selectedPage).padStart(3, "0")}_{v.name}.png</span>
                      <span className={`rounded px-1.5 py-1 text-center font-medium ${isBest ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
                        {isBest ? "→ OCR will use this" : "not used for OCR"}
                      </span>
                    </div>
                  </div>
                );
              })}
          </div>

          {/* Logs */}
          <details className="mt-6 rounded-xl border border-slate-200 bg-white p-4">
            <summary className="cursor-pointer text-sm font-medium">Pipeline logs ({debug.logs.length})</summary>
            <ul className="mt-2 max-h-60 overflow-auto rounded bg-slate-50 p-3 font-mono text-xs text-slate-600">
              {debug.logs.map((l, i) => (
                <li key={i} className="py-0.5">
                  {l}
                </li>
              ))}
            </ul>
          </details>

          <p className="mt-4 text-center text-xs text-slate-400">
            Adaptive: never destroys information to look cleaner. Best selected via OCR-suitability (contrast, sharpness, CC, OCR sample). Original always available.
          </p>
    </AppShell>
  );
}
