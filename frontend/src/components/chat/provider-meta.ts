/**
 * Provider classification for answer provenance meta (plan 123026_02 FC-1).
 *
 * Extracted from model-badge.tsx so the component file holds only the
 * component. Classification is derived from the SSE `provider`/`model`
 * strings sent by the backend — never hardcoded per deployment.
 */

export type ProviderKind = 'local' | 'rule-based' | 'cloud';

export const getProviderKind = (provider?: string, model?: string): ProviderKind => {
  const value = (provider || '').toLowerCase();
  if (value.includes('local') || value.includes('lm_studio')) return 'local';
  if (
    value.includes('offline') ||
    value.includes('scope_guard') ||
    value.includes('fidelity_gate') ||
    (model || '').toLowerCase() === 'rule-based'
  ) {
    return 'rule-based';
  }
  return 'cloud';
};

export const cloudProviderLabel = (provider?: string): string => {
  const value = (provider || '').toLowerCase();
  if (value.includes('groq')) return 'Groq';
  if (value.includes('openrouter')) return 'OpenRouter';
  if (value.includes('gemini')) return 'Gemini';
  return 'Cloud';
};