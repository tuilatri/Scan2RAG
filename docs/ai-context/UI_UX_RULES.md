# UI_UX_RULES — Scan2RAG

> Component conventions + design rules. Fill in per the project's design system.
>
> **What goes here:** the component library, 3–6 patterns you actually use, and explicitly forbidden anti-patterns. **How to fill:** name the real system (see the shadcn/ui rule below for React-family projects), then copy hard-won rules from `KNOWN_TRAPS.md` — not a generic style guide.

## Component Library
- **Family convention (React web projects):** use **shadcn/ui** (Radix primitives + Tailwind CSS v3.4.19) as the component system — the owner's preferred stack. Copy components into the repo (one component per file) rather than wrapping a third-party library; record the actual set in FRONTEND_MAP §2. This is a family convention, not a rule for non-React projects.
## Patterns

- **Read-only comparison panel (P68):** a secondary evidence layer (e.g. clean OCR transcription) is shown as a *reference beside* the primary citation, never as a replacement. Rules: (1) the panel is opt-in via an explicit toggle, off by default; (2) it is labelled with its provenance and scope ("chỉ để đối chiếu, không thay trích dẫn gốc"); (3) it must not block or replace the primary viewer — the PDF stays visible; (4) raw markup is rendered as plain text with tags stripped, never injected as HTML.
- **Quiet disclosure chrome:** secondary panels use `border-b bg-muted/20`, `text-xs` typography and `max-h-* overflow-y-auto` scrolling — no gradients, glow, pulsing or large headings competing with the main document.
- **Margin-rule citations (signature, 123026_01):** a citation is a margin note of a printed document — 1px left rule (border colour, seal `--seal` when selected), document name + page as quiet text, snippet in the serif document voice, meta in mono. No card box around it (never nest cards inside a chat turn), no glow on selection — stronger rule + surface step only. Visual tokens and rationale live in `DESIGN.md` (repo root).
- **Document-style turns:** Q&A reads as a reference document — quiet "Câu hỏi"/"Đáp án" labels, hairline separators between turns, provenance as one muted mono line (`tất định · 1,2s`). No avatar tiles, no bubbles, no greeting copy; hierarchy from size/weight/colour, minimum text 11px.
- **Themed scroll surfaces (123026_02):** no browser-default scrollbars anywhere — native scrollers carry `.scroll-slim`/`.scroll-regular` (`index.css`), Radix regions use the palette thumbs in `ui/scroll-area*`. Dense lists (OCR tables) use the 8px variant; never hide a scrollbar where content scrolls. Exception that cannot be themed: the native PDF-viewer iframe's internal scrollbar (`pdf-canvas.tsx`).
- **Exact-fit shell (123026_03):** the app shell never scrolls as a window — root is `h-screen overflow-hidden`, pane columns carry `min-h-0` so inner regions absorb height changes. If a classic browser scrollbar ever appears on the window, the height chain is broken somewhere (find it with a scrollHeight probe) — fix the chain, don't theme over it.

## Anti-patterns (forbidden)

- Rendering OCR/evidence HTML directly into the DOM (untrusted markup → injection risk). Strip to text first.
- Letting a comparison/reference layer feed the answer prompt or retrieval candidates — that changes answer behaviour and must be treated as a retrieval change (full acceptance gate), not a UI change.
- Hiding the primary source while the comparison layer is open.
