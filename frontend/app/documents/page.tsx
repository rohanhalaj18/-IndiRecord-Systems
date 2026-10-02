"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Question, X } from "@phosphor-icons/react";
import { AppShell } from "@/components/layout/AppShell";
import { UploadDropzone } from "@/components/documents/UploadDropzone";
import { BeforeUploadingCard } from "@/components/documents/BeforeUploadingCard";
import { DocumentList } from "@/components/documents/DocumentList";
import { deleteDocument, listDocuments } from "@/services/api";
import type { Document } from "@/types";

export default function DocumentsPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<Document | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [helpOpen, setHelpOpen] = useState(false);

  const fetchDocs = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await listDocuments();
      setDocuments(res.items);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocs();
  }, [fetchDocs]);

  useEffect(() => {
    if (toast) {
      const t = setTimeout(() => setToast(null), 3000);
      return () => clearTimeout(t);
    }
  }, [toast]);

  // Close the delete dialog / help panel on Escape.
  useEffect(() => {
    if (!pendingDelete && !helpOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setPendingDelete(null);
        setHelpOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pendingDelete, helpOpen]);

  const handleUploaded = useCallback((doc: Document) => {
    setDocuments((prev) => [doc, ...prev]);
    setToast(`Uploaded ${doc.original_filename} — starting auto pipeline…`);
    // Auto-redirect to detail with auto=1 so pipeline starts without clicks
    setTimeout(() => router.push(`/documents/${doc.id}?auto=1`), 600);
  }, [router]);

  const confirmDelete = useCallback(async () => {
    const doc = pendingDelete;
    if (!doc) return;
    setPendingDelete(null);
    setDeletingId(doc.id);
    try {
      await deleteDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
      setToast("Document deleted");
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
    } finally {
      setDeletingId(null);
    }
  }, [pendingDelete]);

  const visibleDocuments = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return documents;
    return documents.filter(
      (d) =>
        d.original_filename.toLowerCase().includes(q) ||
        d.id.toLowerCase().includes(q) ||
        d.file_type.toLowerCase().includes(q)
    );
  }, [documents, query]);

  return (
    <AppShell
      active="Documents"
      searchValue={query}
      onSearchChange={setQuery}
      searchPlaceholder="Search filename, document ID, or file type…"
      mainClassName="flex-1 p-6"
    >
          {/* Title row */}
          <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">
                Document Upload
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                Upload land record documents (PDF, JPG, JPEG, PNG, TIFF) to start the
                digitization process.
              </p>
            </div>
            <button
              type="button"
              aria-expanded={helpOpen}
              onClick={() => setHelpOpen((v) => !v)}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Question size={18} weight="bold" aria-hidden />
              Need Help?
            </button>
          </div>

          {helpOpen && (
            <div className="mb-5 rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex items-start justify-between gap-3">
                <h2 className="text-[15px] font-bold text-slate-900">How uploading works</h2>
                <button
                  type="button"
                  onClick={() => setHelpOpen(false)}
                  aria-label="Close help"
                  className="rounded-md p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                >
                  <X size={18} weight="bold" aria-hidden />
                </button>
              </div>
              <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-slate-600">
                <li>Drag &amp; drop a file or click <strong>Browse Files</strong> — one file per upload.</li>
                <li>Accepted formats: PDF, JPG, JPEG, PNG, TIFF, TIF · max 20 MB · empty files rejected.</li>
                <li>After upload you are taken to the document page, where the pipeline (preprocess → triage → OCR → extraction) starts automatically.</li>
                <li>Use the search box above to filter this list by filename, document ID, or file type.</li>
                <li>Click a thumbnail to preview; use the row menu for details or delete.</li>
              </ul>
            </div>
          )}

          {toast && (
            <div role="status" className="mb-4 rounded-lg bg-slate-900 px-4 py-3 text-sm text-white shadow">
              {toast}
            </div>
          )}
          {error && (
            <div className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">
              {error}{" "}
              <button onClick={fetchDocs} className="ml-2 font-medium underline">
                retry
              </button>
            </div>
          )}

          {/* Upload + guidance */}
          <div className="grid gap-5 xl:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 xl:col-span-2">
              <UploadDropzone onUploaded={handleUploaded} />
            </div>
            <BeforeUploadingCard />
          </div>

          {/* Table */}
          <div className="mt-5">
            <DocumentList
              documents={visibleDocuments}
              loading={loading}
              onDelete={setPendingDelete}
              deletingId={deletingId}
            />
          </div>

          {/* Delete confirmation */}
          {pendingDelete && (
            <div
              role="alertdialog"
              aria-modal="true"
              aria-labelledby="delete-doc-title"
              aria-describedby="delete-doc-desc"
              className="fixed inset-0 z-[70] flex items-center justify-center p-4"
            >
              <button
                type="button"
                aria-label="Cancel delete"
                onClick={() => setPendingDelete(null)}
                className="absolute inset-0 cursor-default bg-slate-900/60"
              />
              <div className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
                <h2 id="delete-doc-title" className="text-base font-bold text-slate-900">
                  Delete this document?
                </h2>
                <p id="delete-doc-desc" className="mt-2 truncate text-sm text-slate-600" title={pendingDelete.original_filename}>
                  {pendingDelete.original_filename}
                </p>
                <p className="mt-1 text-sm text-slate-500">
                  The file and its metadata will be permanently removed. This cannot be undone.
                </p>
                <div className="mt-5 flex justify-end gap-2">
                  <button
                    type="button"
                    autoFocus
                    onClick={() => setPendingDelete(null)}
                    className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={confirmDelete}
                    className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </div>
          )}
    </AppShell>
  );
}
