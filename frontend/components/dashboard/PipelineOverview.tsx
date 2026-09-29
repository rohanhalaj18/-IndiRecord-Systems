"use client";

const stages = [
  { id: 0, name: "Foundation", done: true },
  { id: 1, name: "Upload & Preprocess", done: false },
  { id: 2, name: "OCR Pipeline", done: false },
  { id: 3, name: "Extraction", done: false },
  { id: 4, name: "Validation + GIS", done: false },
  { id: 5, name: "Human Review", done: false },
];

export function PipelineOverview({ currentStage = 0 }: { currentStage?: number }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-sm font-semibold text-slate-900">Pipeline Progress</h2>
      <p className="mt-1 text-xs text-slate-500">
        Incremental stages — each independently testable. Upload, preprocessing, triage, OCR and extraction are live; validation and review are next.
      </p>
      <div className="mt-6 flex flex-wrap gap-2">
        {stages.map((s) => {
          const isCurrent = s.id === currentStage;
          const isDone = s.done;
          return (
            <div
              key={s.id}
              className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium ${
                isDone
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : isCurrent
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-500"
              }`}
            >
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/20 text-xs font-bold ring-1 ring-inset ring-black/5">
                {s.id}
              </span>
              {s.name}
              {isDone && <span aria-hidden>✓</span>}
            </div>
          );
        })}
      </div>
      <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-slate-900 transition-all"
          style={{ width: `${((currentStage + 1) / stages.length) * 100}%` }}
        />
      </div>
    </div>
  );
}
