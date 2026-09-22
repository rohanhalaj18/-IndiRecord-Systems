"use client";

const nav = [
  { label: "Dashboard", active: true, hint: "Stage 0" },
  { label: "Upload", active: false, hint: "Stage 1" },
  { label: "OCR Pipeline", active: false, hint: "Stage 2" },
  { label: "Extraction", active: false, hint: "Stage 3" },
  { label: "Validation", active: false, hint: "Stage 4" },
  { label: "Review Queue", active: false, hint: "Stage 5" },
];

export function Sidebar() {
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
          {nav.map((item) => (
            <li key={item.label}>
              <div
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm ${
                  item.active
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <span className={item.active ? "font-medium" : ""}>{item.label}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs ${
                    item.active ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {item.hint}
                </span>
              </div>
            </li>
          ))}
        </ul>
        <div className="mt-6 rounded-lg bg-amber-50 p-3 ring-1 ring-amber-200">
          <p className="text-xs font-medium text-amber-800">Incremental build</p>
          <p className="mt-1 text-xs leading-relaxed text-amber-700">
            Stages 1–5 are gated. No OCR/GIS in Stage 0 — foundation only.
          </p>
        </div>
      </nav>
      <div className="border-t border-slate-200 p-4">
        <p className="text-xs text-slate-400">Mock data only · No gov API</p>
      </div>
    </aside>
  );
}
