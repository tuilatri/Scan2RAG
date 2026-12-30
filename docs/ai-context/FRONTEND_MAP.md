# FRONTEND_MAP — Scan2RAG

> **What goes here:** routes → implementing files, key components, UI conventions, lib helpers and state/data patterns.
> Updated for Milestone 3 (React 19 + TypeScript + Vite + Tailwind CSS + Modular shadcn/ui).

## 1. Views & Layout Architecture
| View / Tab | Component File | Description |
|---|---|---|
| Main App Shell | `frontend/src/App.tsx` | App root with chat stream and PDF viewer integration (single view) |
| Header Navigation | `frontend/src/components/layout/navbar.tsx` | Top header with logo, version tag, and backend status |
| Dual-Pane Splitter | `frontend/src/components/layout/split-pane.tsx` | Responsive 2-column flex pane (Chat left, PDF right) with collapse trigger |
| RAG Chat Interface | `frontend/src/components/chat/chat-container.tsx` | Chat stream container with message list, suggestions, and auto-scroll |
| Synchronized PDF Viewer | `frontend/src/components/pdf/pdf-viewer-panel.tsx` | PDF toolbar, canvas iframe, and document metadata summary |
| OCR HITL utilities (internal QA only) | `frontend/src/components/ocr/ocr-review-container.tsx` | Kept for OCR tests and backend workflows; **not exposed as a UI tab** |

## 2. Key Components Directory
- **`src/components/ui/` (Atomic shadcn/ui primitives - 1 file per component):**
  - `button.tsx`: CVA variant buttons (default, secondary, outline, ghost, destructive).
  - `card.tsx`: Card, CardHeader, CardTitle, CardContent, CardFooter.
  - `badge.tsx`: Status tags (default, secondary, outline, destructive).
  - `input.tsx` & `textarea.tsx`: Form inputs with focus-ring styling.
  - `scroll-area.tsx`: Radix UI scroll container.
  - `tabs.tsx`: Radix UI tab navigator.
  - `separator.tsx`: Layout divider.
  - `skeleton.tsx`: Loading shimmer placeholder.
  - `thin-scroll-area.tsx`: Radix ScrollArea wrapper with a 6px thumb, transparent track and no arrow buttons.

- **`src/components/chat/` (Conversational UI):**
  - `chat-container.tsx`: Main chat scroll area and input footer. Empty state is a left-aligned document-style opening block (serif heading, example questions as a quiet hairline list, digitized-corpus line) — see DESIGN.md.
  - `chat-message.tsx`: Document-style Q&A turn (quiet "Câu hỏi"/"Đáp án" labels, hairline turn separators, no avatar/bubble). Provenance meta sits on the answer label row.
  - `chat-input.tsx`: Auto-resizing textarea, `suggestion-strip.tsx` (thin horizontal scroller) and filter switch (label swap + `aria-pressed`, no ON/OFF badge).
  - `citation-list.tsx` & `citation-card.tsx`: Grounded citations as margin notes (1px left margin rule; seal-coloured when selected). Amber warning stays for superseded laws; snippet renders in the serif document voice.
  - `model-badge.tsx`: Quiet mono provenance line derived from the SSE `provider` string (`deterministic_offline`/guards→`tất định`, local→`máy bạn · <model>`, cloud→`<Groq|OpenRouter|Gemini|Cloud> · <model>`) + optional latency on the same line (`tất định · 1,2s`) — never hardcoded.
  - `provider-meta.ts` (123026_02 FC-1): provider classification (`getProviderKind`, `cloudProviderLabel`) extracted from `model-badge.tsx` — one business component per file; helpers live in their own module.
  - `stream-indicator.tsx`: Live SSE status; maps `cloud_failed` / `local_fallback` / `offline` stages from the router to plain Vietnamese labels.

- **`src/components/pdf/` (Document Preview):**
  - `pdf-viewer-panel.tsx`: Metadata, open-tab action and inline iframe canvas; toolbar also carries the **“Đối chiếu VL”** toggle (off by default) that reveals the VL-1.8 comparison panel without hiding the PDF.
  - `pdf-canvas.tsx`: Iframe viewer with page jump (`#page=N`) and text snippet highlight.
  - `pdf-open-tab-button.tsx`: Opens the PDF in a new Chrome tab for the full native toolbar (zoom, fit, rotate, download, print).
  - `document-meta-card.tsx`: Legal validity summary (VBHN 88 priority, TT 105 superseded note).
  - `vl18-evidence-panel.tsx`: Read-only side panel showing the clean PaddleOCR-VL-1.8 transcription of the currently open page (`GET /api/v1/evidence/{document_id}/{page}`); HTML tags are stripped for display and the panel states it does not replace the original citation.
  - `format-evidence-text.ts` (123026_02 FC-2): markup-stripping cleanup extracted from `vl18-evidence-panel.tsx` — one business component per file.

