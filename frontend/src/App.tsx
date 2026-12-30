import React, { useCallback, useState } from 'react';
import { Navbar } from '@/components/layout/navbar';
import { SplitPane } from '@/components/layout/split-pane';
import { ChatContainer } from '@/components/chat/chat-container';
import { PdfViewerPanel } from '@/components/pdf/pdf-viewer-panel';
import { useChatStream } from '@/hooks/use-chat-stream';
import { usePdfViewer } from '@/hooks/use-pdf-viewer';
import { useBackendHealth } from '@/hooks/use-backend-health';
import { Citation } from '@/types/chat';

export const App: React.FC = () => {
  const { status: backendStatus } = useBackendHealth();

  // Streaming Hook
  const {
    messages,
    isStreaming,
    streamStatus,
    currentCitations,
    error,
    sendMessage,
    stopStream,
  } = useChatStream();

  // Synchronized PDF Viewer Hook
  const {
    activeDocId,
    activePage,
    activeCitation,
    isSidebarOpen,
    jumpToCitation,
    jumpToPage,
    toggleSidebar,
  } = usePdfViewer({ initialDocId: 'thông_tư_88', initialPage: 1 });

  // Evidence-first: selecting a citation is how the user asks to check the
  // answer, so it also opens the VL comparison on that page (counter bump -
  // the panel only ever opens from this, the manual toggle still closes it).
  const [evidenceRequestSeq, setEvidenceRequestSeq] = useState(0);
  const handleCitationSelect = useCallback(
    (citation: Citation) => {
      jumpToCitation(citation);
      setEvidenceRequestSeq((seq) => seq + 1);
    },
    [jumpToCitation]
  );

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background font-sans antialiased text-foreground">
      {/* Top Navbar */}
      <Navbar backendStatus={backendStatus} />

      {/* Main Dual-Pane Area */}
      <main className="flex-1 overflow-hidden">
        <SplitPane
          isRightPaneOpen={isSidebarOpen}
          onToggleRightPane={toggleSidebar}
          leftPane={
            <ChatContainer
              messages={messages}
              isStreaming={isStreaming}
              streamStatus={streamStatus}
              currentCitations={currentCitations}
              error={error}
              activeCitationId={activeCitation?.id}
              onSendMessage={sendMessage}
              onStopStreaming={stopStream}
              onCitationSelect={handleCitationSelect}
            />
          }
          rightPane={
            <PdfViewerPanel
              activeDocId={activeDocId}
              activePage={activePage}
              activeCitation={activeCitation}
              evidenceRequestSeq={evidenceRequestSeq}
            />
          }
        />
      </main>
    </div>
  );
};

export default App;
