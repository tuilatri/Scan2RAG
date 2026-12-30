import React from 'react';
import { Message } from '@/hooks/use-chat-stream';
import { Citation } from '@/types/chat';
import { ModelBadge } from './model-badge';
import { CitationList } from './citation-list';

interface ChatMessageProps {
  message: Message;
  activeCitationId?: string;
  onCitationSelect: (citation: Citation) => void;
}

/**
 * Document-style Q&A turn (unslop pass 123026_01).
 *
 * Replaces the ChatGPT-clone pattern (colored User/Bot avatar tiles + bubbles +
 * role labels). A turn now reads like a reference document:
 *   - question: quiet label + medium-weight text;
 *   - answer: quiet label + provenance meta on the right, body text below;
 *   - turns separated by a hairline, hierarchy from size/weight/color only.
 * The signature margin rule lives on the citation blocks (citation-card), not
 * here, so a turn never shows nested rules.
 */
export const ChatMessage: React.FC<ChatMessageProps> = ({
  message,
  activeCitationId,
  onCitationSelect,
}) => {
  const isUser = message.role === 'user';

  return (
    <div className="border-b border-border/60 py-4 last:border-b-0">
      {isUser ? (
        <div>
          <p className="text-[11px] font-medium text-muted-foreground">Câu hỏi</p>
          <p className="mt-1 whitespace-pre-wrap break-words text-sm font-medium leading-relaxed text-foreground">
            {message.content}
          </p>
        </div>
      ) : (
        <div>
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-[11px] font-medium text-muted-foreground">Đáp án</p>
            {(message.provider || message.model || message.latency_total_ms) && (
              <ModelBadge
                provider={message.provider}
                model={message.model}
                latencyMs={message.latency_total_ms}
              />
            )}
          </div>
          <div className="mt-2 whitespace-pre-wrap break-words text-sm leading-relaxed text-foreground">
            {message.content ? (
              message.content
            ) : message.isStreaming ? (
              <span className="text-muted-foreground" role="status" aria-live="polite">
                Đang soạn thảo câu trả lời...
              </span>
            ) : (
              <span className="text-muted-foreground">Không có nội dung phản hồi.</span>
            )}
          </div>

          {/* Citations block for Assistant */}
          {!isUser && message.citations && message.citations.length > 0 && (
            <CitationList
              citations={message.citations}
              activeCitationId={activeCitationId}
              onCitationSelect={onCitationSelect}
            />
          )}
        </div>
      )}
    </div>
  );
};