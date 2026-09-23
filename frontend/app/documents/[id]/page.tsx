"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
import {
  getDocument,
  preprocessDocument,
  getOriginalImageUrl,
  getProcessedImageUrl,
  listImages,
  triageDocument,
  getTriage,
  runOcr,
  getOcr,
  fuseOcr,
  getFusion,
  extractFields,
  getExtraction,
  type PreprocessResponse,
  type TriageResponse,
  type OcrResponse,
  type FusionResponse,
  type ExtractionResponse,
} from "@/services/api";
import type { Document } from "@/types";
import { TriageFlow } from "@/components/triage/TriageFlow";
import { OcrViewer } from "@/components/ocr/OcrViewer";
import { FusionView } from "@/components/fusion/FusionView";
import { ExtractionTable } from "@/components/extraction/ExtractionTable";

export default function DocumentDetailPage() {
  const params = useParams();
  const id = params.id as string;

  const [doc, setDoc] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [preprocessing, setPreprocessing] = useState(false);
  const [preprocessResult, setPreprocessResult] = useState<PreprocessResponse | null>(null);
  const [preprocessError, setPreprocessError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [imagesInfo, setImagesInfo] = useState<{ processed_images: string[]; original_images: string[]; pages_processed?: number } | null>(null);

  const [sliderPos, setSliderPos] = useState(50);

  const [triaging, setTriaging] = useState(false);
  const [triageResult, setTriageResult] = useState<TriageResponse | null>(null);
  const [triageError, setTriageError] = useState<string | null>(null);

  const [ocrRunning, setOcrRunning] = useState(false);
  const [ocrResult, setOcrResult] = useState<OcrResponse | null>(null);
  const [ocrError, setOcrError] = useState<string | null>(null);
  const [ocrLanguage, setOcrLanguage] = useState<string>("");

  const [fusionRunning, setFusionRunning] = useState(false);
  const [fusionResult, setFusionResult] = useState<FusionResponse | null>(null);
  const [fusionError, setFusionError] = useState<string | null>(null);

  const [extracting, setExtracting] = useState(false);
  const [extraction, setExtraction] = useState<ExtractionResponse | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);

  const fetchDoc = useCallback(async () => {
    try {
      setLoading(true);
      const d = await getDocument(id);
      setDoc(d);
      setError(null);
      // try to fetch images info if already preprocessed
      try {
        const info = await listImages(id);
        if (info.processed_images.length > 0) {
          setImagesInfo(info);
          setPreprocessResult({
            document_id: id,
            pages_processed: info.pages_processed || info.processed_images.length,
            status: "completed",
            processed_images: info.processed_images,
            original_images: info.original_images,
            logs: [],
            errors: [],
            elapsed_seconds: 0,
          });
        }
      } catch {
        // ignore if not yet preprocessed
      }
      // try to fetch triage if exists
      try {
        const t = await getTriage(id);
        setTriageResult(t);
      } catch {
        // no triage yet
      }
      // try to fetch OCR if exists
      try {
        const o = await getOcr(id);
        setOcrResult(o);
      } catch {
        // no ocr yet
      }
      // try to fetch fusion if exists
      try {
        const f = await getFusion(id);
        setFusionResult(f);
      } catch {
        // no fusion yet
      }
      // try to fetch extraction if exists
      try {
        const ex = await getExtraction(id);
        setExtraction(ex);
      } catch {
        // no extraction yet
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDoc();
  }, [fetchDoc]);

  const handlePreprocess = async () => {
    setPreprocessing(true);
    setPreprocessError(null);
    try {
      const res = await preprocessDocument(id);
      setPreprocessResult(res);
      setImagesInfo({
        processed_images: res.processed_images,
        original_images: res.original_images,
        pages_processed: res.pages_processed,
      });
      setCurrentPage(1);
      // refresh doc to get updated status
      const d = await getDocument(id);
      setDoc(d);
    } catch (e: unknown) {
      setPreprocessError(e instanceof Error ? e.message : String(e));
    } finally {
      setPreprocessing(false);
    }
  };

  const handleTriage = async () => {
    setTriaging(true);
    setTriageError(null);
    try {
      const res = await triageDocument(id);
      setTriageResult(res);
    } catch (e: unknown) {
      setTriageError(e instanceof Error ? e.message : String(e));
    } finally {
      setTriaging(false);
    }
  };

  const handleOcr = async () => {
    setOcrRunning(true);
    setOcrError(null);
    try {
      const lang = ocrLanguage.trim() || undefined;
      const res = await runOcr(id, false, lang);
      setOcrResult(res);
    } catch (e: unknown) {
      setOcrError(e instanceof Error ? e.message : String(e));
    } finally {
      setOcrRunning(false);
    }
  };

  const handleOcrForce = async () => {
    setOcrRunning(true);
    setOcrError(null);
    try {
      const lang = ocrLanguage.trim() || undefined;
      const res = await runOcr(id, true, lang);
      setOcrResult(res);
    } catch (e: unknown) {
      setOcrError(e instanceof Error ? e.message : String(e));
    } finally {
      setOcrRunning(false);
    }
  };

  const handleFusion = async (force = false) => {
    setFusionRunning(true);
    setFusionError(null);
    try {
      const res = await fuseOcr(id, force, ocrLanguage.trim() || undefined);
      setFusionResult(res);
    } catch (e: unknown) {
      setFusionError(e instanceof Error ? e.message : String(e));
    } finally {
      setFusionRunning(false);
    }
  };

  const handleExtract = async (force = false) => {
    setExtracting(true);
    setExtractionError(null);
    try {
      const res = await extractFields(id, force);
      setExtraction(res);
    } catch (e: unknown) {
      setExtractionError(e instanceof Error ? e.message : String(e));
    } finally {
      setExtracting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen">
        <Sidebar />
        <div className="flex flex-1 flex-col">
          <Header />
          <main className="flex-1 p-8">
            <div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" />
            <p className="mt-3 text-center text-sm text-slate-500">Loading document…</p>
          </main>
        </div>
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="flex min-h-screen">
        <Sidebar />
        <div className="flex flex-1 flex-col">
          <Header />
          <main className="flex-1 p-8">
            <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{error || "Not found"}</div>
            <Link href="/documents" className="mt-4 inline-block text-sm text-slate-600 hover:text-slate-900">
              ← Back to documents
            </Link>
          </main>
        </div>
      </div>
    );
  }

  const pages = preprocessResult?.pages_processed || imagesInfo?.pages_processed || 1;
  const originalUrl = getOriginalImageUrl(id, currentPage);
  const processedUrl = getProcessedImageUrl(id, currentPage);
  const hasPreprocessed = !!preprocessResult || (imagesInfo && imagesInfo.processed_images.length > 0);

  return (
    <div className="flex min-h-screen">
      <Sidebar active="Upload" />
      <div className="flex flex-1 flex-col">
        <Header />
        <main className="flex-1 p-6 lg:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div>
              <Link href="/documents" className="text-xs text-slate-500 hover:text-slate-700">
                ← Back to documents
              </Link>
              <h1 className="mt-1 text-xl font-semibold text-slate-900">{doc.original_filename}</h1>
              <p className="mt-1 text-xs font-mono text-slate-500">
                ID: {doc.id} · {doc.file_type} · {(doc.file_size / 1024).toFixed(1)} KB · {new Date(doc.uploaded_at).toLocaleString("en-IN")}
              </p>
            </div>
            <div className="flex gap-2">
              <a
                href={getOriginalImageUrl(id, 1)}
                target="_blank"
                rel="noreferrer"
                className="rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
              >
                Original file
              </a>
              <button
                onClick={handlePreprocess}
                disabled={preprocessing}
                className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {preprocessing ? "Preprocessing…" : hasPreprocessed ? "Re-run Preprocess" : "Run Preprocess"}
              </button>
            </div>
          </div>

          {preprocessError && (
            <div className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{preprocessError}</div>
          )}

          {preprocessResult && (
            <div className="mb-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800 ring-1 ring-emerald-200">
              ✓ Preprocessed {preprocessResult.pages_processed} page(s) in {preprocessResult.elapsed_seconds}s — status: {preprocessResult.status}
            </div>
          )}

          {/* Document info */}
          <div className="mb-6 grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">Status</p>
              <p className="mt-1 text-sm font-semibold">{doc.status}</p>
              <p className="mt-1 text-xs text-slate-500">After preprocess → PROCESSING</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">Pages</p>
              <p className="mt-1 text-sm font-semibold">{pages} page(s)</p>
              <div className="mt-2 flex gap-1">
                {Array.from({ length: Math.min(pages, 10) }, (_, i) => (
                  <button
                    key={i}
                    onClick={() => setCurrentPage(i + 1)}
                    className={`rounded px-2 py-1 text-xs ${currentPage === i + 1 ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}
                  >
                    {i + 1}
                  </button>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs font-medium text-slate-500">Adaptive Pipeline</p>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                ANALYSIS → VARIANTS (original/grayscale/contrast/light_denoise/threshold) → SCORING → BEST (preserves handwriting, no forced binarize)
              </p>
              <Link href={`/documents/${id}/debug`} className="mt-2 inline-block text-xs font-medium text-violet-700 underline">
                Debug variants →
              </Link>
            </div>
          </div>

          {/* Triage Section */}
          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage 3 — Document Triage</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Before OCR: language, type, handwriting, quality, orientation → recommended OCR
                </p>
              </div>
              <button
                onClick={handleTriage}
                disabled={triaging}
                className="rounded-lg bg-violet-600 px-5 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-60"
              >
                {triaging ? "Triaging…" : triageResult ? "Re-run Triage" : "Run Triage"}
              </button>
            </div>

            {triageError && (
              <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{triageError}</div>
            )}

            <div className="mt-4">
              <TriageFlow doc={doc} triage={triageResult} />
            </div>

            {triageResult && (
              <div className="mt-3 flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-100 px-2.5 py-1 font-mono text-slate-600">Triage: {triageResult.elapsed_seconds}s</span>
                <span className="rounded-full bg-slate-100 px-2.5 py-1 text-slate-600">
                  Next: OCR router will use <b>{triageResult.recommended_ocr}</b>
                </span>
              </div>
            )}
          </div>

          {/* OCR Section */}
          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage 4 — Multilingual OCR Engine</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Router: <b>{triageResult?.recommended_ocr || "printed"}</b> → {ocrResult ? `${ocrResult.engine_used} · ${ocrResult.language}` : "no result yet"} · Raw boxes preserved, low confidence → review
                </p>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  placeholder="lang override (en, hi, kn...)"
                  value={ocrLanguage}
                  onChange={(e) => setOcrLanguage(e.target.value)}
                  className="w-36 rounded-lg border border-slate-200 px-3 py-2 text-xs"
                />
                <button
                  onClick={handleOcr}
                  disabled={ocrRunning}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
                >
                  {ocrRunning ? "OCR…" : ocrResult ? "Re-run OCR" : "Run OCR"}
                </button>
                <button
                  onClick={handleOcrForce}
                  disabled={ocrRunning}
                  className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                  title="Force re-run even if cached"
                >
                  Force
                </button>
              </div>
            </div>

            {ocrError && (
              <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{ocrError}</div>
            )}

            <div className="mt-4">
              <OcrViewer ocr={ocrResult} imageUrl={hasPreprocessed ? processedUrl : `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`} />
            </div>

            {ocrResult && (
              <div className="mt-3 flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-100 px-2.5 py-1 font-mono text-slate-600">
                  OCR: {ocrResult.elapsed_seconds}s · {ocrResult.raw_boxes.length} boxes
                </span>
                <span className={`rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${ocrResult.fallback_used ? "bg-amber-50 text-amber-700 ring-amber-200" : "bg-emerald-50 text-emerald-700 ring-emerald-200"}`}>
                  {ocrResult.fallback_used ? "fallback/mock" : "engine " + ocrResult.engine_used}
                </span>
                <span className="rounded-full bg-violet-50 px-2.5 py-1 text-violet-700 ring-1 ring-violet-200">
                  triage: {ocrResult.recommended_ocr} → {ocrResult.engine_used}
                </span>
              </div>
            )}
          </div>

          {/* Fusion Section */}
          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage 6 — OCR Fusion & Confidence</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Compare PaddleOCR · Tesseract · TrOCR · Regional → weighted + agreement bonus - disagreement penalty → HIGH/MEDIUM/LOW/CONFLICT
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => handleFusion(false)}
                  disabled={fusionRunning}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
                >
                  {fusionRunning ? "Fusing…" : fusionResult ? "Re-run Fusion" : "Run Fusion"}
                </button>
                <button
                  onClick={() => handleFusion(true)}
                  disabled={fusionRunning}
                  className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                >
                  Force
                </button>
              </div>
            </div>

            {fusionError && (
              <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{fusionError}</div>
            )}

            <div className="mt-4">
              <FusionView fusion={fusionResult} />
            </div>

            {fusionResult && (
              <div className="mt-3 flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-100 px-2.5 py-1 font-mono text-slate-600">
                  Fusion: {fusionResult.elapsed_seconds?.toFixed(2)}s · {fusionResult.fused.reduce((s, p) => s + p.boxes.length, 0)} boxes
                </span>
                <span className={`rounded-full px-2.5 py-1 font-medium ring-1 ${fusionResult.overall_status === "HIGH_CONFIDENCE" ? "bg-emerald-50 text-emerald-700 ring-emerald-200" : fusionResult.overall_status === "CONFLICT" ? "bg-red-50 text-red-700 ring-red-200" : "bg-amber-50 text-amber-700 ring-amber-200"}`}>
                  {fusionResult.overall_status} · {(fusionResult.overall_confidence * 100).toFixed(0)}%
                </span>
              </div>
            )}
          </div>

          {/* Extraction Section */}
          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage 7 — Land Record Extraction</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Hybrid regex + rules + dict + light NLP on fused OCR · {extraction ? `${Object.keys(extraction.fields).length} fields · ${(extraction.overall_confidence * 100).toFixed(0)}% overall` : "no result yet"}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => handleExtract(false)}
                  disabled={extracting}
                  className="rounded-lg bg-teal-600 px-4 py-2 text-sm font-medium text-white hover:bg-teal-700 disabled:opacity-60"
                >
                  {extracting ? "Extracting…" : extraction ? "Re-run Extract" : "Run Extract"}
                </button>
                <button
                  onClick={() => handleExtract(true)}
                  disabled={extracting}
                  className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                >
                  Force
                </button>
              </div>
            </div>

            {extractionError && (
              <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{extractionError}</div>
            )}

            <div className="mt-4">
              <ExtractionTable extraction={extraction} ocrText={fusionResult?.fused.map((p) => p.fused_text).join(" ") || ocrResult?.results.map((r) => r.text).join(" ") || ""} />
            </div>

            {extraction && (
              <p className="mt-3 text-xs text-slate-500">
                Dictionaries: survey/khata/area/mutation/land_type (configurable) · Area units: acre/gunta/hectare/cent/sqft/bigha · Every field has confidence · Inspect OCR → field mapping via table.
              </p>
            )}
          </div>

          {!hasPreprocessed ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <p className="text-sm font-medium text-slate-700">Not yet preprocessed</p>
              <p className="mt-1 text-xs text-slate-500">Click “Run Preprocess” to generate deskewed, denoised, binarized images. Original is preserved.</p>
              <div className="mt-6 flex justify-center">
                <div className="max-w-md rounded-lg border border-slate-200 bg-slate-50 p-4 text-left">
                  <p className="text-xs font-medium text-slate-700">What will happen:</p>
                  <ul className="mt-1 list-disc pl-4 text-xs text-slate-600">
                    <li>PDF pages rendered at 200 DPI via PyMuPDF</li>
                    <li>Orientation (EXIF) + deskew (minAreaRect)</li>
                    <li>FastNlMeans denoise + CLAHE contrast</li>
                    <li>Adaptive Gaussian threshold → binary</li>
                    <li>Saved to <code className="bg-white px-1">data/processed/{"{id}"}/page_*.png</code></li>
                  </ul>
                </div>
              </div>
              {/* Show original file preview if image */}
              {doc.file_type !== ".pdf" && (
                <div className="mx-auto mt-6 max-w-2xl">
                  <p className="mb-2 text-xs font-medium text-slate-600">Original preview</p>
                  <img
                    src={`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`}
                    alt="original"
                    className="max-h-[500px] w-full rounded-lg border border-slate-200 object-contain bg-white p-2"
                    onError={(e) => ((e.target as HTMLImageElement).style.display = "none")}
                  />
                </div>
              )}
            </div>
          ) : (
            <>
              {/* Comparison */}
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-sm font-semibold text-slate-900">
                    Page {currentPage} — Original vs Processed
                  </h2>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-slate-500">Slider</span>
                    <input
                      type="range"
                      min={0}
                      max={100}
                      value={sliderPos}
                      onChange={(e) => setSliderPos(Number(e.target.value))}
                      className="w-32"
                    />
                    <span className="font-mono text-slate-600">{sliderPos}%</span>
                  </div>
                </div>

                <div className="mt-4 grid gap-6 lg:grid-cols-2">
                  <div>
                    <p className="mb-2 text-xs font-medium text-slate-500">Original (preserved)</p>
                    <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-2">
                      <img
                        src={originalUrl}
                        alt={`original page ${currentPage}`}
                        className="max-h-[600px] w-full object-contain"
                        onError={(e) => {
                          const img = e.target as HTMLImageElement;
                          img.src = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`;
                        }}
                      />
                    </div>
                    <p className="mt-1 text-xs text-slate-400">Rendered from upload at 200 DPI, no transforms</p>
                  </div>
                  <div>
                    <p className="mb-2 text-xs font-medium text-slate-500">Processed — best variant ({preprocessResult?.pages?.find((p) => p.page === currentPage)?.selected_variant || "contrast"})</p>
                    <div className="overflow-hidden rounded-lg border border-emerald-200 bg-white p-2">
                      <img
                        src={`${processedUrl}?t=${Date.now()}`}
                        alt={`processed page ${currentPage}`}
                        className="max-h-[600px] w-full object-contain"
                      />
                    </div>
                    <p className="mt-1 text-xs text-slate-400">Adaptive best (scored) — never worse than original. <Link href={`/documents/${id}/debug`} className="font-medium text-emerald-700 underline">Debug: view all 5 variants →</Link></p>
                  </div>
                </div>

                {/* Overlay slider */}
                <div className="mt-6">
                  <p className="mb-2 text-xs font-medium text-slate-600">Overlay comparison (drag slider)</p>
                  <div className="relative h-[400px] overflow-hidden rounded-lg border border-slate-200 bg-slate-100">
                    <img src={processedUrl} alt="processed bg" className="absolute inset-0 h-full w-full object-contain bg-white" />
                    <div
                      className="absolute inset-0 overflow-hidden"
                      style={{ width: `${sliderPos}%`, borderRight: "2px solid #0f172a" }}
                    >
                      <img src={originalUrl} alt="original overlay" className="h-full w-full object-contain bg-slate-50" style={{ width: `${100 * (100 / sliderPos)}%`, maxWidth: "none" }} />
                    </div>
                    <div className="absolute left-2 top-2 rounded bg-slate-900 px-2 py-1 text-xs text-white">Original</div>
                    <div className="absolute right-2 top-2 rounded bg-emerald-600 px-2 py-1 text-xs text-white">Processed</div>
                  </div>
                </div>
              </div>

              {/* Logs */}
              {preprocessResult?.logs && (
                <details className="mt-4 rounded-xl border border-slate-200 bg-white p-4">
                  <summary className="cursor-pointer text-sm font-medium text-slate-700">Processing logs ({preprocessResult.logs.length})</summary>
                  <ul className="mt-2 max-h-60 overflow-auto rounded bg-slate-50 p-3 font-mono text-xs text-slate-600">
                    {preprocessResult.logs.map((l, i) => (
                      <li key={i} className="py-0.5">
                        {l}
                      </li>
                    ))}
                  </ul>
                  {preprocessResult.errors.length > 0 && (
                    <div className="mt-2 rounded bg-red-50 p-2 text-xs text-red-700">
                      Errors: {preprocessResult.errors.join("; ")}
                    </div>
                  )}
                </details>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
