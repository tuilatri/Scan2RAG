import React from 'react';
import { Citation } from '@/types/chat';
import { CitationCard } from './citation-card';

interface CitationListProps {
  citations: Citation[];
  activeCitationId?: string;
  onCitationSelect: (citation: Citation) => void;
}

export const CitationList: React.FC<CitationListProps> = ({
  citations,
  activeCitationId,
  onCitationSelect,
}) => {
  if (!citations || citations.length === 0) return null;

  return (
    <div className="mt-3 border-t border-border/60 pt-3">
      <p className="text-xs text-muted-foreground">
        Bằng chứng cho đáp án này ({citations.length}):
      </p>
      <div className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 sm:grid-cols-2">
        {citations.map((citation, idx) => (
          <CitationCard
            key={citation.id || `cit_${idx}`}
            citation={citation}
            index={idx}
            isSelected={activeCitationId === citation.id}
            onSelect={onCitationSelect}
          />
        ))}
      </div>
    </div>
  );
};