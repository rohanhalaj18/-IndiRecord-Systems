"use client";

import { useCallback, useRef, useState } from "react";
import { FileArrowUp, FolderOpen } from "@phosphor-icons/react";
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
        role="button"
        tabIndex={0}
        aria-label="Upload land record files"
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !uploading) inputRef.current?.click();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        onClick={() => !uploading && inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-6 py-10 text-center transition ${
          dragOver
            ? "border-blue-500 bg-blue-50"
            : "border-blue-300 bg-[#f6fbff] hover:border-blue-400 hover:bg-blue-50/60"
        } ${uploading ? "pointer-events-none opacity-70" : ""}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_MIME}
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
          disabled={uploading}
        />

        <FileArrowUp size={52} weight="light" className="text-[#0d1f36]" aria-hidden />

        <p className="mt-4 text-[15px] font-bold text-slate-900">
          {uploading ? `Uploading ${progress}%` : "Drag and drop land record files here"}
        </p>
        <p className="mt-1 text-[13px] text-slate-500">
          or click to browse from your computer
        </p>

        <button
          type="button"
          disabled={uploading}
          onClick={(e) => {
            e.stopPropagation();
            inputRef.current?.click();
          }}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-[#0e2a4e] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#14365f] disabled:opacity-60"
        >
          <FolderOpen size={18} weight="bold" aria-hidden />
          Browse Files
        </button>

        <p className="mt-5 text-xs text-slate-400">
          Supported formats: PDF, JPG, JPEG, PNG, TIFF, TIF <span className="mx-1">•</span> Max
          size: {MAX_SIZE_MB} MB
        </p>

        <div className="mt-3 flex flex-wrap justify-center gap-2">
          {["PDF", "JPG", "JPEG", "PNG", "TIFF", "TIF"].map((ext) => (
            <span
              key={ext}
              className="rounded-md bg-[#e9f1fa] px-3 py-1 text-xs font-medium text-slate-600"
            >
              {ext}
            </span>
          ))}
        </div>

        {uploading && (
          <div className="mt-6 h-2 w-full max-w-md overflow-hidden rounded-full bg-slate-200">
            <div
              className="h-full bg-[#0e2a4e] transition-all duration-200"
              style={{ width: `${progress}%` }}
            />
          </div>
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
    </div>
  );
}
