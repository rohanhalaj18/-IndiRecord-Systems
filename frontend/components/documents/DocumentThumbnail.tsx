"use client";

import { useState } from "react";
import { FileText } from "@phosphor-icons/react";
import { getFileUrl } from "@/services/api";
import type { Document } from "@/types";

function isPreviewableImage(fileType: string): boolean {
  const ext = fileType.toLowerCase().replace(".", "");
  return ["png", "jpg", "jpeg", "tif", "tiff"].includes(ext);
}

/** Small fixed-size thumbnail for the documents table. Falls back to a file icon. */
export function DocumentThumbnail({ doc }: { doc: Document }) {
  const [failed, setFailed] = useState(false);

  if (!isPreviewableImage(doc.file_type) || failed) {
    return (
      <span className="flex h-10 w-14 items-center justify-center rounded-md border border-slate-200 bg-slate-50 text-slate-400">
        <FileText size={20} aria-hidden />
      </span>
    );
  }

  return (
    <img
      src={getFileUrl(doc.id)}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
      className="h-10 w-14 rounded-md border border-slate-200 bg-slate-50 object-cover"
    />
  );
}
