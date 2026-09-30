"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle,
  CircleNotch,
  Clock,
  DotsThreeVertical,
  Eye,
  FileText,
  Trash,
  X,
  XCircle,
} from "@phosphor-icons/react";
import type { Document } from "@/types";
import { getFileUrl, getOriginalImageUrl } from "@/services/api";
import { DocumentThumbnail } from "@/components/documents/DocumentThumbnail";

export function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

export function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    const date = d.toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "Asia/Kolkata",
    });
    let time = d
      .toLocaleTimeString("en-US", {
        hour: "numeric",
        minute: "2-digit",
        hour12: true,
        timeZone: "Asia/Kolkata",
      })
      .toLowerCase();
    return `${date}, ${time}`;
  } catch {
    return iso;
  }
}

function extLabel(fileType: string): string {
  return fileType.replace(".", "").toUpperCase() || "FILE";
}

type StatusMeta = {
  label: string;
  pill: string;
  Icon: typeof CheckCircle;
  spin?: boolean;
};

const statusMeta: Record<string, StatusMeta> = {
  PROCESSING: {
    label: "Processing",
    pill: "bg-[#e3efff] text-[#1a56db]",
    Icon: CircleNotch,
    spin: true,
  },
  UPLOADED: { label: "Uploaded", pill: "bg-[#e3f6e9] text-[#15803d]", Icon: CheckCircle },
  COMPLETED: { label: "Completed", pill: "bg-[#e3f6e9] text-[#15803d]", Icon: CheckCircle },
  REVIEW_REQUIRED: { label: "Queued", pill: "bg-[#fdf0c9] text-[#a16207]", Icon: Clock },
  FAILED: { label: "Failed", pill: "bg-red-100 text-red-700", Icon: XCircle },
};

