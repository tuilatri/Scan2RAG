# DESIGN — Scan2RAG

> Durable visual decisions, documented from the built UI (not a wishlist). Details go in
> `docs/ai-context/UI_UX_RULES.md` and `FRONTEND_MAP.md`; this file holds the decisions.
> Last revised: unslop pass 123026_01 (2026-12-30), owner-approved direction.

## Visual world
A state document reading room — warm paper, ink, and a seal-stamp red. The chrome stays quiet
(neutrals + ink) and the richness lives in the product itself: the evidence snippet and the PDF
page it points to. Character: chuẩn mực, hồ sơ, tĩnh lặng.

## Tokens (source: frontend/src/index.css)
Light (warm paper):
- `--background: #faf8f5` · `--card: #fbfaf8` · `--muted: #eeebe7` · `--border: #e0dcd6`
- `--foreground: #25211d` (15.08:1 on background) · `--muted-foreground: #696159` (5.73:1)
- `--primary: #2e2924` ink actions with `--primary-foreground: #faf8f4` (13.57:1) — buttons carry no hue
- `--seal: #b1402f` (5.44:1) — ONE accent, reserved: citation margin rule, active citation, links, focus rings
- Semantic: warning amber only for superseded-law notices; `--destructive: #853239` (7.88:1), distinct from seal

Dark (warm graphite mirror):
- `--background: #1c1a17` · `--card: #23211f` · `--foreground: #efebe7` (14.64:1)
- `--muted-foreground: #aca49a` (7.05:1) · `--primary: #f0ece6` off-white button with dark ink (13.94:1)
- `--seal: #da654e` (4.92:1) · `--destructive: #d87981` with dark-maroon ink `#321518` (5.55:1 on the button, 4.99:1 on the banner tint)

Radius: nested by size — controls 8px, cards/panels 12px; `rounded-full` only for the status dot.
All text ≥11px; figures and meta in mono with `tabular-nums`. Hairline borders at token opacity,
no shadows except the neutral `shadow-sm` on genuine raised elements.

## Typography
- UI sans: system stack (`ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial`) — full Vietnamese diacritic support, offline-safe, zero webfont for chrome.
- Document voice (serif): self-hosted **EB Garamond** variable font (`frontend/public/fonts/eb-garamond-vietnamese-var.woff2` + latin subset, `@font-face` in `index.css` with the Google Fonts unicode-ranges), fallback Georgia → Times New Roman. Used for the brand wordmark, the empty-state heading and citation snippets — the printed-text voice of Vietnamese legal documents.
- Hierarchy from size and colour, not weight: 400/500, 600 rare. No italic (except none — snippets are plain serif).

## Component language
shadcn/ui family (Radix + Tailwind v3.4.19), one component per file, copied into the repo —
see `docs/ai-context/UI_UX_RULES.md` §Component Library and `FRONTEND_MAP.md` §2 for the actual set.

## Surface patterns
- **Chat (Operate):** document-style Q&A — quiet "Câu hỏi"/"Đáp án" labels, hairline turn separators, provenance meta as one muted mono line (`tất định · 1,2s`). No avatar tiles, no bubbles. Empty state: left-aligned serif heading + example questions as a quiet hairline list (not suggestion pills) + a muted digitized-corpus line.
- **Evidence (the signature):** each citation is a margin note of a printed document — a 1px left rule (border colour normally, seal colour when selected) with snippet, document name, page and relevance as quiet text. Clicking a citation jumps the PDF and opens the VL comparison panel (behavior unchanged since step 8).
- **PDF / OCR panels (Operate):** inherit the token ramp automatically; quiet disclosure chrome per UI_UX_RULES (opt-in comparison panel, labelled provenance, PDF never hidden).

## Scrollbars (123026_02)
- Native scrollers use `.scroll-slim` (6px) / `.scroll-regular` (8px) from `index.css`: transparent track, muted-ink thumb (`muted-foreground` at 30%, 55% on hover), Firefox `scrollbar-color` + WebKit `::-webkit-scrollbar` both set. Dense areas (OCR panes, table lists) use the 8px regular size — scrollbars are never hidden where content is long.
- Radix regions use custom thumbs with the same colours (`ui/scroll-area.tsx`, `ui/thin-scroll-area.tsx`): 12px / 8px tracks so the thumb stays grabbable.
- Known limit: the scrollbar inside the browser's native PDF viewer iframe (`pdf-canvas.tsx`) is not reachable from parent CSS — everything around the iframe is themed; the viewer's own bar follows the browser.
- Exact-fit shell (123026_03): the app root is `h-screen overflow-hidden` and pane columns carry `min-h-0`, so the document never exceeds the viewport and **the window itself never shows a scrollbar** — inner regions scroll (chat, VL text, PDF viewer), the shell doesn't. Diagnosis evidence (NX-0, same-origin DOM probe at 600px viewport): before `docScrollH=601 > innerHeight=600` with the PDF iframe bottom at y=601; after the fix `docScrollH=600` and the 1px visual overshoot is clipped by the overflow-hidden chain instead of scrolling the window.

## Motion & accessibility
- Motion only explains state: streaming spinner, hover colour steps, footer `focus-within` ring. No looping glow/pulse on static elements, no `transition-all`, no entrance choreography.
- Contrast is measured, not eyeballed: every text role ≥4.5:1 on its surface in both themes (script-verified during 123026_01; dark destructive was brightened to pass).
- Browser surfaces themed from the palette: `::selection` (seal tint), caret colour, `:focus-visible` outline in the ring colour.

## Anti-patterns (from KNOWN_TRAPS)
- No chat-template defaults: avatar+bubble turns, centered greeting hero ("Xin chào…"), English chrome copy on a Vietnamese product, pill-shaped everything, icon+heading+text card rows.
- No secondary evidence layer replacing or hiding the primary source (UI_UX_RULES §Anti-patterns) — the comparison panel stays opt-in, labelled, beside the PDF.
- Known pre-existing quirk (not from 123026_01): the `.dark` token block is stripped by the production CSS minifier (Lightning CSS) because no theme toggle exists — verified identical on the pre-pass build. Harmless today (app ships light); fix only if a dark toggle is ever added, by forcing the layer to survive minification.
