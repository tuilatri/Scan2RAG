import React from 'react';

interface ModelBadgeProps {
  provider?: string;
  model?: string;
  latencyMs?: number;
}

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

const cloudProviderLabel = (provider?: string): string => {
  const value = (provider || '').toLowerCase();
  if (value.includes('groq')) return 'Groq';
  if (value.includes('openrouter')) return 'OpenRouter';
  if (value.includes('gemini')) return 'Gemini';
  return 'Cloud';
};

/**
 * Quiet provenance meta (unslop pass 123026_01).
 *
 * One muted mono line — no icons, no nested "Private" badges, no colored
 * pills. Meta is text, not chrome: "tất định · 1,2s", "máy bạn · qwen3.5-2b",
 * "Groq · llama-3.3-70b". Latency joins the same line (tabular figures).
 */
export const ModelBadge: React.FC<ModelBadgeProps> = ({
  provider,
  model,
  latencyMs,
}) => {
  if (!provider && !model && !latencyMs) return null;

  const kind = getProviderKind(provider, model);
  const label =
    kind === 'rule-based'
      ? 'tất định'
      : kind === 'local'
      ? `máy bạn · ${model || 'qwen3.5-2b'}`
      : `${cloudProviderLabel(provider)} · ${model || 'LLM'}`;
  const latency = latencyMs ? ` · ${(latencyMs / 1000).toFixed(1)}s` : '';

  return (
    <span className="shrink-0 font-mono text-[11px] tabular-nums text-muted-foreground">
      {label}
      {latency}
    </span>
  );
};