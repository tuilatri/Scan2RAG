import React from 'react';
import { Loader2 } from 'lucide-react';

interface StreamIndicatorProps {
  isStreaming: boolean;
  citationCount: number;
  streamStatus?: string | null;
}

export const StreamIndicator: React.FC<StreamIndicatorProps> = ({
  isStreaming,
  citationCount,
  streamStatus,
}) => {
  if (!isStreaming) return null;

  const stageLabel =
    streamStatus === 'cloud_failed'
      ? 'Máy chủ ngoài không phản hồi · Đang chuyển sang model trên máy bạn'
      : streamStatus === 'local_fallback'
      ? 'Đang dùng model trên máy bạn (LM Studio)'
      : streamStatus === 'offline'
      ? 'Không có model khả dụng · Xem trích dẫn bên dưới'
      : null;

  return (
    <div className="flex items-center gap-2 rounded-md border border-border/60 bg-muted/30 px-3 py-1 text-xs text-muted-foreground">
      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" />
      <span>
        {stageLabel ??
          (citationCount > 0 || streamStatus === 'generating'
            ? `Đã tìm thấy ${citationCount} căn cứ pháp lý · Đang sinh câu trả lời...`
            : 'Đang tra cứu trong văn bản đã số hóa...')}
      </span>
    </div>
  );
};