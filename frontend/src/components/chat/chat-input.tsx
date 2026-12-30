import React, { useState, useRef, useEffect } from 'react';
import { Square, CornerDownLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { SuggestionStrip } from './suggestion-strip';

interface ChatInputProps {
  onSendMessage: (
    query: string,
    options?: { filterSuperseded: boolean }
  ) => void;
  isStreaming: boolean;
  onStopStreaming: () => void;
}

const SAMPLE_QUERIES = [
  'Cận thị từ 3 đến dưới 4 độ khám sức khỏe nghĩa vụ quân sự mấy điểm?',
  'Loạn thị có được tạm hoãn nghĩa vụ quân sự theo Thông tư 88 không?',
  'Quy định chấm điểm thể lực chỉ số BMI trong tuyển quân?',
];

export const ChatInput: React.FC<ChatInputProps> = ({
  onSendMessage,
  isStreaming,
  onStopStreaming,
}) => {
  const [input, setInput] = useState('');
  const [filterSuperseded, setFilterSuperseded] = useState(true);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 140)}px`;
    }
  }, [input]);

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!input.trim() || isStreaming) return;

    onSendMessage(input.trim(), { filterSuperseded });
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="space-y-2.5">
      {/* Sample Query Prompts */}
      <div className="hidden sm:block">
        <SuggestionStrip
          queries={SAMPLE_QUERIES}
          onPick={(sample) => {
            setInput(sample);
            textareaRef.current?.focus();
          }}
        />
      </div>

      {/* Main Form Box */}
      <form
        onSubmit={handleSubmit}
        className="relative rounded-lg border bg-background transition-colors focus-within:border-ring focus-within:ring-2 focus-within:ring-ring/25"
      >
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Nhập câu hỏi (Enter để gửi)"
          rows={1}
          disabled={isStreaming}
          className="w-full resize-none border-0 bg-transparent px-4 py-3 text-sm focus:outline-none placeholder:text-muted-foreground/70 disabled:opacity-50"
        />

        <div className="flex items-center justify-between rounded-b-lg border-t bg-muted/20 px-3 py-2">
          {/* Options toggle — the label swap carries the state; aria-pressed
              for assistive tech. No ON/OFF mini-badge. */}
          <button
            type="button"
            aria-pressed={filterSuperseded}
            onClick={() => setFilterSuperseded((prev) => !prev)}
            className="text-xs text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-sm cursor-pointer"
          >
            {filterSuperseded ? 'Ưu tiên VBHN 88 (mới nhất)' : 'Tìm cả văn bản cũ'}
          </button>

          {/* Action button */}
          <div>
            {isStreaming ? (
              <Button
                type="button"
                variant="destructive"
                size="sm"
                onClick={onStopStreaming}
                className="h-8 px-3 text-xs"
              >
                <Square className="h-3 w-3 mr-1 fill-current" /> Dừng
              </Button>
            ) : (
              <Button
                type="submit"
                size="sm"
                disabled={!input.trim()}
                className="h-8 px-3 text-xs"
              >
                <span>Gửi</span>
                <CornerDownLeft className="h-3 w-3 ml-1 opacity-70" />
              </Button>
            )}
          </div>
        </div>
      </form>
    </div>
  );
};