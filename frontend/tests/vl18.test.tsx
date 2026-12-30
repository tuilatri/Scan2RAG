import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { Vl18EvidencePanel } from '@/components/pdf/vl18-evidence-panel';
import { formatEvidenceText } from '@/components/pdf/format-evidence-text';

vi.mock('@/hooks/use-vl18-evidence', () => ({
  useVl18Evidence: () => ({
    content: '<div>Trầm cảm</div>\nChẩn đoán xác định ≥ 5 điểm',
    loading: false,
    error: null,
  }),
}));

describe('VL-1.8 comparison panel (P68)', () => {
  it('strips HTML tags for readable comparison text', () => {
    expect(formatEvidenceText('<div>Trầm cảm</div>\n\n\nChẩn đoán')).toBe('Trầm cảm\n\nChẩn đoán');
  });

  it('shows the clean text and states it does not replace citations', () => {
    render(<Vl18EvidencePanel documentId="thông_tư_106" page={5} />);
    expect(screen.getByText(/Bản đối chiếu VL-1\.8 — trang 5/)).toBeInTheDocument();
    expect(screen.getByText(/Chẩn đoán xác định ≥ 5 điểm/)).toBeInTheDocument();
    expect(screen.getByText(/không thay trích dẫn gốc/)).toBeInTheDocument();
  });
});
