import React from 'react';
import { BookOpen } from 'lucide-react';
import { useVl18Evidence } from '@/hooks/use-vl18-evidence';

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

interface Vl18EvidencePanelProps {
  documentId: string;
  page: number;
}

export const Vl18EvidencePanel: React.FC<Vl18EvidencePanelProps> = ({ documentId, page }) => {
  const { content, loading, error } = useVl18Evidence(documentId, page, true);
  const text = formatEvidenceText(content);

  return (
    <section className="shrink-0 border-b bg-muted/20 px-3 py-2" aria-label="Bản đối chiếu VL-1.8">
      <div className="flex items-center justify-between text-xs">
        <span className="flex items-center space-x-1.5 font-medium text-foreground">
          <BookOpen className="h-3.5 w-3.5 text-primary" />
          <span>Bản đối chiếu VL-1.8 — trang {page}</span>
        </span>
        <span className="text-[10px] text-muted-foreground">Chỉ để đối chiếu, không thay trích dẫn gốc</span>
      </div>
      {loading ? (
        <p className="mt-2 text-xs text-muted-foreground">Đang tải bản đối chiếu…</p>
      ) : error ? (
        <p className="mt-2 text-xs text-muted-foreground">Không có bản đối chiếu cho trang này.</p>
      ) : (
        <p className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap break-words text-xs leading-relaxed text-foreground/90">
          {text || 'Không có nội dung.'}
        </p>
      )}
    </section>
  );
};
