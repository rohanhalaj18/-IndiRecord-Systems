"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ClipboardText,
  FileText,
  House,
  ListChecks,
  MapPin,
  ShieldCheck,
  UploadSimple,
} from "@phosphor-icons/react";

const nav = [
  { label: "Dashboard", href: "/", icon: House, stage: null as string | null },
  { label: "Documents", href: "/documents", icon: UploadSimple, stage: null },
  { label: "HITL Review", href: "/documents", icon: ShieldCheck, stage: "Stage 5" },
];

export function Sidebar({
  active,
  collapsed = false,
  forceVisible = false,
}: {
  active?: string;
  collapsed?: boolean;
  /** Render even below the lg breakpoint (used by the mobile drawer). */
  forceVisible?: boolean;
}) {
  const pathname = usePathname();
  return (
    <aside
      className={`sticky top-0 h-screen shrink-0 flex-col self-start overflow-hidden bg-[#0d1f36] transition-[width] duration-300 ease-in-out ${
        forceVisible ? "flex" : "hidden lg:flex"
      } ${collapsed ? "w-[76px]" : "w-60"}`}
    >
      {/* Brand */}
      <div className={`flex h-16 shrink-0 items-center gap-3 transition-all duration-300 ${collapsed ? "justify-center px-0" : "px-5"}`}>
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white text-sm font-extrabold text-[#0d1f36]">
          LR
        </div>
        <div
          className={`overflow-hidden whitespace-nowrap transition-all duration-300 ${
            collapsed ? "max-w-0 opacity-0" : "max-w-[180px] opacity-100"
          }`}
        >
          <p className="text-sm font-semibold leading-tight text-white">Land Records</p>
          <p className="text-xs leading-tight text-slate-400">Digitization System</p>
        </div>
      </div>

      {/* Nav */}
      <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto overflow-x-hidden px-3 py-4">
        {nav.map((item) => {
          const Icon = item.icon;
          const isActive = active
            ? item.label === active
            : pathname === item.href ||
              (item.href !== "/" && item.href !== "#" && pathname.startsWith(item.href));
          const content = (
            <div
              title={collapsed ? item.label : undefined}
              className={`flex items-center rounded-lg py-2.5 text-sm transition-all duration-300 ${
                collapsed ? "justify-center px-0" : "gap-3 px-3"
              } ${
                isActive
                  ? "bg-[#e7eefe] font-semibold text-[#0d1f36]"
                  : "font-medium text-slate-300 hover:bg-white/10 hover:text-white"
              }`}
            >
              <Icon size={19} weight={isActive ? "fill" : "regular"} aria-hidden className="shrink-0" />
              <span
                className={`flex-1 overflow-hidden whitespace-nowrap transition-all duration-300 ${
                  collapsed ? "max-w-0 opacity-0" : "max-w-[180px] opacity-100"
                }`}
              >
                {item.label}
              </span>
              {item.stage && !collapsed && (
                <span
                  className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium transition-opacity duration-300 ${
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
                <div className="cursor-not-allowed opacity-80" title={collapsed ? item.label : "Coming soon"}>
                  {content}
                </div>
              ) : (
                <Link href={item.href} title={collapsed ? item.label : undefined}>
                  {content}
                </Link>
              )}
            </div>
          );
        })}

        {!collapsed && (
          <div className="pt-6">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Pipeline Stack
            </p>
            <div className="mt-2 space-y-1.5 px-3 text-xs">
              <div className="flex items-center justify-between rounded-md bg-white/5 px-2.5 py-1.5 text-slate-300">
                <span className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
                  Sarvam DocAI
                </span>
                <span className="font-mono text-[10px] text-slate-400">OCR</span>
              </div>
              <div className="flex items-center justify-between rounded-md bg-white/5 px-2.5 py-1.5 text-slate-300">
                <span className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-indigo-400"></span>
                  Gemini 2.5 Flash
                </span>
                <span className="font-mono text-[10px] text-slate-400">Extract</span>
              </div>
              <div className="flex items-center justify-between rounded-md bg-white/5 px-2.5 py-1.5 text-slate-300">
                <span className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400"></span>
                  Human-in-the-Loop
                </span>
                <span className="font-mono text-[10px] text-slate-400">Verify</span>
              </div>
            </div>
          </div>
        )}
      </nav>

      {/* Govt footer */}
      <div className="mt-auto shrink-0 space-y-3 border-t border-white/10 p-5">
        <div className={`flex items-center gap-2.5 ${collapsed ? "justify-center" : ""}`}>
          <img
            src="/emblem-of-india.svg"
            alt="National Emblem of India"
            className="h-9 w-auto shrink-0 brightness-0 invert"
          />
          <div
            className={`overflow-hidden whitespace-nowrap transition-all duration-300 ${
              collapsed ? "max-w-0 opacity-0" : "max-w-[180px] opacity-100"
            }`}
          >
            <p className="text-xs leading-tight text-slate-300">Department of</p>
            <p className="text-xs font-semibold leading-tight text-white">Revenue</p>
            <p className="text-xs leading-tight text-slate-400">Government of India</p>
          </div>
        </div>
        {!collapsed && <p className="whitespace-nowrap text-xs text-slate-500">v1.0.0</p>}
      </div>
    </aside>
  );
}
