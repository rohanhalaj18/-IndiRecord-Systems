"use client";

export function Header() {
  return (
    <header className="sticky top-0 z-10 flex h-14 items-center justify-between border-b border-slate-200 bg-white/80 px-6 backdrop-blur">
      <div className="flex items-center gap-2 text-sm text-slate-600">
        <span className="hidden sm:inline">Stage 0 — Foundation</span>
        <span className="inline-flex h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
        <span className="text-xs text-slate-500">prototype</span>
      </div>
      <div className="flex items-center gap-3">
        <a
          href="http://localhost:8000/docs"
          target="_blank"
          rel="noreferrer"
          className="text-xs font-medium text-slate-600 hover:text-slate-900"
        >
          API Docs →
        </a>
        <a
          href="http://localhost:8000/api/health"
          target="_blank"
          rel="noreferrer"
          className="rounded-full bg-slate-900 px-3 py-1 text-xs font-medium text-white hover:bg-slate-800"
        >
          /api/health
        </a>
      </div>
    </header>
  );
}
