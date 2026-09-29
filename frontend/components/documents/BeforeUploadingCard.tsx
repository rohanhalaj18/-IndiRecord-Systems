"use client";

import {
  CheckCircle,
  Database,
  FileText,
  Notebook,
  ShieldCheck,
} from "@phosphor-icons/react";

const items = [
  {
    icon: CheckCircle,
    iconClass: "text-emerald-600",
    title: "Use clear and readable scans",
    subtitle: "Ensure text and details are visible.",
  },
  {
    icon: FileText,
    iconClass: "text-[#0d1f36]",
    title: "Supported formats",
    subtitle: "PDF, JPG, JPEG, PNG, TIFF, TIF (Max 20 MB per file)",
  },
  {
    icon: ShieldCheck,
    iconClass: "text-[#0d1f36]",
    title: "Files are automatically checked",
    subtitle: "for file type, size and security.",
  },
  {
    icon: Database,
    iconClass: "text-[#0d1f36]",
    title: "Each file is given a unique name",
    subtitle: "and stored securely.",
  },
];

export function BeforeUploadingCard() {
  return (
    <aside className="rounded-2xl border border-slate-200/70 bg-[#edf3fb] p-5">
      <div className="flex items-center gap-2.5">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#dbe7f7] text-[#0d1f36]">
          <Notebook size={20} weight="regular" aria-hidden />
        </span>
        <h2 className="text-[15px] font-bold text-slate-900">Before Uploading</h2>
      </div>

      <ul className="mt-5 space-y-5">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.title} className="flex items-start gap-3">
              <Icon
                size={26}
                weight="fill"
                className={`mt-0.5 shrink-0 ${item.iconClass}`}
                aria-hidden
              />
              <div>
                <p className="text-sm font-medium leading-snug text-slate-900">{item.title}</p>
                <p className="mt-0.5 text-[13px] leading-snug text-slate-500">{item.subtitle}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
