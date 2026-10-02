"use client";

import { useState, useMemo } from "react";
import {
  CheckCircle,
  PencilSimple,
  Flag,
  ArrowsCounterClockwise,
  DownloadSimple,
  ShieldCheck,
  WarningCircle,
  XCircle,
  Eye,
  User,
  Sparkle,
  Check,
} from "@phosphor-icons/react";
import type { GeminiExtractionResponse, GeminiField } from "@/types";
import type { HITLReviewResponse, HITLReviewSubmission, HITLFieldAction } from "@/services/api";
import { submitHitlReview } from "@/services/api";

export function HitlReviewStation({
  documentId,
  extraction,
  hitlData,
  onRefreshHitl,
  onFieldSelect,
}: {
  documentId: string;
  extraction: GeminiExtractionResponse | null;
  hitlData: HITLReviewResponse | null;
  onRefreshHitl: () => void;
  onFieldSelect?: (blockIds: string[]) => void;
}) {
  const [reviewerName, setReviewerName] = useState(
    hitlData?.reviewer_name || "Officer R. Sharma"
  );
  const [reviewerDesignation, setReviewerDesignation] = useState(
    hitlData?.reviewer_designation || "Sub-Registrar / Revenue Inspector"
  );
  const [reviewNotes, setReviewNotes] = useState(hitlData?.review_notes || "");
  const [filter, setFilter] = useState<"all" | "needs_review" | "verified" | "corrected">("all");
  const [editingField, setEditingField] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");
  const [editComment, setEditComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Local state for actions before submit
  const [localActions, setLocalActions] = useState<Record<string, HITLFieldAction>>({});

  const fields = useMemo(() => extraction?.fields || [], [extraction]);

  const filteredFields = useMemo(() => {
    return fields.filter((f) => {
      const action = localActions[f.name];
      const isVerified = hitlData?.verified_fields[f.name]?.verified || action?.action === "VERIFIED";
      const isCorrected = Boolean(hitlData?.corrected_fields[f.name]) || action?.action === "CORRECTED";
      const isNeedsReview =
        ["UNCERTAIN", "AMBIGUOUS", "UNREADABLE", "MISSING"].includes(f.status) ||
        (f.value !== null && f.confidence < 0.85);

      if (filter === "needs_review") return isNeedsReview && !isVerified && !isCorrected;
      if (filter === "verified") return isVerified;
      if (filter === "corrected") return isCorrected;
      return true;
    });
  }, [fields, filter, localActions, hitlData]);

  // Handle Verify 1 field
  const handleVerifyField = (field: GeminiField) => {
    setLocalActions((prev) => ({
      ...prev,
      [field.name]: {
        field_name: field.name,
        action: "VERIFIED",
        original_value: field.value,
        comment: "Verified against OCR provenance",
      },
    }));
  };

  // Handle start editing
  const handleStartEdit = (field: GeminiField) => {
    setEditingField(field.name);
    setEditValue(String(field.value || ""));
    setEditComment("");
  };

  // Handle save edit
  const handleSaveEdit = (fieldName: string, originalVal: any) => {
    setLocalActions((prev) => ({
      ...prev,
      [fieldName]: {
        field_name: fieldName,
        action: "CORRECTED",
        original_value: originalVal,
        corrected_value: editValue.trim(),
        comment: editComment.trim() || "Corrected by reviewer",
      },
    }));
    setEditingField(null);
  };

  // Handle Flag field
  const handleFlagField = (field: GeminiField) => {
    setLocalActions((prev) => ({
      ...prev,
      [field.name]: {
        field_name: field.name,
        action: "FLAGGED",
        original_value: field.value,
        comment: "Discrepancy flagged for manual inspection",
      },
    }));
  };

  // Batch verify high-confidence fields (>= 85%)
  const handleBatchVerifyHighConf = () => {
    const updates: Record<string, HITLFieldAction> = { ...localActions };
    fields.forEach((f) => {
      if (f.value !== null && f.confidence >= 0.85 && !updates[f.name]) {
        updates[f.name] = {
          field_name: f.name,
          action: "VERIFIED",
          original_value: f.value,
          comment: "Batch approved high-confidence (>85%) field",
        };
      }
    });
    setLocalActions(updates);
    setMessage({
      type: "success",
      text: "Batch marked high-confidence fields as verified! Click 'Save & Certify' below to persist.",
    });
  };

  // Submit Final Review
  const handleSubmitReview = async (decision: "APPROVED" | "FLAGGED_FOR_REINSPECTION" | "REJECTED") => {
    if (!reviewerName.trim()) {
      setMessage({ type: "error", text: "Please enter your reviewer name before saving." });
      return;
    }

    setSubmitting(true);
    setMessage(null);

    const submission: HITLReviewSubmission = {
      decision,
      reviewer_name: reviewerName.trim(),
      reviewer_designation: reviewerDesignation.trim(),
      review_notes: reviewNotes.trim() || undefined,
      field_actions: Object.values(localActions),
    };

    try {
      await submitHitlReview(documentId, submission);
      setMessage({
        type: "success",
        text: `Review successfully submitted with decision: ${decision}! Record updated.`,
      });
      setLocalActions({});
      onRefreshHitl();
    } catch (e: any) {
      setMessage({ type: "error", text: e.message || "Failed to submit review." });
    } finally {
      setSubmitting(false);
    }
  };

  const status = hitlData?.status || "PENDING_REVIEW";

  return (
    <div className="space-y-6">
      {/* Top Banner & Status Card */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#0d1f36] text-white shadow-md">
              <ShieldCheck size={26} weight="duotone" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-bold text-slate-900">
                  Human-in-the-Loop Review Station
                </h3>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-bold ring-1 ${
                    status === "APPROVED"
                      ? "bg-emerald-50 text-emerald-800 ring-emerald-300"
                      : status === "FLAGGED_FOR_REINSPECTION"
                      ? "bg-amber-50 text-amber-800 ring-amber-300"
                      : status === "REJECTED"
                      ? "bg-rose-50 text-rose-800 ring-rose-300"
                      : "bg-slate-100 text-slate-700 ring-slate-300"
                  }`}
                >
                  {status.replace(/_/g, " ")}
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Official Revenue Department review stage: audit OCR provenance, resolve ambiguities,
                and certify land record integrity.
              </p>
            </div>
          </div>

          {/* Quick Actions */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleBatchVerifyHighConf}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100 transition-colors"
            >
              <CheckCircle size={15} weight="fill" />
              Approve High-Confidence (≥85%)
            </button>
          </div>
        </div>

        {/* Officer Reviewer Credentials */}
        <div className="mt-4 grid grid-cols-1 gap-3 rounded-xl bg-slate-50 p-3.5 sm:grid-cols-2 ring-1 ring-slate-200/70">
          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
              Reviewing Officer Name
            </label>
            <input
              type="text"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-900 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              placeholder="e.g. Officer R. Sharma"
            />
          </div>
          <div>
            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
              Designation / Sub-Registrar Office
            </label>
            <input
              type="text"
              value={reviewerDesignation}
              onChange={(e) => setReviewerDesignation(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-900 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              placeholder="e.g. Sub-Registrar, Belagavi"
            />
          </div>
        </div>
      </div>

      {message && (
        <div
          className={`flex items-center gap-2 rounded-xl p-3 text-xs font-medium ${
            message.type === "success"
              ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
              : "bg-rose-50 text-rose-800 ring-1 ring-rose-200"
          }`}
        >
          {message.type === "success" ? (
            <CheckCircle size={16} weight="fill" className="shrink-0 text-emerald-600" />
          ) : (
            <WarningCircle size={16} weight="fill" className="shrink-0 text-rose-600" />
          )}
          <span>{message.text}</span>
        </div>
      )}

      {/* Field Verification & Review Workspace */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-bold text-slate-900">Extracted Fields Audit & Verification</h4>
            <span className="text-xs text-slate-500">({fields.length} total fields)</span>
          </div>

          {/* Filter Pills */}
          <div className="flex rounded-lg bg-slate-100 p-0.5 text-xs">
            <button
              onClick={() => setFilter("all")}
              className={`rounded-md px-2.5 py-1 font-semibold transition-all ${
                filter === "all" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              All ({fields.length})
            </button>
            <button
              onClick={() => setFilter("needs_review")}
              className={`rounded-md px-2.5 py-1 font-semibold transition-all ${
                filter === "needs_review"
                  ? "bg-amber-100 text-amber-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Needs Review
            </button>
            <button
              onClick={() => setFilter("verified")}
              className={`rounded-md px-2.5 py-1 font-semibold transition-all ${
                filter === "verified"
                  ? "bg-emerald-100 text-emerald-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Verified
            </button>
            <button
              onClick={() => setFilter("corrected")}
              className={`rounded-md px-2.5 py-1 font-semibold transition-all ${
                filter === "corrected"
                  ? "bg-indigo-100 text-indigo-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Corrected
            </button>
          </div>
        </div>

        {/* Fields Verification Table */}
        <div className="mt-4 divide-y divide-slate-100">
          {filteredFields.map((field) => {
            const local = localActions[field.name];
            const isVerified =
              hitlData?.verified_fields[field.name]?.verified || local?.action === "VERIFIED";
            const isCorrected =
              Boolean(hitlData?.corrected_fields[field.name]) || local?.action === "CORRECTED";
            const isFlagged =
              hitlData?.flagged_fields?.includes(field.name) || local?.action === "FLAGGED";
            const isEditing = editingField === field.name;

            const effectiveValue = isCorrected
              ? local?.corrected_value || hitlData?.corrected_fields[field.name]?.corrected
              : field.value;

            return (
              <div
                key={field.name}
                className="group flex flex-col gap-2.5 py-3.5 transition-colors hover:bg-slate-50/70 sm:flex-row sm:items-center sm:justify-between"
              >
                {/* Field metadata */}
                <div className="flex-1 min-w-0 pr-4">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-800">
                      {field.name.replace(/_/g, " ")}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                        field.confidence >= 0.85
                          ? "bg-emerald-50 text-emerald-700"
                          : field.confidence >= 0.6
                          ? "bg-amber-50 text-amber-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {(field.confidence * 100).toFixed(0)}% conf
                    </span>

                    {/* Status badges */}
                    {isVerified && (
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">
                        <Check size={12} weight="bold" /> Verified by Officer
                      </span>
                    )}
                    {isCorrected && (
                      <span className="inline-flex items-center gap-1 rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-bold text-indigo-800">
                        <PencilSimple size={12} weight="bold" /> Corrected by Officer
                      </span>
                    )}
                    {isFlagged && (
                      <span className="inline-flex items-center gap-1 rounded bg-orange-100 px-1.5 py-0.5 text-[10px] font-bold text-orange-800">
                        <Flag size={12} weight="fill" /> Flagged for Inspection
                      </span>
                    )}
                  </div>

                  {/* Value / Edit Form */}
                  {isEditing ? (
                    <div className="mt-2 space-y-2 rounded-lg bg-indigo-50/60 p-3 ring-1 ring-indigo-200">
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={editValue}
                          onChange={(e) => setEditValue(e.target.value)}
                          className="flex-1 rounded-md border border-indigo-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                          placeholder="Enter corrected ground-truth value..."
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(field.name, field.value)}
                          className="rounded-md bg-indigo-600 px-3 py-1 text-xs font-semibold text-white shadow hover:bg-indigo-700"
                        >
                          Apply Correction
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingField(null)}
                          className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Cancel
                        </button>
                      </div>
                      <input
                        type="text"
                        value={editComment}
                        onChange={(e) => setEditComment(e.target.value)}
                        className="w-full rounded-md border border-indigo-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 focus:outline-none"
                        placeholder="Reason for correction (e.g. OCR typo / sub-registrar seal match)..."
                      />
                    </div>
                  ) : (
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                      <span
                        className={`font-semibold ${
                          effectiveValue ? "text-slate-900" : "italic text-slate-400"
                        }`}
                      >
                        {effectiveValue !== null && effectiveValue !== undefined
                          ? String(effectiveValue)
                          : "MISSING / NULL"}
                      </span>
                      {field.evidence && (
                        <span className="text-[11px] text-slate-400">
                          (OCR evidence: &quot;{field.evidence.slice(0, 50)}
                          {field.evidence.length > 50 ? "..." : ""}&quot;)
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {/* Provenance & Review Action Buttons */}
                {!isEditing && (
                  <div className="flex shrink-0 items-center gap-1.5 self-end sm:self-center">
                    {field.source_block_ids?.length > 0 && onFieldSelect && (
                      <button
                        type="button"
                        onClick={() => onFieldSelect(field.source_block_ids)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                        title="View source bounding box on document"
                      >
                        <Eye size={13} />
                        View Box
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => handleVerifyField(field)}
                      className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold shadow-sm transition-colors ${
                        isVerified
                          ? "bg-emerald-600 text-white"
                          : "border border-emerald-300 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                      }`}
                    >
                      <Check size={13} weight="bold" />
                      Verify
                    </button>

                    <button
                      type="button"
                      onClick={() => handleStartEdit(field)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
                    >
                      <PencilSimple size={13} />
                      Edit
                    </button>

                    <button
                      type="button"
                      onClick={() => handleFlagField(field)}
                      className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition-colors ${
                        isFlagged
                          ? "bg-orange-500 text-white"
                          : "border border-slate-200 bg-white text-slate-600 hover:bg-orange-50 hover:text-orange-700"
                      }`}
                      title="Flag for secondary physical inspection"
                    >
                      <Flag size={13} />
                      Flag
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Review Notes & Final Official Certification */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm">
        <h4 className="text-sm font-bold text-slate-900">
          Official Officer Remarks & Decision Sign-off
        </h4>
        <p className="mt-1 text-xs text-slate-500">
          Record statutory remarks before approving this digitized land record into the official
          registry.
        </p>

        <textarea
          rows={3}
          value={reviewNotes}
          onChange={(e) => setReviewNotes(e.target.value)}
          placeholder="e.g. All party identities verified against prior registered sale deed; survey boundaries confirmed with village revenue map..."
          className="mt-3 w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
        />

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <div className="text-xs text-slate-500">
            {Object.keys(localActions).length > 0
              ? `${Object.keys(localActions).length} pending field changes ready to persist`
              : "No pending uncommitted edits"}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleSubmitReview("FLAGGED_FOR_REINSPECTION")}
              className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-bold text-amber-800 shadow-sm hover:bg-amber-100 disabled:opacity-50"
            >
              Flag for Ground Re-survey
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleSubmitReview("REJECTED")}
              className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-bold text-rose-800 shadow-sm hover:bg-rose-100 disabled:opacity-50"
            >
              Reject Document
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleSubmitReview("APPROVED")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-5 py-2 text-xs font-bold text-white shadow-md hover:bg-emerald-700 disabled:opacity-50"
            >
              <ShieldCheck size={16} weight="fill" />
              Certify & Approve Record
            </button>
          </div>
        </div>
      </div>

      {/* Audit Trail Timeline */}
      {hitlData?.audit_trail && hitlData.audit_trail.length > 0 && (
        <div className="rounded-2xl border border-slate-200/90 bg-slate-50/60 p-4 shadow-sm">
          <h5 className="text-xs font-bold uppercase tracking-wider text-slate-600">
            Statutory Audit Trail
          </h5>
          <div className="mt-3 space-y-2">
            {hitlData.audit_trail.map((item, idx) => (
              <div key={idx} className="flex items-start justify-between text-xs text-slate-600">
                <div className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-slate-400"></span>
                  <span className="font-semibold text-slate-800">{item.event}</span>
                  {item.field && <span className="font-mono text-slate-500">({item.field})</span>}
                  {item.by && <span className="text-slate-400">by {item.by}</span>}
                  {item.details && <span className="text-slate-500">— {item.details}</span>}
                  {item.notes && <span className="text-slate-500">— &quot;{item.notes}&quot;</span>}
                </div>
                <span className="font-mono text-[10px] text-slate-400">
                  {new Date(item.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
