"use client";

import { useCallback, useEffect, useState, useRef, useMemo } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowsClockwise,
  ArrowLeft,
  Copy,
  Check,
  DownloadSimple,
  FileText,
  Sparkle,
  SlidersHorizontal,
  ListChecks,
  CheckCircle,
  ShieldCheck,
  Clock,
  WarningCircle,
  Eye,
} from "@phosphor-icons/react";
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
  getHitlStatus,
  type PreprocessResponse,
  type TriageResponse,
  type SarvamOcrResponse,
  type GeminiExtractionResponse,
  type PipelineStatus,
  type HITLReviewResponse,
} from "@/services/api";
import type { Document } from "@/types";
import { TriageTree } from "@/components/triage/TriageTree";
import { DocumentSummaryBar } from "@/components/documents/DocumentSummaryBar";
import { formatBytes, formatDate } from "@/components/documents/DocumentList";
import { docTypeLabel } from "@/components/triage/triageLabels";
import { SarvamViewer } from "@/components/sarvam/SarvamViewer";
import { GeminiExtractionViewer } from "@/components/extraction/GeminiExtractionViewer";
import { HitlReviewStation } from "@/components/hitl/HitlReviewStation";

type ActiveTab = "extraction" | "review" | "ocr" | "preprocessing" | "triage";