function StatusPill({ status }: { status: string }) {
  const meta = statusMeta[status] ?? {
    label: status,
    pill: "bg-slate-100 text-slate-600",
    Icon: Clock,
  };
  const Icon = meta.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold ${meta.pill}`}
    >
      <Icon size={15} weight="fill" className={meta.spin ? "animate-spin" : undefined} aria-hidden />
      {meta.label}
    </span>
  );
}

export function DocumentList({
  documents,
  loading,
  onDelete,
  deletingId,
}: {
  documents: Document[];
  loading: boolean;
  onDelete: (doc: Document) => void;
  deletingId?: string | null;
}) {
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [previewDoc, setPreviewDoc] = useState<Document | null>(null);

  // Close the actions menu / preview on Escape so keyboard users can dismiss them.
  useEffect(() => {
    if (!openMenuId && !previewDoc) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpenMenuId(null);
        setPreviewDoc(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openMenuId, previewDoc]);

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" />
        <p className="mt-3 text-sm text-slate-500">Loading documents…</p>
      </div>
    );
  }

  return (
    <section className="overflow-visible rounded-2xl border border-slate-200 bg-white">
      {/* Card header */}
      <div className="flex items-center gap-3 px-5 pb-4 pt-5">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e9f1fa] text-[#0d1f36]">
          <FileText size={22} aria-hidden />
        </span>
        <div className="min-w-0">
          <h2 className="text-[15px] font-bold text-slate-900">Uploaded Documents</h2>
          <p className="text-[13px] text-slate-500">
            {documents.length === 0
              ? "Recently uploaded land record documents"
              : `${documents.length} document${documents.length === 1 ? "" : "s"}`}
          </p>
        </div>
      </div>

      {documents.length === 0 ? (
        <div className="mx-5 mb-5 rounded-xl border border-dashed border-slate-300 bg-slate-50/60 p-10 text-center">
          <p className="text-sm font-medium text-slate-600">No documents yet</p>
          <p className="mt-1 text-xs text-slate-500">
            Upload a PDF or image above. Your files will appear here.
          </p>
        </div>
      ) : (
        <>
          {/* Desktop table — overflow-visible so the row Actions menu is never clipped */}
          <div className="hidden overflow-visible px-5 pb-5 md:block">
            <table className="w-full rounded-xl text-left text-sm ring-1 ring-slate-100">
              <thead>
                <tr className="bg-[#f1f5f9] text-xs font-semibold text-slate-700">
                  <th className="w-10 px-4 py-3">#</th>
                  <th className="px-4 py-3">Preview</th>
                  <th className="px-4 py-3">Filename</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Size</th>
                  <th className="px-4 py-3">Uploaded On</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {documents.map((doc, i) => {
                  // Open the menu upward for the last rows so it never merges under / outside the card.
                  const openUpward = i >= documents.length - 2;
                  return (
                  <tr key={doc.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 text-[13px] text-slate-500">{i + 1}</td>
                    <td className="px-4 py-3">
                      <DocumentThumbnail doc={doc} onPreview={setPreviewDoc} />
                    </td>
                    <td
                      className="max-w-[220px] truncate px-4 py-3 text-[13px] font-medium text-slate-800"
                      title={doc.original_filename}
                    >
                      {doc.original_filename}
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-[#eef2f7] px-2.5 py-1 text-xs font-medium text-slate-600">
                        {extLabel(doc.file_type)}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-[13px] text-slate-600">
                      {formatBytes(doc.file_size)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-[13px] text-slate-600">
                      {formatDate(doc.uploaded_at)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusPill status={doc.status} />
                    </td>
                    <td className="relative px-4 py-3 text-right">
                      <button
                        type="button"
                        aria-label={`Actions for ${doc.original_filename}`}
                        aria-haspopup="menu"
                        aria-expanded={openMenuId === doc.id}
                        onClick={() => setOpenMenuId(openMenuId === doc.id ? null : doc.id)}
                        className="rounded-md p-1.5 text-slate-700 hover:bg-slate-100"
                      >
                        <DotsThreeVertical size={20} weight="bold" aria-hidden />
                      </button>
                      {openMenuId === doc.id && (
                        <>
                          <button
                            type="button"
                            aria-label="Close menu"
                            className="fixed inset-0 z-40 cursor-default bg-transparent"
                            onClick={() => setOpenMenuId(null)}
                          />
                          <div
                            role="menu"
                            className={`absolute right-2 z-50 w-40 overflow-visible rounded-lg border border-slate-200 bg-white py-1 text-left shadow-lg ${
                              openUpward ? "bottom-10" : "top-10"
                            }`}
                          >
                            <Link
                              href={`/documents/${doc.id}`}
                              role="menuitem"
                              className="flex items-center gap-2 px-3 py-2 text-[13px] text-slate-700 hover:bg-slate-50"
                              onClick={() => setOpenMenuId(null)}
                            >
                              <Eye size={16} aria-hidden /> View details
                            </Link>
                            <button
                              type="button"
                              role="menuitem"
                              disabled={deletingId === doc.id}
                              onClick={() => {
                                setOpenMenuId(null);
                                onDelete(doc);
                              }}
                              className="flex w-full items-center gap-2 px-3 py-2 text-[13px] text-red-600 hover:bg-red-50 disabled:opacity-50"
                            >
                              <Trash size={16} aria-hidden />
                              {deletingId === doc.id ? "Deleting…" : "Delete"}
                            </button>
                          </div>
                        </>
                      )}
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="divide-y divide-slate-100 px-5 pb-5 md:hidden">
            {documents.map((doc, i) => (
              <div key={doc.id} className="flex items-center gap-3 py-3">
                <span className="w-5 shrink-0 text-[13px] text-slate-400">{i + 1}</span>
                <DocumentThumbnail doc={doc} onPreview={setPreviewDoc} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-900">
                    {doc.original_filename}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {extLabel(doc.file_type)} · {formatBytes(doc.file_size)} ·{" "}
                    {formatDate(doc.uploaded_at)}
                  </p>
                  <div className="mt-1.5">
                    <StatusPill status={doc.status} />
                  </div>
                </div>
                <div className="flex shrink-0 gap-1">
                  <Link
                    href={`/documents/${doc.id}`}
                    aria-label={`View ${doc.original_filename}`}
                    className="rounded-md p-1.5 text-slate-700 hover:bg-slate-100"
                  >
                    <Eye size={19} aria-hidden />
                  </Link>
                  <button
                    type="button"
                    aria-label={`Delete ${doc.original_filename}`}
                    onClick={() => onDelete(doc)}
                    disabled={deletingId === doc.id}
                    className="rounded-md p-1.5 text-red-600 hover:bg-red-50 disabled:opacity-50"
                  >
                    <Trash size={19} aria-hidden />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Click-on-preview document view */}
      {previewDoc && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Preview ${previewDoc.original_filename}`}
          className="fixed inset-0 z-[60] flex items-center justify-center p-4"
        >
          <button
            type="button"
            aria-label="Close preview"
            onClick={() => setPreviewDoc(null)}
            className="absolute inset-0 cursor-default bg-slate-900/60"
          />
          <div className="relative flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#e9f1fa] text-[#0d1f36]">
                <FileText size={20} aria-hidden />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold text-slate-900">
                  {previewDoc.original_filename}
                </p>
                <p className="text-xs text-slate-500">
                  {extLabel(previewDoc.file_type)} · {formatBytes(previewDoc.file_size)} ·{" "}
                  {formatDate(previewDoc.uploaded_at)}
                </p>
              </div>
              <Link
                href={`/documents/${previewDoc.id}`}
                className="shrink-0 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                View details
              </Link>
              <a
                href={getFileUrl(previewDoc.id)}
                target="_blank"
                rel="noreferrer"
                className="shrink-0 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Open in new tab
              </a>
              <button
                type="button"
                onClick={() => setPreviewDoc(null)}
                aria-label="Close preview"
                className="shrink-0 rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
              >
                <X size={18} weight="bold" aria-hidden />
              </button>
            </div>
            <div className="min-h-[300px] flex-1 overflow-auto bg-slate-100 p-4">
              {previewDoc.file_type.toLowerCase().includes("pdf") ? (
                <iframe
                  key={previewDoc.id}
                  src={getFileUrl(previewDoc.id)}
                  title={`Preview ${previewDoc.original_filename}`}
                  className="h-[65vh] w-full rounded-lg border border-slate-200 bg-white"
                />
              ) : previewDoc.file_type.toLowerCase().includes("tif") ? (
                // Browsers can't render TIFF directly — show the rendered page image instead.
                <img
                  src={getOriginalImageUrl(previewDoc.id, 1)}
                  alt={`Uploaded document ${previewDoc.original_filename}`}
                  className="mx-auto max-h-[65vh] w-auto rounded-lg border border-slate-200 bg-white object-contain"
                  onError={(e) => {
                    (e.currentTarget as HTMLImageElement).style.display = "none";
                  }}
                />
              ) : (
                <img
                  src={getFileUrl(previewDoc.id)}
                  alt={`Uploaded document ${previewDoc.original_filename}`}
                  className="mx-auto max-h-[65vh] w-auto rounded-lg border border-slate-200 bg-white object-contain"
                  onError={(e) => {
                    // Fall back to the rendered page image if the raw file can't display.
                    const img = e.currentTarget as HTMLImageElement;
                    if (!img.dataset.fallback) {
                      img.dataset.fallback = "1";
                      img.src = getOriginalImageUrl(previewDoc.id, 1);
                    }
                  }}
                />
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
