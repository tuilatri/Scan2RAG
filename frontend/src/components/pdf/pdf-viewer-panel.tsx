import React, { useEffect, useState } from 'react';
import { Citation } from '@/types/chat';
import { PdfCanvas } from './pdf-canvas';
import { PdfOpenTabButton } from './pdf-open-tab-button';
import { DocumentMetaCard } from './document-meta-card';
import { Vl18EvidencePanel } from './vl18-evidence-panel';
import { API_BASE_URL, withApiKey } from '@/lib/api-config';

interface PdfViewerPanelProps {
  activeDocId: string;
  activePage: number;
  activeCitation?: Citation | null;
  /** Monotonic counter: bump when the user asks for the VL comparison
   *  (evidence-first UI). Opening the panel never touches the PDF itself. */
  evidenceRequestSeq?: number;
  apiBaseUrl?: string;
}

export const PdfViewerPanel: React.FC<PdfViewerPanelProps> = ({
  activeDocId,
  activePage,
  activeCitation,
  evidenceRequestSeq = 0,
  apiBaseUrl = API_BASE_URL,
}) => {
  const [showEvidence, setShowEvidence] = useState(false);
  const pdfUrl = withApiKey(`${apiBaseUrl}/api/v1/documents/${activeDocId}/pdf`);

  // Evidence-first: when the user picks a citation (or its "Đối chiếu VL"
  // button), the comparison opens on that page. Manual toggle still wins
  // afterwards; the request counter only ever opens, never closes.
  useEffect(() => {
    if (evidenceRequestSeq > 0) setShowEvidence(true);
  }, [evidenceRequestSeq]);

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden bg-background border-l">
      {/* Document Legal Metadata Banner */}
      <DocumentMetaCard docId={activeDocId} />

      <div className="flex h-9 shrink-0 items-center justify-between border-b px-2">
        <button
          type="button"
          aria-pressed={showEvidence}
          onClick={() => setShowEvidence((value) => !value)}
          className="rounded-md border px-2 py-1 text-[11px] text-muted-foreground transition-colors hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {showEvidence ? 'Ẩn đối chiếu' : 'Đối chiếu VL'}
        </button>
        <PdfOpenTabButton pdfUrl={`${pdfUrl}#page=${activePage}`} />
      </div>

      {showEvidence && <Vl18EvidencePanel documentId={activeDocId} page={activePage} />}

      {/* Viewer Chrome natif: zoom, tải về, in sẵn trong iframe */}
      <PdfCanvas
        docId={activeDocId}
        page={activePage}
        pdfUrl={pdfUrl}
        activeCitation={activeCitation}
      />
    </div>
  );
};
