"use client";

import { Bell, CaretDown, MagnifyingGlass } from "@phosphor-icons/react";

export function Header({
  searchValue = "",
  onSearchChange,
  searchPlaceholder = "Search documents, survey number, village, or owner name…",
}: {
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
}) {
  return (
    <header className="sticky top-0 z-10 flex h-16 items-center gap-4 border-b border-slate-200 bg-white/90 px-6 backdrop-blur">
      {/* Search */}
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

      <div className="ml-auto flex items-center gap-4">
        {/* Notifications */}
        <button
          type="button"
          aria-label="Notifications"
          className="relative rounded-full p-1.5 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        >
          <Bell size={22} aria-hidden />
        </button>

        {/* User */}
        <button type="button" className="flex items-center gap-2.5 rounded-lg p-1 hover:bg-slate-50">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-500 text-xs font-bold text-white">
            AB
          </span>
          <span className="hidden text-left sm:block">
            <span className="block text-sm font-semibold leading-tight text-slate-900">
              Ashish B.
            </span>
            <span className="block text-xs leading-tight text-slate-500">Record Operator</span>
          </span>
          <CaretDown size={14} className="hidden text-slate-500 sm:block" aria-hidden />
        </button>
      </div>
    </header>
  );
}
