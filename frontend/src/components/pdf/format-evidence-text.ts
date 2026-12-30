/**
 * Plain-text cleanup for OCR/VL evidence display (plan 123026_02 FC-2).
 *
 * Extracted from vl18-evidence-panel.tsx so the panel file holds only the
 * component. Strips markup to text for display — evidence HTML is never
 * injected into the DOM (UI_UX_RULES anti-pattern: untrusted markup risk).
 */
export function formatEvidenceText(input: string): string {
  return input
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/ *\n */g, '\n')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}