- **`src/components/ocr/` (Human-in-the-Loop Rectification — internal QA, no navigation tab):**
  - `ocr-review-container.tsx`: Master workbench uniting sidebar, editor, and PDF preview.
  - `table-sidebar.tsx` & `table-sidebar-item.tsx`: Filterable list of 111 extracted medical tables.
  - `table-editor-panel.tsx` & `table-cell-editor.tsx`: Editable data table with military score (1-6) validation.
  - `table-diff-viewer.tsx`: Side-by-side comparison (Raw OCR vs VLM Rectified).
  - `table-toolbar.tsx`: Action toolbar (Save & Approve, Revert Raw, Revert Saved).
  - `page-preview-card.tsx`: Original PDF page iframe for visual eye-balling.

## 3. UI Conventions & Design System
- **Style Standard**: Strictly adheres to `impeccable` and `unslop` principles. Visual decisions live in `DESIGN.md` (repo root) — this section is a summary, not a second source of truth.
- **Palette (unslop pass 123026_01)**: warm paper + ink ramp tinted toward the Vietnamese official-document world. Light: background `#faf8f5`, foreground `#25211d`, muted-fg `#696159` (5.73:1), border `#e0dcd6`; primary actions are ink (`#2e2924`), glow-free. One seal accent (`--seal` `#b1402f`, 5.44:1) reserved for the citation margin rule, active citation, links and focus rings. Semantic amber kept only for superseded-law warnings. Dark theme mirrors the ramp in warm graphite (seal `#da654e`); contrast verified numerically (see DESIGN.md).
- **Typography**: UI in system sans stack; document voice (brand wordmark, empty-state heading, citation snippets) in self-hosted EB Garamond variable font (`frontend/public/fonts/`, Vietnamese + latin subsets, Georgia fallback). Minimum text size 11px; figures/meta use mono + `tabular-nums`.
- **Forbidden Patterns**: No purple/neon gradients, no glowing borders, no unnecessary pulsing badges, no excessive title emojis — and no chat-template defaults (avatar+bubble turns, centered greeting hero, English chrome copy, pill-shaped everything).
- **Scrollbars (123026_02)**: every scroll surface uses the themed system — native scrollers carry `.scroll-slim` (6px) or `.scroll-regular` (8px) from `index.css` (muted-ink thumb on transparent track, Firefox + WebKit); Radix regions use the custom thumbs in `ui/scroll-area.tsx` / `ui/thin-scroll-area.tsx` (same colours). Never ship a browser-default scrollbar. Known limit: the scrollbar INSIDE the native PDF-viewer iframe (`pdf-canvas.tsx`) cannot be themed from parent CSS.
- **One component per file (123026_02)**: business components (`chat/`, `pdf/`, `ocr/`, `layout/`) live one-per-file, helpers in their own modules (`provider-meta.ts`, `format-evidence-text.ts`). Documented exception: shadcn `ui/` primitive families stay grouped per file (`Card+CardHeader`, `ScrollArea+ScrollBar`, `Tabs…`) — that grouping IS the family convention in UI_UX_RULES.
- **Responsiveness**: Dual-Pane split on desktop (`>= 1024px`), collapsible full-width pane on mobile/tablet.

## 4. State & Data Patterns
- **`useChatStream` (`src/hooks/use-chat-stream.ts`)**: Custom React hook managing Server-Sent Events (SSE) from `POST /api/v1/query/stream`. Handles `status` event for immediate UI feedback (< 1.0s TTFT), `citations` event after retrieval/rerank (~1.5–3s warm on CPU), token-by-token streaming, and 65s timeout watchdog (65000ms inactivity).
- **`usePdfViewer` (`src/hooks/use-pdf-viewer.ts`)**: Manages active document ID, current page, zoom level, and click-to-sync from chat citations.
- **`useOcrAudit` (`src/hooks/use-ocr-audit.ts`)**: Manages 111 table nodes, active table detail, cell matrix editing, Undo/Redo, and atomic backend saves.
- **`useVl18Evidence` (`src/hooks/use-vl18-evidence.ts`)**: Fetches one page of VL-1.8 comparison text on demand; aborts the request when document/page changes, returns `{content, loading, error}`.
- **`markdown-table-parser.ts` (`src/lib/markdown-table-parser.ts`)**: Bi-directional parser converting between Markdown Table string and 2D Array matrix.
