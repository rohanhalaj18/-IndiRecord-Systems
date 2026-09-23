"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const nav = [
  { label: "Dashboard", href: "/", hint: "Stage 0" },
  { label: "Upload", href: "/documents", hint: "Stage 1 ✓" },
  { label: "Preprocess", href: "#", hint: "Stage 2 ✓" },
  { label: "Triage", href: "#", hint: "Stage 3 ✓" },
  { label: "OCR", href: "#", hint: "Stage 4 ✓" },
  { label: "Handwriting", href: "/handwriting", hint: "Stage 5 ✓" },
];

export function Sidebar({ active }: { active?: string }) {
  const pathname = usePathname();
  return (
    <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
      <div className="flex h-14 items-center gap-3 border-b border-slate-200 px-6">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-sm font-bold text-white">
          LR
        </div>
        <div>
          <p className="text-sm font-semibold leading-none">Land Records</p>
          <p className="text-xs text-slate-500">Digitization System</p>
        </div>
      </div>
      <nav className="flex-1 p-4">
        <p className="mb-3 px-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Pipeline
        </p>
        <ul className="space-y-1">
          {nav.map((item) => {
            const isActive = active ? item.label === active : pathname === item.href;
            const content = (
              <div
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${
                  isActive ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <span className={isActive ? "font-medium" : ""}>{item.label}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs ${
                    isActive ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {item.hint}
                </span>
              </div>
            );
            return (
              <li key={item.label}>
                {item.href === "#" ? (
                  <div className="cursor-not-allowed opacity-60">{content}</div>
                ) : (
                  <Link href={item.href}>{content}</Link>
                )}
              </li>
            );
          })}
        </ul>
        <div className="mt-6 rounded-lg bg-violet-50 p-3 ring-1 ring-violet-200">
          <p className="text-xs font-medium text-violet-800">Stage 5 — Handwriting TrOCR</p>
          <p className="mt-1 text-xs leading-relaxed text-violet-700">
            Pretrained TrOCR inference live. Fine-tune via <code className="bg-white px-1">scripts/train_trocr.py</code>.
          </p>
        </div>
      </nav>
      <div className="border-t border-slate-200 p-4">
        <p className="text-xs text-slate-400">Mock data only · No gov API</p>
      </div>
    </aside>
  );
}
