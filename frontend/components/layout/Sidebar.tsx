"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bank,
  ClipboardText,
  FileText,
  House,
  ListChecks,
  ShieldCheck,
  UploadSimple,
} from "@phosphor-icons/react";

const nav = [
  { label: "Dashboard", href: "/", icon: House, stage: null as string | null },
  { label: "Upload", href: "/documents", icon: UploadSimple, stage: null },
  { label: "OCR Pipeline", href: "#", icon: FileText, stage: "Stage 2" },
  { label: "Extraction", href: "#", icon: ListChecks, stage: "Stage 3" },
  { label: "Validation", href: "#", icon: ShieldCheck, stage: "Stage 4" },
  { label: "Review Queue", href: "#", icon: ClipboardText, stage: "Stage 5" },
];

export function Sidebar({ active }: { active?: string }) {
  const pathname = usePathname();
  return (
    <aside className="hidden w-60 shrink-0 flex-col bg-[#0d1f36] lg:flex">
      {/* Brand */}
      <div className="flex h-16 items-center gap-3 px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white text-sm font-extrabold text-[#0d1f36]">
          LR
        </div>
        <div>
          <p className="text-sm font-semibold leading-tight text-white">Land Records</p>
          <p className="text-xs leading-tight text-slate-400">Digitization System</p>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-1 px-3 py-4">
        {nav.map((item) => {
          const Icon = item.icon;
          const isActive = active
            ? item.label === active
            : pathname === item.href ||
              (item.href !== "/" && item.href !== "#" && pathname.startsWith(item.href));
          const content = (
            <div
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                isActive
                  ? "bg-[#e7eefe] font-semibold text-[#0d1f36]"
                  : "font-medium text-slate-300 hover:bg-white/10 hover:text-white"
              }`}
            >
              <Icon size={19} weight={isActive ? "fill" : "regular"} aria-hidden />
              <span className="flex-1">{item.label}</span>
              {item.stage && (
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                    isActive ? "bg-[#0d1f36]/10 text-[#0d1f36]" : "bg-white/10 text-slate-300"
                  }`}
                >
                  {item.stage}
                </span>
              )}
            </div>
          );
          return (
            <div key={item.label}>
              {item.href === "#" ? (
                <div className="cursor-not-allowed opacity-80" title="Coming soon">
                  {content}
                </div>
              ) : (
                <Link href={item.href}>{content}</Link>
              )}
            </div>
          );
        })}
      </nav>

      {/* Govt footer */}
      <div className="space-y-3 p-5">
        <div className="flex items-center gap-2.5">
          <Bank size={30} weight="light" className="shrink-0 text-slate-300" aria-hidden />
          <div>
            <p className="text-xs leading-tight text-slate-300">Department of</p>
            <p className="text-xs font-semibold leading-tight text-white">Revenue</p>
            <p className="text-xs leading-tight text-slate-400">Government of India</p>
          </div>
        </div>
        <p className="text-xs text-slate-500">v1.0.0</p>
      </div>
    </aside>
  );
}
