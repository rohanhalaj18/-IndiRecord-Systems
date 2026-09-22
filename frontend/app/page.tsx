"use client";

import { useEffect, useState } from "react";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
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
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex flex-1 flex-col">
        <Header />
        <main className="flex-1 p-6 lg:p-8">
          {/* Title */}
          <div className="mb-8">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              Land Record Digitization
            </h1>
            <p className="mt-1 max-w-3xl text-sm text-slate-600">
              AI-powered multimodal pipeline — Stage 0 foundation. Upload, OCR, extraction and
              validation will appear here in subsequent stages.
            </p>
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
              status="planned"
              description="Configured via docker-compose (mongo:27017). Collections from Stage 1. Native GeoJSON + 2dsphere for GIS."
              endpoint="mongodb://mongo:27017/land_records"
            />
            <StatusCard
              title="Background Jobs"
              status="planned"
              description="Redis/Celery removed for now. Prototype uses sync FastAPI processing. Re-enable via workers stub if needed."
              endpoint="sync — no broker"
            />
          </div>

          {/* Pipeline */}
          <div className="mt-8">
            <PipelineOverview currentStage={0} />
          </div>

          {/* Stage info */}
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">What&apos;s ready in Stage 0</h2>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
                <li>
                  <code className="rounded bg-slate-100 px-1 py-0.5">GET /api/health</code> — liveness
                  probe + OpenAPI at <code className="rounded bg-slate-100 px-1 py-0.5">/docs</code>
                </li>
                <li>FastAPI + Pydantic typed schemas, env-driven config, structured logging</li>
                <li>MongoDB (Motor + PyMongo) connection helper at <code>core/database.py</code></li>
                <li>Storage abstraction (<code>LocalStorage</code> → S3 later)</li>
                <li>Next.js dashboard shell polling health every 15s</li>
                <li>Docker Compose for MongoDB + backend + frontend + pytest harness</li>
              </ul>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Next — Stage 1</h2>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
                <li>
                  <code>POST /api/documents/upload</code> — PDF/image upload with validation, stored in
                  MongoDB <code>documents</code>
                </li>
                <li>PDF → image conversion + OpenCV preprocessing service</li>
                <li>Frontend upload page with preview</li>
                <li>Unit tests on sample documents</li>
              </ul>
              <p className="mt-3 text-xs text-slate-500">
                Stages 2–5 (OCR, extraction, validation, GIS via 2dsphere, human review) remain gated
                behind Stage 1 sign-off. No Redis required.
              </p>
            </div>
          </div>

          {/* Footer hint */}
          <p className="mt-8 text-center text-xs text-slate-400">
            Prototype — mock data only. No real government API integration. MongoDB + local storage.
          </p>
        </main>
      </div>
    </div>
  );
}
