"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { StatusCard } from "@/components/dashboard/StatusCard";
import { PipelineOverview } from "@/components/dashboard/PipelineOverview";
import { getHealth, type HealthResponse } from "@/services/api";

export default function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    async function fetchHealth() {
      try {
        setLoading(true);
        const data = await getHealth();
        if (!cancelled) {
          setHealth(data);
          setHealthError(null);
        }
      } catch (e: unknown) {
        if (!cancelled) {
          const msg = e instanceof Error ? e.message : "Failed to fetch health";
          setHealthError(msg);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    fetchHealth();
    const id = setInterval(fetchHealth, 15000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  return (
    <AppShell active="Dashboard" mainClassName="flex-1 p-6 lg:p-8">
          {/* Title */}
          <div className="mb-8 flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                Land Record Digitization
              </h1>
              <p className="mt-1 max-w-3xl text-sm text-slate-600">
                AI-powered multimodal pipeline — upload a document, then run preprocessing, triage, Sarvam OCR and Gemini extraction from its detail page.
              </p>
            </div>
            <Link
              href="/documents"
              className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              Upload Document →
            </Link>
          </div>

          {/* Health cards */}
          <div className="grid gap-4 md:grid-cols-3">
            <StatusCard
              title="Backend API"
              status={loading ? "loading" : health ? "ok" : "error"}
              description={
                loading
                  ? "Checking /api/health…"
                  : health
                    ? `${health.service} · v${health.version} · ${health.environment}`
                    : healthError || "Backend unreachable"
              }
              endpoint="/api/health"
            />
            <StatusCard
              title="MongoDB"
              status="ok"
              description="MongoDB documents collection active (Stage 1). Fallback in-memory if DB offline."
              endpoint="mongodb://mongo:27017/land_records"
            />
            <StatusCard
              title="Document Upload"
              status="ok"
              description="POST /api/documents/upload + list/get/delete. Local storage, validated, unique filenames."
              endpoint="/api/documents"
            />
          </div>

          {/* Pipeline */}
          <div className="mt-8">
            <PipelineOverview currentStage={1} />
          </div>

          {/* Stage info */}
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">What&apos;s ready in Stage 1</h2>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
                <li>
                  <code className="rounded bg-slate-100 px-1 py-0.5">POST /api/documents/upload</code> — validated upload (PDF/JPG/PNG/TIFF, 20 MB) with unique storage name
                </li>
                <li>
                  <code className="rounded bg-slate-100 px-1 py-0.5">GET /api/documents</code> /{" "}
                  <code className="rounded bg-slate-100 px-1 py-0.5">GET /api/documents/{"{id}"}</code> /{" "}
                  <code className="rounded bg-slate-100 px-1 py-0.5">DELETE /api/documents/{"{id}"}</code>
                </li>
                <li>MongoDB <code>documents</code> collection + in-memory fallback (offline-friendly tests)</li>
                <li>Security: MIME + extension + size checks, path traversal prevention, sanitized filenames</li>
                <li>
                  Frontend <code>/documents</code> — drag & drop, file picker, client validation, progress bar, doc list with ID/date/status
                </li>
              </ul>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Next — Stage 2</h2>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
                <li>PDF → image conversion + OpenCV preprocessing (deskew, denoising)</li>
                <li>Document triage, language/type/handwriting detection</li>
                <li>OCR router (Printed/Regional/Handwriting) + fusion + confidence scoring</li>
              </ul>
              <p className="mt-3 text-xs text-slate-500">
                No OCR/AI in Stage 1 — upload only. Stages 2–5 remain gated.
              </p>
            </div>
          </div>

          {/* Footer hint */}
          <p className="mt-8 text-center text-xs text-slate-400">
            Prototype — mock data only. No real government API integration. MongoDB + local storage.
          </p>
    </AppShell>
  );
}
