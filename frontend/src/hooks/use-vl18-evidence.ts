import { useEffect, useState } from 'react';
import { API_BASE_URL, apiHeaders } from '@/lib/api-config';

export interface Vl18EvidenceState {
  content: string;
  loading: boolean;
  error: string | null;
}

const EMPTY: Vl18EvidenceState = { content: '', loading: false, error: null };

export function useVl18Evidence(documentId: string, page: number, enabled = true): Vl18EvidenceState {
  const [state, setState] = useState<Vl18EvidenceState>(EMPTY);

  useEffect(() => {
    if (!enabled || !documentId || page < 1) {
      setState(EMPTY);
      return;
    }
    const controller = new AbortController();
    setState({ content: '', loading: true, error: null });
    fetch(
      `${API_BASE_URL}/api/v1/evidence/${encodeURIComponent(documentId)}/${page}`,
      { headers: apiHeaders(), signal: controller.signal },
    )
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = (await res.json()) as { content?: string };
        if (!controller.signal.aborted) {
          setState({ content: data.content || '', loading: false, error: null });
        }
      })
      .catch((err: Error) => {
        if (!controller.signal.aborted) {
          setState({ content: '', loading: false, error: err.message });
        }
      });
    return () => controller.abort();
  }, [documentId, page, enabled]);

  return state;
}
