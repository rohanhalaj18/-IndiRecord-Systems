"use client";

import Link from "next/link";
import type { Document } from "@/types";

function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleString("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Asia/Kolkata",
    });
  } catch {
    return iso;
  }
}

const statusStyles: Record<string, string> = {
  UPLOADED: "bg-sky-50 text-sky-700 ring-sky-200",
  PROCESSING: "bg-amber-50 text-amber-700 ring-amber-200",
  COMPLETED: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  FAILED: "bg-red-50 text-red-700 ring-red-200",
  REVIEW_REQUIRED: "bg-purple-50 text-purple-700 ring-purple-200",
};

export function DocumentList({
  documents,
  loading,
  onDelete,
  deletingId,
}: {
  documents: Document[];
  loading: boolean;
  onDelete: (id: string) => void;
  deletingId?: string | null;
}) {
  if (loading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <div className="mx-auto h-6 w-6 animate-spin rounded-full border-2 border-slate-300 border-t-slate-900" />
        <p className="mt-3 text-sm text-slate-500">Loading documents…</p>
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
        <p className="text-sm font-medium text-slate-600">No documents yet</p>
        <p className="mt-1 text-xs text-slate-500">Upload a PDF or image above. Your files will appear here with ID, name, date and status.</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <h3 className="text-sm font-semibold text-slate-900">Uploaded Documents</h3>
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">
          {documents.length} total
        </span>
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3 font-medium">Document ID</th>
              <th className="px-4 py-3 font-medium">Filename</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 font-medium">Size</th>
              <th className="px-4 py-3 font-medium">Upload Date</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3 font-medium text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {documents.map((doc) => (
              <tr key={doc.id} className="hover:bg-slate-50/70">
                <td className="px-4 py-3 font-mono text-xs text-slate-600" title={doc.id}>
                  {doc.id.slice(0, 8)}…{doc.id.slice(-4)}
                </td>
                <td className="px-4 py-3">
                  <div className="max-w-[220px] truncate font-medium text-slate-900" title={doc.original_filename}>
                    {doc.original_filename}
                  </div>
                  <div className="truncate text-xs text-slate-500">{doc.filename}</div>
                </td>
                <td className="px-4 py-3">
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-700">{doc.file_type}</span>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{formatBytes(doc.file_size)}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{formatDate(doc.uploaded_at)}</td>
                <td className="px-4 py-3">
                  <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${statusStyles[doc.status] || "bg-slate-100 text-slate-700"}`}>
                    {doc.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="flex justify-end gap-1">
                    <Link
                      href={`/documents/${doc.id}`}
                      className="rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      View
                    </Link>
                    <button
                      onClick={() => onDelete(doc.id)}
                      disabled={deletingId === doc.id}
                      className="rounded-lg px-2.5 py-1 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                    >
                      {deletingId === doc.id ? "Deleting…" : "Delete"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <div className="divide-y divide-slate-100 md:hidden">
        {documents.map((doc) => (
          <div key={doc.id} className="p-4">
            <div className="flex items-start justify-between gap-2">
              <p className="truncate text-sm font-medium text-slate-900">{doc.original_filename}</p>
              <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${statusStyles[doc.status]}`}>
                {doc.status}
              </span>
            </div>
            <p className="mt-1 font-mono text-xs text-slate-500" title={doc.id}>
              ID: {doc.id.slice(0, 12)}…
            </p>
            <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600">
              <span>{doc.file_type}</span>
              <span>·</span>
              <span>{formatBytes(doc.file_size)}</span>
              <span>·</span>
              <span>{formatDate(doc.uploaded_at)}</span>
            </div>
            <div className="mt-3 flex gap-2">
              <Link
                href={`/documents/${doc.id}`}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                View & Preprocess
              </Link>
              <button
                onClick={() => onDelete(doc.id)}
                disabled={deletingId === doc.id}
                className="rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-red-600 ring-1 ring-red-200 hover:bg-red-50"
              >
                {deletingId === doc.id ? "Deleting…" : "Delete"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
