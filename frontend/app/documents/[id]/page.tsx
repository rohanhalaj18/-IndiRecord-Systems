"use client";

import { useCallback, useEffect, useState, useRef } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { ArrowsClockwise, ArrowRight, List } from "@phosphor-icons/react";
import { AppShell } from "@/components/layout/AppShell";
import {
  getDocument,
  preprocessDocument,
  getOriginalImageUrl,
  getProcessedImageUrl,
  getFileUrl,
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
import { TriageTree } from "@/components/triage/TriageTree";
import { DocumentSummaryBar } from "@/components/documents/DocumentSummaryBar";
import { DocumentPreviewPanel } from "@/components/documents/DocumentPreviewPanel";
import { formatBytes, formatDate } from "@/components/documents/DocumentList";
import {
  docTypeLabel,
  triageSummaryLine,
} from "@/components/triage/triageLabels";
import { SarvamViewer } from "@/components/sarvam/SarvamViewer";
import { GeminiExtractionViewer } from "@/components/extraction/GeminiExtractionViewer";

function fieldValue(fields: { name: string; value: unknown }[], names: string[]): string | null {
  const found = fields.find((f) => names.includes(f.name.toLowerCase()));
  if (!found || found.value === null || found.value === undefined) return null;
  const s = String(found.value).trim();
  return s || null;
}

function buildSummary(
  doc: Document,
  triage: TriageResponse | null,
  extraction: GeminiExtractionResponse | null
): string {
  if (extraction && extraction.fields.length > 0) {
    const type = docTypeLabel(extraction.document_type?.value);
    const village = fieldValue(extraction.fields, ["village", "village_name", "grama"]);
    const survey = fieldValue(extraction.fields, ["survey_number", "survey_no"]);
    const needsReview = extraction.fields.filter((f) =>
      ["UNCERTAIN", "UNREADABLE", "AMBIGUOUS", "MISSING"].includes(f.status)
    ).length;
    let s = `${type} detected${village ? ` for land in ${village}` : ""}${survey ? ` (survey ${survey})` : ""}.`;
    s += ` ${extraction.fields.length} fields extracted${needsReview > 0 ? `, ${needsReview} need review` : ""}.`;
    return s;
  }
  if (triage) return `${triageSummaryLine(triage)} Ready for OCR.`;
  return "Upload complete. Run triage to check this document before processing.";
}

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
  // Bumped only when preprocessing (re)runs — the processed image URL is keyed
  // on it so it doesn't refetch on unrelated re-renders (e.g. field hover).
  const [preprocessNonce, setPreprocessNonce] = useState(0);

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

  // Bumped by "View Full Logs" to switch the preview panel to its Logs tab.
  const [logsTabKey, setLogsTabKey] = useState(0);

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
      const msg = e instanceof Error ? e.message : String(e);
      const status = (e as { status?: number })?.status;
      if (status === 404 || /404|not found/i.test(msg)) {
        setError("Document not found on the server — it was uploaded while the database was unreachable (in-memory only) and a restart wiped it. Please re-upload the document.");
      } else {
        setError(msg);
      }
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
      setPreprocessNonce(Date.now());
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

  const scrollTo = (elementId: string) => {
    document.getElementById(elementId)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const handleViewLogs = () => {
    setLogsTabKey((k) => k + 1);
    scrollTo("preview-panel");
  };

  if (loading) {
    return (
      <AppShell mainClassName="flex-1 p-8"><div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" /><p className="mt-3 text-center text-sm text-slate-500">Loading document…</p></AppShell>
    );
  }
  if (error || !doc) {
    return (
      <AppShell mainClassName="flex-1 p-8"><div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{error || "Not found"}</div><div className="mt-4 flex gap-4 text-sm"><Link href="/documents" className="text-slate-600 hover:text-slate-900">← Back to documents</Link><Link href="/upload" className="font-medium text-slate-900 hover:underline">Re-upload →</Link></div></AppShell>
    );
  }

  const pages = preprocessResult?.pages_processed || imagesInfo?.pages_processed || 1;
  const originalUrl = getOriginalImageUrl(id, currentPage);
  const processedUrl = getProcessedImageUrl(id, currentPage);
  const fileUrl = getFileUrl(id);
  const hasPreprocessed = !!preprocessResult || (imagesInfo && imagesInfo.processed_images.length > 0);

  const logs: string[] = [];
  if (preprocessResult && preprocessResult.logs.length > 0) logs.push(...preprocessResult.logs);
  if (triageResult) logs.push(`Triage completed in ${triageResult.elapsed_seconds}s.`);
  if (ocrResult) logs.push(`OCR completed: ${ocrResult.total_blocks} blocks in ${ocrResult.elapsed_seconds}s.`);
  if (extraction) logs.push(`Extraction completed in ${extraction.elapsed_seconds}s.`);
  if (pipelineStatus) logs.push(`Pipeline status: ${pipelineStatus.overall_status}.`);

  return (
    <AppShell active="Upload" mainClassName="flex-1 bg-[#F7F9FC] p-4 sm:p-6 lg:p-8">
          {/* Header */}
          <nav aria-label="Breadcrumb">
            <ol className="flex min-w-0 flex-wrap items-center gap-1.5 text-[12px] text-slate-500">
              <li>
                <Link href="/documents" className="hover:text-slate-700 hover:underline">
                  Documents
                </Link>
              </li>
              <li aria-hidden className="text-slate-300">/</li>
              <li className="min-w-0 max-w-56 truncate">
                <span aria-current="false" className="hover:text-slate-700">{doc.original_filename}</span>
              </li>
              <li aria-hidden className="text-slate-300">/</li>
              <li aria-current="page" className="font-medium text-slate-700">
                Document Triage
              </li>
            </ol>
          </nav>
          <div className="mt-2 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-[#0F1B2D]">
                Document Triage
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                Check what was detected before processing the document.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleViewLogs}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
              >
                <List size={16} weight="regular" aria-hidden />
                View Full Logs
              </button>
              <button
                type="button"
                onClick={handleTriage}
                disabled={triaging}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]"
              >
                <ArrowsClockwise size={16} weight="regular" aria-hidden className={triaging ? "animate-spin" : undefined} />
                {triaging ? "Running…" : "Re-run Triage"}
              </button>
              <button
                type="button"
                onClick={() => scrollTo("ocr-section")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F1B2D] px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB] focus-visible:ring-offset-2"
              >
                Continue to OCR
                <ArrowRight size={16} weight="bold" aria-hidden />
              </button>
            </div>
          </div>

          {preprocessError && <div className="mb-4 mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{preprocessError}</div>}
          {triageError && <div className="mb-4 mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">{triageError}</div>}
          {preprocessResult && preprocessResult.elapsed_seconds > 0 && <div className="mb-4 mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800 ring-1 ring-emerald-200">Preprocessed {preprocessResult.pages_processed} page(s) in {preprocessResult.elapsed_seconds}s — status: {preprocessResult.status}</div>}

          {/* Summary */}
          <div className="mt-4">
            <DocumentSummaryBar doc={doc} triage={triageResult} />
            <p className="mt-2 font-mono text-[11px] text-slate-400">
              ID: {doc.id} · {doc.file_type} · {formatBytes(doc.file_size)} · {formatDate(doc.uploaded_at)}
            </p>
          </div>

          {/* Pipeline status */}
          {(pipelineStatus || pipelineRunning) && (
            <div className="mt-4">
              <PipelineProgress status={pipelineStatus} autoRunning={pipelineRunning} onRunPipeline={(f) => handlePipeline(!!f)} />
            </div>
          )}

          {/* Workspace */}
          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <div className="min-w-0 xl:col-span-2">
              <TriageTree doc={doc} triage={triageResult} running={triaging} onRunTriage={handleTriage} onContinue={() => scrollTo("ocr-section")} />
            </div>
            <div id="preview-panel" className="min-w-0 scroll-mt-20">
              <DocumentPreviewPanel
                pages={pages}
                currentPage={currentPage}
                onPageChange={setCurrentPage}
                imageUrl={hasPreprocessed ? `${processedUrl}?t=${preprocessNonce}` : fileUrl}
                thumbUrls={Array.from({ length: Math.max(pages, 1) }, (_, i) => getOriginalImageUrl(id, i + 1))}
                downloadUrl={fileUrl}
                ocrText={ocrResult?.concatenated_text ?? null}
                logs={logs}
                summary={buildSummary(doc, triageResult, extraction)}
                focusLogsKey={logsTabKey}
              />
            </div>
          </div>

          {/* Processing stages — existing functionality, kept below the triage workspace */}
          <div className="mt-8">
            <h2 className="text-base font-semibold text-[#0F1B2D]">Processing</h2>
            <p className="mt-0.5 text-[13px] text-slate-500">
              Preprocessing, OCR and extraction for this document.
            </p>
          </div>

          {!hasPreprocessed ? (
            <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <p className="text-sm font-medium text-slate-700">Not yet preprocessed</p>
              <p className="mt-1 text-xs text-slate-500">Preprocessing generates print-ready variants. Original preserved.</p>
              <button onClick={handlePreprocess} disabled={preprocessing} className="mt-4 rounded-lg bg-[#0F1B2D] px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60">{preprocessing ? "Preprocessing…" : "Run Preprocess"}</button>
            </div>
          ) : (
            <div className="mt-4 rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-semibold text-[#0F1B2D]">Page {currentPage} — Original vs Processed</h3>
                <div className="flex items-center gap-2">
                  <Link href={`/documents/${id}/debug`} className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50">
                    Preprocessing debug
                  </Link>
                  <button onClick={handlePreprocess} disabled={preprocessing} className="rounded-lg bg-[#0F1B2D] px-4 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60">{preprocessing ? "Preprocessing…" : "Re-run Preprocess"}</button>
                </div>
              </div>
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <div>
                  <p className="mb-2 text-xs font-medium text-slate-500">Original (preserved)</p>
                  <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-2">
                    <img src={originalUrl} alt={`original page ${currentPage}`} className="max-h-[600px] w-full object-contain" onError={(e) => { const img = e.target as HTMLImageElement; img.src = fileUrl; }} />
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-xs font-medium text-slate-500">Processed — best variant</p>
                  <div className="overflow-hidden rounded-lg border border-emerald-200 bg-white p-2">
                    <img src={`${processedUrl}?t=${preprocessNonce}`} alt={`processed page ${currentPage}`} className="max-h-[600px] w-full object-contain" />
                  </div>
                </div>
              </div>
            </div>
          )}

          <div id="ocr-section" className="mb-8 mt-4 scroll-mt-20 rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-[#0F1B2D]">OCR</h3>
                <p className="mt-1 text-xs text-slate-500">Visible text with bounding boxes and confidence.</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => handleOcr(false)} disabled={ocrRunning} className="rounded-lg bg-[#0F1B2D] px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60">{ocrRunning ? "Running OCR…" : ocrResult ? "Re-run OCR" : "Run OCR"}</button>
                <button onClick={() => handleOcr(true)} disabled={ocrRunning} title="Re-run even if a result already exists" className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">Force</button>
              </div>
            </div>
            {ocrError && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{ocrError}</div>}
            <div className="mt-4">
              <SarvamViewer ocr={ocrResult} imageUrl={hasPreprocessed ? `${processedUrl}?t=${preprocessNonce}` : fileUrl} highlightedBlockIds={highlightedBlocks} onHighlight={setHighlightedBlocks} />
            </div>
          </div>

          <div className="mb-8 rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-[#0F1B2D]">Field Extraction</h3>
                <p className="mt-1 text-xs text-slate-500">Document type, fields with evidence, and confidence. Selecting a field highlights it on the image.</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => handleExtract(false)} disabled={extracting} className="rounded-lg bg-[#0F1B2D] px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60">{extracting ? "Extracting…" : extraction ? "Re-run Extract" : "Run Extract"}</button>
                <button onClick={() => handleExtract(true)} disabled={extracting} title="Re-run even if a result already exists" className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">Force</button>
              </div>
            </div>
            {extractionError && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{extractionError}</div>}
            <div className="mt-4">
              {extraction && ocrResult ? (
                <div className="grid gap-6 xl:grid-cols-5">
                  <div className="xl:col-span-3">
                    <SarvamViewer ocr={ocrResult} imageUrl={hasPreprocessed ? `${processedUrl}?t=${preprocessNonce}` : fileUrl} highlightedBlockIds={highlightedBlocks} onHighlight={setHighlightedBlocks} />
                  </div>
                  <div className="xl:col-span-2">
                    <GeminiExtractionViewer extraction={extraction} onFieldHover={(ids) => setHighlightedBlocks(ids || [])} onFieldClick={(ids) => setHighlightedBlocks(ids)} />
                  </div>
                </div>
              ) : (
                <GeminiExtractionViewer extraction={extraction} onFieldHover={(ids) => setHighlightedBlocks(ids || [])} onFieldClick={(ids) => setHighlightedBlocks(ids)} />
              )}
            </div>
          </div>
    </AppShell>
  );
}
