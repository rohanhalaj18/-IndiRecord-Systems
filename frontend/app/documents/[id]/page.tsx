"use client";

import { useCallback, useEffect, useState, useRef } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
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
  extractFields,
  getExtraction,
  runPipeline,
  getPipelineStatus,
  type PreprocessResponse,
  type TriageResponse,
  type SarvamOcrResponse,
  type GeminiExtractionResponse,
  type PipelineStatus,
} from "@/services/api";
import { PipelineProgress } from "@/components/pipeline/PipelineProgress";
import type { Document } from "@/types";
import { TriageFlow } from "@/components/triage/TriageFlow";
import { SarvamViewer } from "@/components/sarvam/SarvamViewer";
import { GeminiExtractionViewer } from "@/components/extraction/GeminiExtractionViewer";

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
  const [ocrResult, setOcrResult] = useState<SarvamOcrResponse | null>(null);
  const [ocrError, setOcrError] = useState<string | null>(null);

  const [extracting, setExtracting] = useState(false);
  const [extraction, setExtraction] = useState<GeminiExtractionResponse | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);

  const [highlightedBlocks, setHighlightedBlocks] = useState<string[]>([]);

  const searchParams = useSearchParams();
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus | null>(null);
  const [pipelineRunning, setPipelineRunning] = useState(false);
  const pipelineAutoTriggered = useRef(false);

  const fetchDoc = useCallback(async () => {
    try {
      setLoading(true);
      const d = await getDocument(id);
      setDoc(d);
      setError(null);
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
      } catch {}
      try { setTriageResult(await getTriage(id)); } catch {}
      try { setOcrResult(await getOcr(id)); } catch {}
      try { setExtraction(await getExtraction(id)); } catch {}
      try { setPipelineStatus(await getPipelineStatus(id)); } catch {}
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { fetchDoc(); }, [fetchDoc]);

  // --- Auto pipeline: poll status + auto-trigger ---
  const handlePipeline = useCallback(async (force = false) => {
    setPipelineRunning(true);
    try {
      const st = await runPipeline(id, { force });
      setPipelineStatus(st);
    } catch (e: unknown) {
      // still fetch status to show error
      try { setPipelineStatus(await getPipelineStatus(id)); } catch {}
    } finally {
      setPipelineRunning(false);
    }
  }, [id]);

  // Poll while running
  useEffect(() => {
    if (!pipelineStatus) return;
    const isRunning = pipelineStatus.overall_status === "running" || pipelineStatus.overall_status === "queued";
    if (!isRunning) {
      // When pipeline completes, refresh ocr/extraction/images automatically
      if (pipelineStatus.overall_status === "completed" || pipelineStatus.overall_status === "partial") {
        (async () => {
          try { setOcrResult(await getOcr(id)); } catch {}
          try { setExtraction(await getExtraction(id)); } catch {}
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
            setDoc(await getDocument(id));
          } catch {}
        })();
      }
      return;
    }
    const interval = setInterval(async () => {
      try {
        const s = await getPipelineStatus(id);
        setPipelineStatus(s);
      } catch {}
    }, 3000);
    return () => clearInterval(interval);
  }, [pipelineStatus?.overall_status, pipelineStatus?.updated_at, id]);

  // Auto-trigger on mount: default auto, opt-out if ?auto=0 or pipeline already started
  useEffect(() => {
    if (pipelineAutoTriggered.current) return;
    if (!doc) return;
    if (pipelineStatus === null) return; // wait for fetch
    const autoParam = searchParams.get("auto");
    if (autoParam === "0" || autoParam === "false") return;
    const neverStarted = !pipelineStatus || pipelineStatus.overall_status === "not_started";
    const hasPre = !!preprocessResult || !!(imagesInfo && imagesInfo.processed_images.length > 0);
    const hasNoResults = !ocrResult && !extraction && !hasPre;
    const explicitAuto = autoParam === "1" || autoParam === "true";
    if ((neverStarted && hasNoResults) || explicitAuto) {
      if (pipelineStatus?.overall_status === "completed" && !explicitAuto) return;
      pipelineAutoTriggered.current = true;
      handlePipeline(false);
    }
  }, [doc, pipelineStatus, preprocessResult, imagesInfo, ocrResult, extraction, searchParams, handlePipeline]);

  const handlePreprocess = async () => {
    setPreprocessing(true);
    setPreprocessError(null);
    try {
      const res = await preprocessDocument(id);
      setPreprocessResult(res);
      setImagesInfo({ processed_images: res.processed_images, original_images: res.original_images, pages_processed: res.pages_processed });
      setCurrentPage(1);
      setDoc(await getDocument(id));
    } catch (e: unknown) {
      setPreprocessError(e instanceof Error ? e.message : String(e));
    } finally { setPreprocessing(false); }
  };

  const handleTriage = async () => {
    setTriaging(true);
    setTriageError(null);
    try { setTriageResult(await triageDocument(id)); }
    catch (e: unknown) { setTriageError(e instanceof Error ? e.message : String(e)); }
    finally { setTriaging(false); }
  };

  const handleOcr = async (force = false) => {
    setOcrRunning(true);
    setOcrError(null);
    try { setOcrResult(await runOcr(id, force)); }
    catch (e: unknown) { setOcrError(e instanceof Error ? e.message : String(e)); }
    finally { setOcrRunning(false); }
  };

  const handleExtract = async (force = false) => {
    setExtracting(true);
    setExtractionError(null);
    try { setExtraction(await extractFields(id, force)); }
    catch (e: unknown) { setExtractionError(e instanceof Error ? e.message : String(e)); }
    finally { setExtracting(false); }
  };

  if (loading) {
    return (
      <AppShell mainClassName="flex-1 p-8"><div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" /><p className="mt-3 text-center text-sm text-slate-500">Loading document…</p></AppShell>
    );
  }
  if (error || !doc) {
    return (
      <AppShell mainClassName="flex-1 p-8"><div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{error || "Not found"}</div><Link href="/documents" className="mt-4 inline-block text-sm text-slate-600 hover:text-slate-900">← Back to documents</Link></AppShell>
    );
  }

  const pages = preprocessResult?.pages_processed || imagesInfo?.pages_processed || 1;
  const originalUrl = getOriginalImageUrl(id, currentPage);
  const processedUrl = getProcessedImageUrl(id, currentPage);
  const hasPreprocessed = !!preprocessResult || (imagesInfo && imagesInfo.processed_images.length > 0);

  return (
    <AppShell active="Upload" mainClassName="flex-1 p-6 lg:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div>
              <Link href="/documents" className="text-xs text-slate-500 hover:text-slate-700">← Back to documents</Link>
              <h1 className="mt-1 text-xl font-semibold text-slate-900">{doc.original_filename}</h1>
              <p className="mt-1 text-xs font-mono text-slate-500">ID: {doc.id} · {doc.file_type} · {(doc.file_size / 1024).toFixed(1)} KB · {new Date(doc.uploaded_at).toLocaleString("en-IN")}</p>
            </div>
            <div className="flex gap-2">
              <a href={getOriginalImageUrl(id, 1)} target="_blank" rel="noreferrer" className="rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50">Original file</a>
              <button onClick={handlePreprocess} disabled={preprocessing} className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60">{preprocessing ? "Preprocessing…" : hasPreprocessed ? "Re-run Preprocess" : "Run Preprocess"}</button>
            </div>
          </div>

          {preprocessError && <div className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{preprocessError}</div>}
          {preprocessResult && <div className="mb-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800 ring-1 ring-emerald-200">✓ Preprocessed {preprocessResult.pages_processed} page(s) in {preprocessResult.elapsed_seconds}s — status: {preprocessResult.status}</div>}

          <PipelineProgress status={pipelineStatus} autoRunning={pipelineRunning} onRunPipeline={(f) => handlePipeline(!!f)} />

          <div className="mb-6 rounded-xl border border-violet-200 bg-violet-50 px-4 py-3">
            <p className="text-xs font-bold uppercase tracking-wider text-violet-800">Stage Pipeline — SARVAM OCR + GEMINI</p>
            <p className="mt-1 font-mono text-xs text-violet-700">DOCUMENT → PREPROCESSING → <b>SARVAM OCR</b> → RAW OCR OUTPUT → <b>GEMINI</b> → FIELD EXTRACTION → NORMALIZATION → CONFIDENCE → VALIDATION</p>
            <p className="mt-1 text-xs text-violet-600">OCR is visible-text only. Semantic field understanding is Gemini&apos;s job. Never hallucinate missing fields.</p>
          </div>

          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Document Triage (optional)</h2>
                <p className="mt-1 text-xs text-slate-500">Language/type/quality/orientation — informational, not routing OCR (only Sarvam now).</p>
              </div>
              <button onClick={handleTriage} disabled={triaging} className="rounded-lg bg-violet-600 px-5 py-2 text-sm font-medium text-white hover:bg-violet-700 disabled:opacity-60">{triaging ? "Triaging…" : triageResult ? "Re-run Triage" : "Run Triage"}</button>
            </div>
            {triageError && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{triageError}</div>}
            <div className="mt-4"><TriageFlow doc={doc} triage={triageResult} /></div>
          </div>

          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage — Sarvam OCR (sole provider)</h2>
                <p className="mt-1 text-xs text-slate-500">Visible text + bbox + confidence preserved. Raw response stored in <code className="bg-slate-100 px-1">ocr_results</code>. No field understanding here.</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => handleOcr(false)} disabled={ocrRunning} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-60">{ocrRunning ? "Running Sarvam…" : ocrResult ? "Re-run Sarvam OCR" : "Run Sarvam OCR"}</button>
                <button onClick={() => handleOcr(true)} disabled={ocrRunning} className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50">Force</button>
              </div>
            </div>
            {ocrError && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{ocrError}</div>}
            <div className="mt-4">
              <SarvamViewer ocr={ocrResult} imageUrl={hasPreprocessed ? processedUrl : `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`} highlightedBlockIds={highlightedBlocks} onHighlight={setHighlightedBlocks} />
            </div>
            <p className="mt-3 text-xs text-slate-500">API: <code className="bg-slate-100 px-1">POST /api/documents/{"{id}"}/ocr</code> → <code className="bg-slate-100 px-1">GET /api/documents/{"{id}"}/ocr</code> + <code className="bg-slate-100 px-1">GET /ocr/raw</code> (debug).</p>
          </div>

          <div className="mb-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Stage — Gemini Semantic Field Extraction</h2>
                <p className="mt-1 text-xs text-slate-500">Document type (RTC/MUTATION/SURVEY_SKETCH/UNKNOWN) → fields depend on type → evidence + source_block_ids → confidence (ocr/gemini/system) → click field highlights box on image.</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => handleExtract(false)} disabled={extracting} className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60">{extracting ? "Extracting…" : extraction ? "Re-run Extract" : "Run Gemini Extract"}</button>
                <button onClick={() => handleExtract(true)} disabled={extracting} className="rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50">Force</button>
              </div>
            </div>
            {extractionError && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{extractionError}</div>}
            <div className="mt-4">
              {extraction && ocrResult ? (
                <div className="grid gap-6 xl:grid-cols-5">
                  <div className="xl:col-span-3">
                    <SarvamViewer ocr={ocrResult} imageUrl={hasPreprocessed ? processedUrl : `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`} highlightedBlockIds={highlightedBlocks} onHighlight={setHighlightedBlocks} />
                  </div>
                  <div className="xl:col-span-2">
                    <GeminiExtractionViewer extraction={extraction} onFieldHover={(ids) => setHighlightedBlocks(ids || [])} onFieldClick={(ids) => setHighlightedBlocks(ids)} />
                  </div>
                </div>
              ) : (
                <GeminiExtractionViewer extraction={extraction} onFieldHover={(ids) => setHighlightedBlocks(ids || [])} onFieldClick={(ids) => setHighlightedBlocks(ids)} />
              )}
            </div>
            <p className="mt-3 text-xs text-slate-500">API: <code className="bg-slate-100 px-1">POST /api/documents/{"{id}"}/extract</code> (sends stored Sarvam OCR to Gemini) → <code className="bg-slate-100 px-1">GET /api/documents/{"{id}"}/extraction</code> → stored in <code className="bg-slate-100 px-1">extracted_land_records</code> + <code className="bg-slate-100 px-1">ocr_results</code> + <code className="bg-slate-100 px-1">validation_results</code>. Never lose raw OCR if Gemini fails.</p>
          </div>

          {!hasPreprocessed ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <p className="text-sm font-medium text-slate-700">Not yet preprocessed</p>
              <p className="mt-1 text-xs text-slate-500">Click &quot;Run Preprocess&quot; to generate adaptive variants. Original preserved.</p>
            </div>
          ) : (
            <>
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="text-sm font-semibold text-slate-900">Page {currentPage} — Original vs Processed</h2>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-slate-500">Slider</span>
                    <input type="range" min={0} max={100} value={sliderPos} onChange={(e) => setSliderPos(Number(e.target.value))} className="w-32" />
                    <span className="font-mono text-slate-600">{sliderPos}%</span>
                  </div>
                </div>
                <div className="mt-4 grid gap-6 lg:grid-cols-2">
                  <div>
                    <p className="mb-2 text-xs font-medium text-slate-500">Original (preserved)</p>
                    <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-2">
                      <img src={originalUrl} alt={`original page ${currentPage}`} className="max-h-[600px] w-full object-contain" onError={(e) => { const img = e.target as HTMLImageElement; img.src = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/documents/${id}/file`; }} />
                    </div>
                  </div>
                  <div>
                    <p className="mb-2 text-xs font-medium text-slate-500">Processed — best variant</p>
                    <div className="overflow-hidden rounded-lg border border-emerald-200 bg-white p-2">
                      <img src={`${processedUrl}?t=${Date.now()}`} alt={`processed page ${currentPage}`} className="max-h-[600px] w-full object-contain" />
                    </div>
                  </div>
                </div>
              </div>
            </>
          )}
    </AppShell>
  );
}
