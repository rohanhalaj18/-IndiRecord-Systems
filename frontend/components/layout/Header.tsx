"use client";

import { List, MagnifyingGlass } from "@phosphor-icons/react";

export function Header({
  searchValue = "",
  onSearchChange,
  searchPlaceholder = "Search documents, survey number, village, or owner name…",
  onMenuClick,
  sidebarCollapsed = false,
}: {
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  onMenuClick?: () => void;
  sidebarCollapsed?: boolean;
}) {
  return (
    <header className="sticky top-0 z-10 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
      {/* Sidebar toggle */}
      {onMenuClick && (
        <button
          type="button"
          onClick={onMenuClick}
          aria-expanded={!sidebarCollapsed}
          aria-label={sidebarCollapsed ? "Show sidebar" : "Hide sidebar"}
          title={sidebarCollapsed ? "Show sidebar" : "Hide sidebar"}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
        >
          <List size={20} weight="bold" aria-hidden />
        </button>
      )}
      {/* Search — only rendered on pages that wire up filtering */}
      {onSearchChange && (
        <div className="relative w-full max-w-xl">
          <MagnifyingGlass
            size={18}
            className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
            aria-hidden
          />
          <input
            type="search"
            value={searchValue}
            onChange={(e) => onSearchChange?.(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label="Search documents"
            className="h-10 w-full rounded-lg border border-slate-200 bg-white pl-10 pr-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:outline-none"
          />
        </div>
      )}
    </header>
  );
}
