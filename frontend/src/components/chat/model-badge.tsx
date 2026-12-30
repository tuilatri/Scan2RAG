import React from 'react';
import { getProviderKind, cloudProviderLabel } from './provider-meta';

interface ModelBadgeProps {
  provider?: string;
  model?: string;
  latencyMs?: number;
}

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