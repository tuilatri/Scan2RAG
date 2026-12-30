import React, { useRef, useEffect } from 'react';
import { Message } from '@/hooks/use-chat-stream';
import { Citation } from '@/types/chat';
import { ChatMessage } from './chat-message';
import { ChatInput } from './chat-input';
import { StreamIndicator } from './stream-indicator';
import { ScrollArea } from '@/components/ui/scroll-area';

interface ChatContainerProps {
  messages: Message[];
  isStreaming: boolean;
  streamStatus?: string | null;
  currentCitations: Citation[];
  error: string | null;
  activeCitationId?: string;
  onSendMessage: (query: string, options?: { filterSuperseded: boolean }) => void;
  onStopStreaming: () => void;
  onCitationSelect: (citation: Citation) => void;
}

// Example questions stay exactly as grounded before (corpus-verified shapes);
// only their presentation changes: a quiet list, not suggestion pills.
const EXAMPLE_QUESTIONS = [
  'Cận thị -4,5 độ được mấy điểm?',
  'Thị lực không kính 10/10 và 19/10 được mấy điểm?',
  'Tăng huyết áp độ 2 hơn độ 1 bao nhiêu điểm?',
  'Quy định cho điểm theo thị lực không kính ở Thông tư 106 khác Thông tư 105 thế nào?',
];

export const ChatContainer: React.FC<ChatContainerProps> = ({
  messages,
  isStreaming,
  streamStatus,
  currentCitations,
  error,
  activeCitationId,
  onSendMessage,
  onStopStreaming,
  onCitationSelect,
}) => {
  const scrollEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on streaming/messages
  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, currentCitations]);

  return (
    <div className="flex h-full flex-col bg-background">
      {/* Messages Scroll Area */}
      <ScrollArea className="flex-1 p-4">
        {messages.length === 0 ? (
          /* Left-aligned opening block — the document world, not the
             centered chatbot template. Serif heading carries the voice. */
          <div className="mx-auto w-full max-w-2xl px-4 py-14 sm:py-20">
            <h1 className="font-serif text-2xl font-semibold leading-snug text-foreground sm:text-[1.75rem]">
              Tra cứu chuẩn sức khỏe nghĩa vụ quân sự
            </h1>
            <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground">
              Hỏi về điểm mắt, thị lực, huyết áp, BMI, nội – ngoại khoa hay điều
              kiện tuyển chọn — mọi đáp án đều được đối chiếu trực tiếp từ PDF gốc
              và kèm trích dẫn trang; bấm vào trích dẫn để mở đúng trang đối chiếu.
            </p>

            <div className="mt-10">
              <p className="text-xs text-muted-foreground">Câu hỏi ví dụ</p>
              <ul className="mt-2 divide-y divide-border/70 border-y border-border/70">
                {EXAMPLE_QUESTIONS.map((prompt) => (
                  <li key={prompt}>
                    <button
                      type="button"
                      onClick={() => onSendMessage(prompt, { filterSuperseded: true })}
                      className="w-full rounded-sm py-2.5 text-left text-sm leading-snug text-foreground/90 transition-colors hover:text-seal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      {prompt}
                    </button>
                  </li>
                ))}
              </ul>
            </div>

            <p className="mt-8 text-[11px] leading-relaxed text-muted-foreground">
              Văn bản đã số hóa: VBHN 88/VBHN-BQP · Thông tư 105/2023 · Thông tư
              106/2025 · Hướng dẫn Cục Quân y
            </p>
          </div>
        ) : (
          <div className="max-w-4xl mx-auto">
            {messages.map((message) => (
              <ChatMessage
                key={message.id}
                message={message}
                activeCitationId={activeCitationId}
                onCitationSelect={onCitationSelect}
              />
            ))}
            <StreamIndicator
              isStreaming={isStreaming}
              citationCount={currentCitations.length}
              streamStatus={streamStatus}
            />
            {error && (
              <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive">
                {error}
              </div>
            )}
            <div ref={scrollEndRef} />
          </div>
        )}
      </ScrollArea>

      {/* Input Form Bar */}
      <div className="border-t bg-card/60 p-4 backdrop-blur supports-[backdrop-filter]:bg-card/40">
        <div className="max-w-4xl mx-auto">
          <ChatInput
            onSendMessage={onSendMessage}
            isStreaming={isStreaming}
            onStopStreaming={onStopStreaming}
          />
        </div>
      </div>
    </div>
  );
};