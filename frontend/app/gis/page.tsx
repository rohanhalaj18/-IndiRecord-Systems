"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { ArrowLeft, ShieldCheck } from "@phosphor-icons/react";
import Link from "next/link";

export default function GISPage() {
  const router = useRouter();

  useEffect(() => {
    const timer = setTimeout(() => {
      router.push("/documents");
    }, 1200);
    return () => clearTimeout(timer);
  }, [router]);

  return (
    <AppShell active="Documents" mainClassName="flex-1 bg-[#F8FAFC] p-8">
      <div className="mx-auto mt-12 max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
          <ShieldCheck size={32} weight="duotone" />
        </div>
        <h2 className="mt-4 text-base font-bold text-slate-900">GIS Feature Decommissioned</h2>
        <p className="mt-2 text-xs leading-relaxed text-slate-500">
          The GIS Cadastral feature has been replaced by the official{" "}
          <strong className="text-slate-800">Human-in-the-Loop (HITL) Review Station</strong> directly
          following Gemini extraction.
        </p>
        <p className="mt-4 text-[11px] font-mono text-slate-400">Redirecting to Documents...</p>
        <Link
          href="/documents"
          className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-[#0d1f36] px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-slate-800"
        >
          <ArrowLeft size={14} />
          Go to Documents Now
        </Link>
      </div>
    </AppShell>
  );
}
