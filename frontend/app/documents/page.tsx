"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
import { UploadDropzone } from "@/components/documents/UploadDropzone";
import { DocumentList } from "@/components/documents/DocumentList";
import { deleteDocument, listDocuments } from "@/services/api";
import type { Document } from "@/types";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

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
    setToast(`Uploaded ${doc.original_filename}`);
  }, []);

  const handleDelete = useCallback(
    async (id: string) => {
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
    },
    []
  );

  return (
    <div className="flex min-h-screen">
      <Sidebar active="Upload" />
      <div className="flex flex-1 flex-col">
        <Header />
        <main className="flex-1 p-6 lg:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Document Upload</h1>
              <p className="mt-1 max-w-2xl text-sm text-slate-600">
                Upload PDF, JPG, JPEG, PNG, TIFF land-record scans. Files are validated, renamed uniquely and stored locally. No OCR in Stage 1.
              </p>
            </div>
            <div className="flex gap-2">
              <Link
                href="/"
                className="rounded-lg bg-white px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
              >
                ← Dashboard
              </Link>
              <button
                onClick={fetchDocs}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              >
                Refresh
              </button>
            </div>
          </div>

          {toast && (
            <div className="mb-4 rounded-lg bg-slate-900 px-4 py-3 text-sm text-white shadow">{toast}</div>
          )}
          {error && (
            <div className="mb-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">
              {error}{" "}
              <button onClick={fetchDocs} className="ml-2 font-medium underline">
                retry
              </button>
            </div>
          )}

          <div className="grid gap-8 lg:grid-cols-5">
            <div className="lg:col-span-2">
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="text-sm font-semibold text-slate-900">Upload land record</h2>
                <p className="mt-1 text-xs text-slate-500">Drag & drop or browse. Server checks MIME, extension and 20 MB limit.</p>
                <div className="mt-4">
                  <UploadDropzone onUploaded={handleUploaded} />
                </div>
                <div className="mt-4 rounded-lg bg-slate-50 p-3">
                  <p className="text-xs font-medium text-slate-700">What happens next?</p>
                  <ul className="mt-1 list-disc pl-4 text-xs text-slate-600">
                    <li>File saved to <code className="bg-white px-1">data/uploads/&lt;uuid&gt;.ext</code></li>
                    <li>Metadata → MongoDB <code className="bg-white px-1">documents</code> (fallback in-memory if DB offline)</li>
                    <li>Status starts as <code className="bg-white px-1">UPLOADED</code> — OCR & validation come in Stages 2–4</li>
                  </ul>
                </div>
              </div>

              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4">
                <p className="text-xs font-semibold text-amber-800">Accepted formats</p>
                <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
                  <span className="rounded bg-white px-2 py-1 text-center font-medium">PDF</span>
                  <span className="rounded bg-white px-2 py-1 text-center">JPG / JPEG</span>
                  <span className="rounded bg-white px-2 py-1 text-center">PNG</span>
                  <span className="rounded bg-white px-2 py-1 text-center">TIFF</span>
                  <span className="rounded bg-white px-2 py-1 text-center">TIF</span>
                  <span className="rounded bg-white px-2 py-1 text-center text-slate-500">20 MB max</span>
                </div>
              </div>
            </div>

            <div className="lg:col-span-3">
              <DocumentList documents={documents} loading={loading} onDelete={handleDelete} deletingId={deletingId} />
              <p className="mt-3 text-center text-xs text-slate-400">
                Document ID is the MongoDB/`uuid` hex. Filename is unique (prevents collisions). Upload date is IST.
              </p>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
