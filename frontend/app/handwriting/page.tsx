"use client";

import { useState, useCallback } from "react";
import Link from "next/link";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
import { apiBase } from "@/services/api";

type HandwritingResult = {
  text: string;
  confidence: number;
  model: string;
  engine: string;
  language: string;
};

type ModelInfo = {
  model_name: string;
  device: string;
  available: boolean;
  fallback: boolean;
  error?: string | null;
};

export default function HandwritingPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [language, setLanguage] = useState("en");
  const [result, setResult] = useState<HandwritingResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);

  const fetchModelInfo = useCallback(async () => {
    try {
      const res = await fetch(`${apiBase}/api/ocr/handwriting/info`);
      if (res.ok) setModelInfo(await res.json());
    } catch {}
  }, []);

  // Fetch on mount
  useState(() => {
    fetchModelInfo();
  });

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] || null;
    setFile(f);
    setResult(null);
    setError(null);
    if (f) {
      const url = URL.createObjectURL(f);
      setPreview(url);
    } else {
      setPreview(null);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0] || null;
    if (f) {
      setFile(f);
      setResult(null);
      setError(null);
      setPreview(URL.createObjectURL(f));
    }
  };

  const runTrocr = async () => {
    if (!file) {
      setError("Please select an image first");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${apiBase}/api/ocr/handwriting?language=${encodeURIComponent(language)}`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        const text = await res.text();
        try {
          const j = JSON.parse(text);
          throw new Error(j.detail || text);
        } catch {
          throw new Error(text || `Failed ${res.status}`);
        }
      }
      const data: HandwritingResult = await res.json();
      setResult(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen">
      <Sidebar active="Handwriting" />
      <div className="flex flex-1 flex-col">
        <Header />
        <main className="flex-1 p-6 lg:p-8">
          <div className="mb-6">
            <h1 className="text-2xl font-semibold tracking-tight">Handwritten OCR — TrOCR</h1>
            <p className="mt-1 max-w-3xl text-sm text-slate-600">
              Stage 5 — Pretrained TrOCR inference for line crops. Upload a handwritten line, run <code className="rounded bg-slate-100 px-1">microsoft/trocr-base-handwritten</code> (replaceable via <code className="bg-slate-100 px-1">TROCR_MODEL_NAME</code>), get text + confidence. No fine-tune yet — see <code className="bg-slate-100 px-1">scripts/train_trocr.py</code>.
            </p>
          </div>

          {/* Model info */}
          <div className="mb-4 rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Model</p>
              <button onClick={fetchModelInfo} className="text-xs text-slate-500 hover:text-slate-700">
                Refresh
              </button>
            </div>
            {modelInfo ? (
              <div className="mt-2 flex flex-wrap gap-2 text-xs">
                <span className="rounded-full bg-slate-900 px-2.5 py-1 text-white">{modelInfo.model_name}</span>
                <span className={`rounded-full px-2.5 py-1 ring-1 ${modelInfo.available ? "bg-emerald-50 text-emerald-700 ring-emerald-200" : "bg-amber-50 text-amber-700 ring-amber-200"}`}>
                  {modelInfo.available ? "available" : "fallback mock"} · {modelInfo.device}
                </span>
                {modelInfo.fallback && <span className="rounded-full bg-amber-100 px-2.5 py-1 text-amber-800">Using mock (torch not loaded or offline)</span>}
                {modelInfo.error && <span className="rounded bg-red-50 px-2 py-1 text-red-700">{modelInfo.error.slice(0, 120)}</span>}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">Loading model info…</p>
            )}
            <p className="mt-2 text-xs text-slate-500">
              Replaceable: fine-tune to <code className="bg-slate-100 px-1">models/trocr-handwriting-landrecords</code> then set <code className="bg-slate-100 px-1">TROCR_MODEL_NAME</code> in <code className="bg-slate-100 px-1">.env</code> — no code change.
            </p>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Upload */}
            <div className="rounded-xl border border-slate-200 bg-white p-6">
              <h2 className="text-sm font-semibold">1. Upload handwritten line crop</h2>
              <p className="mt-1 text-xs text-slate-500">One line per image, PNG/JPG/TIFF, deskewed via Stage 2 ideal. Or use full page — service will auto-detect lines.</p>

              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={onDrop}
                onClick={() => document.getElementById("hw-input")?.click()}
                className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-8 text-center hover:bg-white"
              >
                <input id="hw-input" type="file" accept="image/*" className="hidden" onChange={onFileChange} />
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-900 text-white">✎</div>
                <p className="mt-3 text-sm font-medium">Drop crop or click to browse</p>
                <p className="text-xs text-slate-500">PNG · JPG · TIFF · BMP</p>
              </div>

              {file && (
                <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="text-xs font-medium">{file.name} · {(file.size / 1024).toFixed(1)} KB</p>
                  {preview && <img src={preview} alt="preview" className="mt-2 max-h-40 w-full rounded border bg-white object-contain p-2" />}
                </div>
              )}

              <div className="mt-4 flex items-center gap-2">
                <label className="text-xs font-medium">Language</label>
                <select value={language} onChange={(e) => setLanguage(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
                  <option value="en">en — Latin</option>
                  <option value="hi">hi — Devanagari</option>
                  <option value="kn">kn — Kannada</option>
                  <option value="ta">ta — Tamil</option>
                  <option value="te">te — Telugu</option>
                  <option value="gu">gu — Gujarati</option>
                  <option value="bn">bn — Bengali</option>
                  <option value="ml">ml — Malayalam</option>
                  <option value="mr">mr — Devanagari</option>
                  <option value="pa">pa — Gurmukhi</option>
                </select>
                <button
                  onClick={runTrocr}
                  disabled={!file || loading}
                  className="ml-auto rounded-lg bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {loading ? "Running TrOCR…" : "Run TrOCR →"}
                </button>
              </div>

              {error && <div className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-red-200">{error}</div>}
            </div>

            {/* Result */}
            <div className="rounded-xl border border-slate-200 bg-white p-6">
              <h2 className="text-sm font-semibold">2. Prediction</h2>
              {!result ? (
                <div className="mt-4 rounded-lg border border-dashed border-slate-300 p-8 text-center">
                  <p className="text-sm text-slate-500">No prediction yet</p>
                  <p className="mt-1 text-xs text-slate-400">Upload then Run TrOCR. Preserves raw output, confidence 0-1, model trocr.</p>
                </div>
              ) : (
                <div className="mt-4 space-y-4">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">Recognized Text</p>
                    <p className="mt-2 rounded bg-white p-3 font-mono text-sm leading-relaxed text-slate-900 shadow-sm">{result.text || "(empty)"}</p>
                  </div>

                  <div className="grid grid-cols-3 gap-3">
                    <div className="rounded-lg border bg-white p-3 text-center">
                      <p className="text-xs text-slate-500">Confidence</p>
                      <p className={`mt-1 text-lg font-bold ${result.confidence > 0.7 ? "text-emerald-600" : result.confidence > 0.4 ? "text-amber-600" : "text-red-600"}`}>
                        {(result.confidence * 100).toFixed(0)}%
                      </p>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-200">
                        <div className="h-full bg-slate-900" style={{ width: `${result.confidence * 100}%` }} />
                      </div>
                    </div>
                    <div className="rounded-lg border bg-white p-3 text-center">
                      <p className="text-xs text-slate-500">Model</p>
                      <p className="mt-1 font-mono text-xs font-semibold">{result.model}</p>
                      <p className="text-xs text-slate-500">{result.engine}</p>
                    </div>
                    <div className="rounded-lg border bg-white p-3 text-center">
                      <p className="text-xs text-slate-500">Language</p>
                      <p className="mt-1 text-sm font-semibold">{result.language}</p>
                    </div>
                  </div>

                  <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                    <p className="font-medium">Raw output preserved</p>
                    <p className="mt-1">Do not assume correct — low confidence → human review (Stage 6). Model replaceable via <code className="bg-white px-1">TROCR_MODEL_NAME</code>.</p>
                    <pre className="mt-2 overflow-auto rounded bg-white p-2 font-mono text-xs">{JSON.stringify(result, null, 2)}</pre>
                  </div>
                </div>
              )}

              <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-3">
                <p className="text-xs font-medium">Pipeline</p>
                <p className="mt-1 font-mono text-xs leading-relaxed text-slate-600">
                  Document → Preprocessed (Stage 2) → Line Detection (dilation 40×3) → Crop (pad 2%) → TrOCR (Processor + VisionEncoderDecoder) → Text + Confidence
                </p>
              </div>

              <div className="mt-3 flex gap-2">
                <Link href="/documents" className="rounded-lg bg-white px-4 py-2 text-xs font-medium ring-1 ring-slate-200 hover:bg-slate-50">
                  ← Documents
                </Link>
                <Link href="/documents" className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800">
                  Try with uploaded doc
                </Link>
              </div>
            </div>
          </div>

          <div className="mt-6 rounded-xl border border-amber-200 bg-amber-50 p-4">
            <p className="text-xs font-semibold text-amber-800">Dataset for fine-tune (future)</p>
            <p className="mt-1 text-xs text-amber-700">
              Structure <code className="bg-white px-1">data/handwriting/train/images + labels.tsv</code> — see <code className="bg-white px-1">docs/handwriting_dataset.md</code> and run <code className="bg-white px-1">python scripts/train_trocr.py --validate-only</code> then <code className="bg-white px-1">--dry-run</code>. Do not auto-train (expensive).
            </p>
          </div>
        </main>
      </div>
    </div>
  );
}
