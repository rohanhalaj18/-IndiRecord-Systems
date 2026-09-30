"use client";

import { useState } from "react";
import { FileText } from "@phosphor-icons/react";
import { getFileUrl } from "@/services/api";
import type { Document } from "@/types";

function isPreviewableImage(fileType: string): boolean {
  const ext = fileType.toLowerCase().replace(".", "");
  return ["png", "jpg", "jpeg", "tif", "tiff"].includes(ext);
}

/** Small fixed-size thumbnail for the documents table. Falls back to a file icon.
 * Pass onPreview to make it a clickable button that opens the document view. */
export function DocumentThumbnail({
  doc,
  onPreview,
}: {
  doc: Document;
  onPreview?: (doc: Document) => void;
}) {
  const [failed, setFailed] = useState(false);

  const content =
    !isPreviewableImage(doc.file_type) || failed ? (
      <span className="flex h-10 w-14 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-slate-400">
        <FileText size={20} aria-hidden />
      </span>
    ) : (
      <img
        src={getFileUrl(doc.id)}
        alt=""
        loading="lazy"
        onError={() => setFailed(true)}
        className="h-10 w-14 rounded-md border border-slate-200 bg-slate-50 object-cover"
      />
    );

  if (!onPreview) return content;

  return (
    <button
      type="button"
      onClick={() => onPreview(doc)}
      title={`Preview ${doc.original_filename}`}
      aria-label={`Preview ${doc.original_filename}`}
      className="rounded-md transition hover:ring-2 hover:ring-[#1a56db] hover:ring-offset-1 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1a56db] cursor-pointer"
    >
      {content}
    </button>
  );
}
