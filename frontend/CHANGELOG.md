# Frontend Changelog

History of UI changes to `frontend/`. Newest entries at the top.
Add a new entry (date, scope, details) with every frontend change so the team
has a reviewable history.

---

## 2026-09-24 — Removed notification bell + profile chip from topbar

**Scope:** `components/layout/Header.tsx` only (applies to all pages using the
shared Header: Dashboard, Upload, Document detail, Handwriting).

**Changed files:**

- `components/layout/Header.tsx`
  - Removed the notification `Bell` button and the user profile chip
    (AB avatar, "Ashish B.", "Record Operator", `CaretDown`) — not needed.
  - Removed now-unused `Bell` / `CaretDown` Phosphor imports.
  - Topbar now shows the document search input only; search props
    (`searchValue` / `onSearchChange` / `searchPlaceholder`) unchanged.

**Verification:** `npx tsc --noEmit` clean.

---

## 2026-09-24 — Document Upload UI redesign to reference mockup + Phosphor icons

**Scope:** Upload page shell and components only. No backend/API changes.
Upload, list, delete, preprocess, triage logic untouched.

**Icon pack:** added `@phosphor-icons/react@2.1.10` (`frontend/package.json`).
All new/updated components use Phosphor icons; old inline SVGs removed.

**Changed files:**

- `components/layout/Sidebar.tsx`
  - Dark navy sidebar (`#0d1f36`) per mockup; active item light-blue pill (`#e7eefe`).
  - Nav reset to mockup labels: Dashboard, Upload, OCR Pipeline (Stage 2),
    Extraction (Stage 3), Validation (Stage 4), Review Queue (Stage 5).
    Future stages render as disabled items (same as before).
  - Icons: `House`, `UploadSimple`, `FileText`, `ListChecks`, `ShieldCheck`,
    `ClipboardText` (Phosphor).
  - Footer replaced with Dept. of Revenue / Government of India block + `v1.0.0`
    (uses `Bank` icon placeholder — swap with the custom `EmblemOfIndia`
    component from `stash@{0}` if preferred).
- `components/layout/Header.tsx`
  - Rebuilt as mockup topbar: search input (`MagnifyingGlass`), notification
    `Bell` button, user chip (AB avatar, "Ashish B.", "Record Operator",
    `CaretDown`).
  - New optional props `searchValue` / `onSearchChange` / `searchPlaceholder`.
    Without props it renders an uncontrolled input (backward compatible).
  - Removed hardcoded `localhost:8000` API-Docs/health links (were prod-unsafe).
- `app/documents/page.tsx`
  - Layout matches mockup: title row with `Need Help?` (`Question` icon),
    2-col grid (dropzone card + Before Uploading card), full-width
    Uploaded Documents table below.
  - Header search wired to client-side filter (filename, id, file type).
  - Removed old Dashboard/Refresh buttons, "What happens next" and
    "Accepted formats" boxes (superseded by `BeforeUploadingCard`).
  - Page background `#f2f5f9`.
- `components/documents/UploadDropzone.tsx`
  - Mockup styling: light-blue dashed dropzone, `FileArrowUp` hero icon,
    navy `Browse Files` button (`FolderOpen` icon), format pills
    (PDF/JPG/JPEG/PNG/TIFF/TIF).
  - Added keyboard access (`role="button"`, Enter/Space) and `aria-label`.
  - Validation, XHR progress, error/success handling unchanged.
- `components/documents/BeforeUploadingCard.tsx` (new)
  - Right-side guidance card: 4 rows (clear scans / supported formats /
    auto-checked / unique names) with `CheckCircle`, `FileText`,
    `ShieldCheck`, `Database` icons.
- `components/documents/DocumentThumbnail.tsx` (new)
  - 56×40 table thumbnail via `GET /api/documents/{id}/file` for image types;
    `FileText` icon tile fallback for PDFs and load errors.
- `components/documents/DocumentList.tsx`
  - Table rebuilt per mockup: `#`, Preview, Filename, Type, Size,
    Uploaded On, Status, Actions. Header tint `#f1f5f9`.
  - Status pills remapped: Processing (blue + spinning `CircleNotch`),
    Uploaded/Completed (green `CheckCircle`), Queued (amber `Clock`;
    backend `REVIEW_REQUIRED` displays as "Queued"), Failed (red `XCircle`).
  - View/Delete buttons replaced by `DotsThreeVertical` dropdown menu
    (`Eye` View details, `Trash` Delete). Props (`documents`, `loading`,
    `onDelete`, `deletingId`) unchanged.
  - Date format changed to mockup style: `23 Sept 2026, 7:44 pm` (IST).
  - Card header now has file icon tile + `View All Documents →` link.
  - Mobile keeps stacked cards (thumbnail + pill + view/delete icon buttons).
- `app/layout.tsx`, `app/globals.css`
  - Global background `#f2f5f9` to match mockup canvas.

**Verification:** `npx tsc --noEmit` clean, `npm run lint` clean (only
pre-existing `no-img-element` warnings), `npm run build` succeeds (6 routes).

**Notes / follow-ups:**
- `stash@{0}` ("local frontend changes before pull 2026-09-24") still holds the
  pre-pull WIP (`BeforeUploadingCard.tsx`, `DocumentThumbnail.tsx`,
  `EmblemOfIndia.tsx`, Sidebar/Header edits). Those files were recreated here
  post-pull; apply/pop the stash only if the old variants are still needed
  (expect conflicts — prefer these versions).
- Bell, avatar dropdown, and `Need Help?` are decorative (no handlers yet).
- `View All Documents →` links to `/documents` (dedicated all-documents view
  not built yet).
- Thumbnails use plain `<img>` like existing viewers (backend hosts images;
  `next/image` would need `remotePatterns` config).
