"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Question } from "@phosphor-icons/react";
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
  const [toast, setToast] = useState<string | null>(null);
  const [query, setQuery] = useState("");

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

  const handleUploaded = useCallback((doc: Document) => {
    setDocuments((prev) => [doc, ...prev]);
    setToast(`Uploaded ${doc.original_filename} — starting auto pipeline…`);
    // Auto-redirect to detail with auto=1 so pipeline starts without clicks
    setTimeout(() => router.push(`/documents/${doc.id}?auto=1`), 600);
  }, [router]);

  const handleDelete = useCallback(async (id: string) => {
    if (!confirm("Delete this document? File and metadata will be removed.")) return;
    setDeletingId(id);
    try {
      await deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
      setToast("Document deleted");
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
    } finally {
      setDeletingId(null);
    }
  }, []);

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
    <AppShell active="Upload" searchValue={query} onSearchChange={setQuery} mainClassName="flex-1 p-6">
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
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Question size={18} weight="bold" aria-hidden />
              Need Help?
            </button>
          </div>

          {toast && (
            <div className="mb-4 rounded-lg bg-slate-900 px-4 py-3 text-sm text-white shadow">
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
              onDelete={handleDelete}
              deletingId={deletingId}
            />
          </div>
    </AppShell>
  );
}
