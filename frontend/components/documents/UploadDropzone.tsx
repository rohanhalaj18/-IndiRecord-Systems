"use client";

import { useCallback, useRef, useState } from "react";
import { uploadDocument } from "@/services/api";
import type { Document } from "@/types";

const ACCEPTED_EXTS = [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif"];
const ACCEPTED_MIME = "application/pdf,image/jpeg,image/png,image/tiff,image/jpg";
const MAX_SIZE_MB = 20;
const MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024;

function validateClientFile(file: File): string | null {
  const ext = "." + (file.name.split(".").pop() || "").toLowerCase();
  if (!ACCEPTED_EXTS.includes(ext)) {
    return `Unsupported file type ${ext}. Allowed: ${ACCEPTED_EXTS.join(", ")}`;
  }
  if (file.size > MAX_SIZE_BYTES) {
    return `File too large (${(file.size / 1024 / 1024).toFixed(2)} MB). Max ${MAX_SIZE_MB} MB`;
  }
  if (file.size === 0) return "Empty file not allowed";
  return null;
}

export function UploadDropzone({
  onUploaded,
}: {
  onUploaded: (doc: Document) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return;
      const file = files[0]; // single upload per spec; could extend to multiple
      setError(null);
      setSuccess(null);

      const err = validateClientFile(file);
      if (err) {
        setError(err);
        return;
      }

      setUploading(true);
      setProgress(0);
      try {
        const doc = await uploadDocument(file, (p) => setProgress(p));
        setSuccess(`Uploaded ${doc.original_filename} (${doc.id.slice(0, 8)}…)`);
        onUploaded(doc);
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : String(e);
        setError(msg);
      } finally {
        setUploading(false);
        setProgress(0);
        if (inputRef.current) inputRef.current.value = "";
      }
    },
    [onUploaded]
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      handleFiles(e.dataTransfer.files);
    },
    [handleFiles]
  );

  return (
    <div className="w-full">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => !uploading && inputRef.current?.click()}
        className={`relative flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed bg-white px-6 py-10 text-center transition ${
          dragOver
            ? "border-slate-900 bg-slate-50"
            : "border-slate-300 hover:border-slate-400 hover:bg-slate-50"
        } ${uploading ? "pointer-events-none opacity-60" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_MIME}
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
          disabled={uploading}
        />

        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-900 text-white">
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden
          >
            <path d="M12 16V4M12 4l-4 4M12 4l4 4" />
            <path d="M20 16v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2" />
          </svg>
        </div>

        <p className="mt-4 text-sm font-semibold text-slate-900">
          {uploading ? `Uploading ${progress}%` : "Drag and drop land-record file"}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          or click to browse — PDF, JPG, JPEG, PNG, TIFF · Max {MAX_SIZE_MB} MB
        </p>

        <div className="mt-3 flex flex-wrap justify-center gap-1.5">
          {ACCEPTED_EXTS.map((ext) => (
            <span key={ext} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
              {ext}
            </span>
          ))}
        </div>

        {uploading && (
          <div className="mt-6 h-2 w-full max-w-md overflow-hidden rounded-full bg-slate-200">
            <div
              className="h-full bg-slate-900 transition-all duration-200"
              style={{ width: `${progress}%` }}
            />
          </div>
        )}

        {progress > 0 && uploading && (
          <p className="mt-1 text-xs text-slate-500">{progress}%</p>
        )}
      </div>

      {error && (
        <div className="mt-3 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">
          <span className="font-medium">Upload failed:</span> {error}
        </div>
      )}
      {success && !error && (
        <div className="mt-3 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700 ring-1 ring-emerald-200">
          {success}
        </div>
      )}

      <p className="mt-3 text-xs text-slate-400">
        Security: server validates MIME + extension + size, generates unique filename, prevents path traversal.
        Files never leave local prototype storage.
      </p>
    </div>
  );
}
