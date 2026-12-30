import React from 'react';
import { AlertTriangle, ArrowRight } from 'lucide-react';
import { Citation } from '@/types/chat';
import { cn } from '@/lib/utils';

interface CitationCardProps {
  citation: Citation;
  index: number;
  isSelected?: boolean;
  onSelect: (citation: Citation) => void;
}

/**
 * Citation as a margin note of a printed document (unslop pass 123026_01).
 *
 * The signature of Scan2RAG: a 1px vertical rule on the left — the margin of
 * a legal text. No card box (the chat turn must not nest cards), no glow on
 * selection: the selected state is a stronger rule + a surface step. The
 * snippet keeps its evidence-first role and now speaks the serif document
 * voice; meta (page, table, relevance) is quiet mono text, not badges.
 */
export const CitationCard: React.FC<CitationCardProps> = ({
  citation,
  index,
  isSelected = false,
  onSelect,
}) => {
  const isSuperseded = citation.is_superseded === true;

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => onSelect(citation)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect(citation);
        }
      }}
      className={cn(
        'group cursor-pointer rounded-r-sm border-l py-2 pl-3 pr-2 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        isSelected
          ? 'border-l-seal bg-muted/60'
          : 'border-l-border hover:bg-muted/40'
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-baseline gap-1.5">
          <span className="shrink-0 font-mono text-[11px] tabular-nums text-muted-foreground">
            {index + 1}.
          </span>
          <span className="truncate text-xs font-medium text-foreground">
            {citation.document_name || citation.document_id || 'Tài liệu pháp luật'}
          </span>
        </div>
        <div className="flex shrink-0 items-baseline gap-2">
          {citation.is_table && (
            <span className="text-[11px] text-muted-foreground">Bảng</span>
          )}
          {citation.page_number && citation.page_number > 0 && (
            <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
              Trang {citation.page_number}
            </span>
          )}
        </div>
      </div>

      {/* Breadcrumb path */}
      {citation.breadcrumb && (
        <p className="mt-1 line-clamp-1 font-mono text-[11px] text-muted-foreground/90">
          {citation.breadcrumb}
        </p>
      )}

      {/* Warning for superseded legal acts (semantic amber — carries meaning) */}
      {isSuperseded && (
        <div className="mt-1.5 flex items-center gap-1 rounded bg-amber-500/10 px-1.5 py-0.5 text-[11px] text-amber-700 dark:text-amber-400">
          <AlertTriangle className="h-3 w-3 shrink-0" />
          <span className="line-clamp-1">Quy định đã được sửa đổi/thay thế (Xem VBHN 88)</span>
        </div>
      )}

      {/* Evidence excerpt: the answer's own source text (evidence-first UI).
          Plain text in the serif document voice, no decorative italic. */}
      {citation.snippet && (
        <p className="mt-1.5 line-clamp-2 font-serif text-[13px] leading-relaxed text-foreground/85">
          «{citation.snippet.replace(/\n+/g, ' ')}»
        </p>
      )}

      <div className="mt-2 flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
        <span className="font-mono tabular-nums">
          {typeof citation.rerank_score === 'number'
            ? `Điểm liên quan: ${citation.rerank_score.toFixed(2)}`
            : 'Căn cứ trích xuất'}
        </span>
        <span className="flex shrink-0 items-center gap-2">
          <span
            role="button"
            tabIndex={0}
            aria-label={`Xem đối chiếu VL trang ${citation.page_number}`}
            onClick={(e) => {
              e.stopPropagation();
              onSelect(citation);
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                e.stopPropagation();
                onSelect(citation);
              }
            }}
            className="rounded border border-border/70 px-1.5 py-0.5 text-[11px] text-muted-foreground transition-colors hover:border-ring/50 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Đối chiếu VL
          </span>
          <span className="flex items-center gap-0.5 text-muted-foreground transition-colors group-hover:text-foreground">
            Xem văn bản gốc <ArrowRight className="h-3 w-3" />
          </span>
        </span>
      </div>
    </div>
  );
};