export default function DocumentDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const searchParams = useSearchParams();

  const [doc, setDoc] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  // Active workspace tab
  const [activeTab, setActiveTab] = useState<ActiveTab>("extraction");

  // Preprocessing
  const [preprocessing, setPreprocessing] = useState(false);
  const [preprocessResult, setPreprocessResult] = useState<PreprocessResponse | null>(null);
  const [preprocessError, setPreprocessError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [imagesInfo, setImagesInfo] = useState<{
    processed_images: string[];
    original_images: string[];
    pages_processed?: number;
  } | null>(null);
  const [preprocessNonce, setPreprocessNonce] = useState(0);

  // Triage
  const [triaging, setTriaging] = useState(false);
  const [triageResult, setTriageResult] = useState<TriageResponse | null>(null);
  const [triageError, setTriageError] = useState<string | null>(null);

  // OCR
  const [ocrRunning, setOcrRunning] = useState(false);
  const [ocrResult, setOcrResult] = useState<SarvamOcrResponse | null>(null);
  const [ocrError, setOcrError] = useState<string | null>(null);

  // Extraction
  const [extracting, setExtracting] = useState(false);
  const [extraction, setExtraction] = useState<GeminiExtractionResponse | null>(null);
  const [extractionError, setExtractionError] = useState<string | null>(null);

  // Human-in-the-Loop Review
  const [hitlData, setHitlData] = useState<HITLReviewResponse | null>(null);
  const [hitlLoading, setHitlLoading] = useState(false);
  const [hitlError, setHitlError] = useState<string | null>(null);

  // Bounding box highlighting sync
  const [highlightedBlocks, setHighlightedBlocks] = useState<string[]>([]);

  // Pipeline Orchestration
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
      const msg = e instanceof Error ? e.message : String(e);
      const status = (e as { status?: number })?.status;
      if (status === 404 || /404|not found/i.test(msg)) {
        setError(
          "Document not found on the server. Please re-upload the document."
        );
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDoc();
  }, [fetchDoc]);

  // --- Auto Pipeline Execution ---
  const handlePipeline = useCallback(
    async (force = false) => {
      setPipelineRunning(true);
      try {
        const st = await runPipeline(id, { force });
        setPipelineStatus(st);
      } catch (e: unknown) {
        try { setPipelineStatus(await getPipelineStatus(id)); } catch {}
      } finally {
        setPipelineRunning(false);
      }
    },
    [id]
  );

  // Poll while pipeline runs
  useEffect(() => {
    if (!pipelineStatus) return;
    const isRunning =
      pipelineStatus.overall_status === "running" ||
      pipelineStatus.overall_status === "queued";

    if (!isRunning) {
      if (
        pipelineStatus.overall_status === "completed" ||
        pipelineStatus.overall_status === "partial"
      ) {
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
    }, 2500);

    return () => clearInterval(interval);
  }, [pipelineStatus?.overall_status, pipelineStatus?.updated_at, id]);

  // Auto-trigger if ?auto=1 or brand-new document
  useEffect(() => {
    if (pipelineAutoTriggered.current) return;
    if (!doc) return;
    if (pipelineStatus === null) return;

    const autoParam = searchParams.get("auto");
    if (autoParam === "0" || autoParam === "false") return;

    const neverStarted =
      !pipelineStatus || pipelineStatus.overall_status === "not_started";
    const hasPre =
      !!preprocessResult ||
      !!(imagesInfo && imagesInfo.processed_images.length > 0);
    const hasNoResults = !ocrResult && !extraction && !hasPre;
    const explicitAuto = autoParam === "1" || autoParam === "true";

    if ((neverStarted && hasNoResults) || explicitAuto) {
      if (pipelineStatus?.overall_status === "completed" && !explicitAuto) return;
      pipelineAutoTriggered.current = true;
      handlePipeline(false);
    }
  }, [
    doc,
    pipelineStatus,
    preprocessResult,
    imagesInfo,
    ocrResult,
    extraction,
    searchParams,
    handlePipeline,
  ]);

  // Individual Handlers
  const handlePreprocess = async () => {
    setPreprocessing(true);
    setPreprocessError(null);
    try {
      const res = await preprocessDocument(id);
      setPreprocessResult(res);
      setPreprocessNonce(Date.now());
      setImagesInfo({
        processed_images: res.processed_images,
        original_images: res.original_images,
        pages_processed: res.pages_processed,
      });
      setCurrentPage(1);
      setDoc(await getDocument(id));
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
      setTriageResult(await triageDocument(id));
    } catch (e: unknown) {
      setTriageError(e instanceof Error ? e.message : String(e));
    } finally {
      setTriaging(false);
    }
  };

  const handleOcr = async (force = false) => {
    setOcrRunning(true);
    setOcrError(null);
    try {
      setOcrResult(await runOcr(id, force));
    } catch (e: unknown) {
      setOcrError(e instanceof Error ? e.message : String(e));
    } finally {
      setOcrRunning(false);
    }
  };

  const handleExtract = async (force = false) => {
    setExtracting(true);
    setExtractionError(null);
    try {
      setExtraction(await extractFields(id, force));
    } catch (e: unknown) {
      setExtractionError(e instanceof Error ? e.message : String(e));
    } finally {
      setExtracting(false);
    }
  };

  const fetchHitl = useCallback(async () => {
    try {
      setHitlLoading(true);
      const res = await getHitlStatus(id);
      setHitlData(res);
      setHitlError(null);
    } catch (e: unknown) {
      setHitlError(e instanceof Error ? e.message : String(e));
    } finally {
      setHitlLoading(false);
    }
  }, [id]);

  const handleCopyId = async () => {
    try {
      await navigator.clipboard.writeText(id);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 2000);
    } catch {}
  };

  const handleExportJSON = () => {
    const exportData = {
      document: doc,
      triage: triageResult,
      ocr: ocrResult ? { provider: ocrResult.provider, text: ocrResult.concatenated_text } : null,
      extraction: extraction,
      hitl_review: hitlData,
      exported_at: new Date().toISOString(),
    };
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(exportData, null, 2));
    const a = document.createElement("a");
    a.setAttribute("href", dataStr);
    a.setAttribute("download", `land_record_${id.slice(0, 8)}_export.json`);
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  if (loading) {
    return (
      <AppShell mainClassName="flex-1 p-6 lg:p-8">
        <div className="flex h-96 flex-col items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-3 border-indigo-200 border-t-indigo-600" />
          <p className="mt-4 text-sm font-semibold text-slate-700">Loading Document Record…</p>
          <p className="mt-1 text-xs text-slate-400">Retrieving metadata and pipeline outputs</p>
        </div>
      </AppShell>
    );
  }

  if (error || !doc) {
    return (
      <AppShell mainClassName="flex-1 p-6 lg:p-8">
        <div className="mx-auto max-w-lg rounded-2xl border border-red-200 bg-red-50/70 p-6 text-center shadow-sm">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-red-100 text-red-600">
            <WarningCircle size={28} weight="bold" />
          </div>
          <h2 className="mt-3 text-base font-bold text-red-900">Document Unavailable</h2>
          <p className="mt-1 text-xs leading-relaxed text-red-700">{error || "Document not found"}</p>
          <div className="mt-5 flex justify-center gap-3">
            <Link
              href="/documents"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <ArrowLeft size={14} weight="bold" />
              Back to Documents
            </Link>
          </div>
        </div>
      </AppShell>
    );
  }

  const pages = preprocessResult?.pages_processed || imagesInfo?.pages_processed || 1;
  const originalUrl = getOriginalImageUrl(id, currentPage);
  const processedUrl = getProcessedImageUrl(id, currentPage);
  const fileUrl = getFileUrl(id);
  const hasPreprocessed = !!preprocessResult || (imagesInfo && imagesInfo.processed_images.length > 0);

  // Stepper Stage Statuses
  const isPreprocessed = hasPreprocessed;
  const isTriaged = !!triageResult;
  const isOcrDone = !!ocrResult;
  const isExtracted = !!extraction;
  const isHitlDone = hitlData?.status === "APPROVED";
  const isPipelineActive = pipelineRunning || pipelineStatus?.overall_status === "running";

  return (
    <AppShell active="Documents" mainClassName="flex-1 bg-[#F8FAFC] p-4 sm:p-6 lg:p-8">
      {/* Breadcrumb Navigation */}
      <nav aria-label="Breadcrumb" className="mb-3">
        <ol className="flex items-center gap-2 text-xs text-slate-500 font-medium">
          <li>
            <Link href="/documents" className="hover:text-indigo-600 hover:underline">
              Documents
            </Link>
          </li>
          <li className="text-slate-300">/</li>
          <li className="max-w-xs truncate text-slate-900 font-semibold" title={doc.original_filename}>
            {doc.original_filename}
          </li>
        </ol>
      </nav>

      {/* Top Header Card */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="truncate text-xl font-bold tracking-tight text-slate-900">
                {doc.original_filename}
              </h1>
              {extraction?.document_type?.value && (
                <span className="rounded-full bg-indigo-50 px-3 py-0.5 text-xs font-bold text-indigo-700 ring-1 ring-indigo-200">
                  {docTypeLabel(extraction.document_type.value)}
                </span>
              )}
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${
                  doc.status === "COMPLETED" || isExtracted
                    ? "bg-emerald-50 text-emerald-700 ring-emerald-200"
                    : isPipelineActive
                    ? "bg-blue-50 text-blue-700 ring-blue-200 animate-pulse"
                    : "bg-slate-100 text-slate-700 ring-slate-200"
                }`}
              >
                {isPipelineActive ? "PIPELINE RUNNING" : isExtracted ? "DIGITIZED" : doc.status}
              </span>
            </div>

            <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-400">
                ID: {doc.id}
                <button
                  type="button"
                  onClick={handleCopyId}
                  className="rounded p-0.5 hover:bg-slate-100 hover:text-slate-700"
                  title="Copy Document ID"
                >
                  {copiedId ? <Check size={12} className="text-emerald-600" /> : <Copy size={12} />}
                </button>
              </span>
              <span>•</span>
              <span className="uppercase font-semibold tracking-wider text-[11px] text-slate-600">
                {doc.file_type}
              </span>
              <span>•</span>
              <span>{formatBytes(doc.file_size)}</span>
              <span>•</span>
              <span>Uploaded {formatDate(doc.uploaded_at)}</span>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handlePipeline(true)}
              disabled={isPipelineActive}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60 transition"
            >
              <ArrowsClockwise
                size={14}
                weight="bold"
                className={isPipelineActive ? "animate-spin" : undefined}
              />
              {isPipelineActive ? "Processing Pipeline…" : isExtracted ? "Re-run Full Pipeline" : "Run Auto Pipeline"}
            </button>

            <button
              type="button"
              onClick={handleExportJSON}
              disabled={!isExtracted}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50 transition"
              title="Export complete digitized record as JSON"
            >
              <DownloadSimple size={14} weight="bold" />
              Export JSON
            </button>

            <a
              href={fileUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition"
            >
              <FileText size={14} weight="bold" />
              Download Original
            </a>
          </div>
        </div>

        {/* Live Stepper Stage Bar */}
        <div className="mt-5 grid grid-cols-2 gap-2 border-t border-slate-100 pt-4 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { key: "triage" as ActiveTab, label: "1. Ingest & Triage", done: isTriaged, active: activeTab === "triage" },
            { key: "preprocessing" as ActiveTab, label: "2. Adaptive Preprocess", done: isPreprocessed, active: activeTab === "preprocessing" },
            { key: "ocr" as ActiveTab, label: "3. Sarvam DocAI", done: isOcrDone, active: activeTab === "ocr" },
            { key: "extraction" as ActiveTab, label: "4. Gemini Extraction", done: isExtracted, active: activeTab === "extraction" },
            { key: "review" as ActiveTab, label: "5. Officer Review (HITL)", done: isHitlDone, active: activeTab === "review" },
            { key: "review" as ActiveTab, label: "6. Certified Record", done: isExtracted && isHitlDone, active: false },
          ].map((st, i) => (
            <button
              key={i}
              type="button"
              onClick={() => setActiveTab(st.key)}
              className={`flex items-center gap-2 rounded-xl p-2.5 text-left transition ${
                st.active
                  ? "bg-indigo-50/80 ring-1 ring-indigo-200"
                  : "bg-slate-50 hover:bg-slate-100/70"
              }`}
            >
              <div
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                  st.done
                    ? "bg-emerald-600 text-white"
                    : isPipelineActive && i === 3
                    ? "bg-indigo-600 text-white animate-pulse"
                    : "bg-slate-200 text-slate-500"
                }`}
              >
                {st.done ? "✓" : i + 1}
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-slate-800">{st.label}</p>
                <p className="text-[10px] text-slate-400">
                  {st.done ? "Complete" : isPipelineActive && i === 3 ? "Running…" : "Ready"}
                </p>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Main Tab Navigation */}
      <div className="mt-6 flex border-b border-slate-200">
        {[
          { id: "extraction" as ActiveTab, label: "Semantic Extraction", icon: Sparkle },
          { id: "review" as ActiveTab, label: "Officer Verification (HITL)", icon: ShieldCheck },
          { id: "ocr" as ActiveTab, label: "Sarvam OCR Layer", icon: Eye },
          { id: "preprocessing" as ActiveTab, label: "Preprocessing & Variants", icon: SlidersHorizontal },
          { id: "triage" as ActiveTab, label: "Triage & Audit", icon: ListChecks },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition ${
                isActive
                  ? "border-indigo-600 text-indigo-700 bg-white rounded-t-xl"
                  : "border-transparent text-slate-500 hover:text-slate-800 hover:border-slate-300"
              }`}
            >
              <Icon size={16} weight={isActive ? "fill" : "bold"} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* TAB CONTENT AREAS */}
      <div className="mt-4">
        {/* TAB 1: EXTRACTION (Side-by-side Workspace) */}
        {activeTab === "extraction" && (
          <div className="space-y-4">
            {extraction && ocrResult ? (
              <div className="grid gap-6 xl:grid-cols-12">
                {/* Left 6 cols: Document Viewer with Highlighting */}
                <div className="xl:col-span-6">
                  <div className="sticky top-20">
                    <SarvamViewer
                      ocr={ocrResult}
                      imageUrl={hasPreprocessed ? `${processedUrl}?t=${preprocessNonce}` : fileUrl}
                      highlightedBlockIds={highlightedBlocks}
                      onHighlight={setHighlightedBlocks}
                    />
                  </div>
                </div>

                {/* Right 6 cols: Semantic Extraction Table */}
                <div className="xl:col-span-6">
                  <GeminiExtractionViewer
                    extraction={extraction}
                    onFieldHover={(ids) => setHighlightedBlocks(ids || [])}
                    onFieldClick={(ids) => setHighlightedBlocks(ids)}
                  />
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex justify-end gap-2">
                  <button
                    onClick={() => handleExtract(false)}
                    disabled={extracting}
                    className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
                  >
                    {extracting ? "Extracting…" : "Run Gemini Extraction"}
                  </button>
                </div>
                <GeminiExtractionViewer
                  extraction={extraction}
                  onFieldHover={(ids) => setHighlightedBlocks(ids || [])}
                  onFieldClick={(ids) => setHighlightedBlocks(ids)}
                />
              </div>
            )}
          </div>
        )}

        {/* TAB 2: SARVAM OCR INSPECTION */}
        {activeTab === "ocr" && (
          <div className="space-y-4">
            <div className="flex justify-between items-center bg-white p-4 rounded-2xl border border-slate-200">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Sarvam Document AI Layer</h3>
                <p className="text-xs text-slate-500">
                  Full text blocks, exact bounding box coordinates, and complete raw OCR output.
                </p>
              </div>
              <button
                onClick={() => handleOcr(true)}
                disabled={ocrRunning}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
              >
                {ocrRunning ? "Running OCR…" : "Re-run Sarvam OCR"}
              </button>
            </div>

            <SarvamViewer
              ocr={ocrResult}
              imageUrl={hasPreprocessed ? `${processedUrl}?t=${preprocessNonce}` : fileUrl}
              highlightedBlockIds={highlightedBlocks}
              onHighlight={setHighlightedBlocks}
            />
          </div>
        )}

        {/* TAB 3: PREPROCESSING & QUALITY */}
        {activeTab === "preprocessing" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Adaptive Preprocessing Comparison
                </h3>
                <p className="text-xs text-slate-500">
                  Original preserved alongside optimal variant chosen by blind quality scorer.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Link
                  href={`/documents/${id}/debug`}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  View All Debug Variants
                </Link>
                <button
                  onClick={handlePreprocess}
                  disabled={preprocessing}
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
                >
                  {preprocessing ? "Preprocessing…" : "Re-run Preprocessing"}
                </button>
              </div>
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                  Original (Preserved Bit-for-bit)
                </p>
                <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50 p-2">
                  <img
                    src={originalUrl}
                    alt="Original document page"
                    className="max-h-[600px] w-full object-contain"
                    onError={(e) => {
                      const img = e.target as HTMLImageElement;
                      img.src = fileUrl;
                    }}
                  />
                </div>
              </div>

              <div className="rounded-2xl border border-emerald-200 bg-white p-4 shadow-sm">
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-xs font-bold uppercase tracking-wider text-emerald-800">
                    Processed (Best Adaptive Variant)
                  </p>
                  {preprocessResult?.pages?.[0]?.selected_variant && (
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">
                      Variant: {preprocessResult.pages[0].selected_variant}
                    </span>
                  )}
                </div>
                <div className="overflow-hidden rounded-xl border border-emerald-200 bg-white p-2">
                  <img
                    src={`${processedUrl}?t=${preprocessNonce}`}
                    alt="Processed document page"
                    className="max-h-[600px] w-full object-contain"
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: HUMAN-IN-THE-LOOP (HITL) OFFICER VERIFICATION */}
        {activeTab === "review" && (
          <HitlReviewStation
            documentId={id}
            extraction={extraction}
            hitlData={hitlData}
            onRefreshHitl={fetchHitl}
            onFieldSelect={(blockIds) => {
              setHighlightedBlocks(blockIds);
              setActiveTab("ocr");
            }}
          />
        )}

        {/* TAB 5: TRIAGE & AUDIT */}
        {activeTab === "triage" && (
          <div className="space-y-4">
            <DocumentSummaryBar doc={doc} triage={triageResult} />
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex justify-between items-center mb-4">
                <h3 className="text-sm font-bold text-slate-900">Document Triage Hierarchy</h3>
                <button
                  type="button"
                  onClick={handleTriage}
                  disabled={triaging}
                  className="rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {triaging ? "Checking…" : "Re-run Triage"}
                </button>
              </div>
              <TriageTree
                doc={doc}
                triage={triageResult}
                running={triaging}
                onRunTriage={handleTriage}
                onContinue={() => setActiveTab("ocr")}
              />
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
