import React from "react"
import { Badge } from "@/components/ui/badge"

interface NavbarProps {
  backendStatus?: "connected" | "connecting" | "offline"
}

export const Navbar: React.FC<NavbarProps> = ({
  backendStatus = "connected",
}) => {
  return (
    <header className="sticky top-0 z-40 w-full border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="flex h-14 items-center justify-between px-4 sm:px-6">
        {/* Brand: serif wordmark (the document voice) + quiet version + tagline */}
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex items-center gap-2 shrink-0">
            <span className="font-serif text-lg font-semibold leading-none text-foreground">
              Scan2RAG
            </span>
            <Badge variant="outline" className="h-4 px-1.5 py-0 font-mono text-[10px] font-normal text-muted-foreground">
              v0.6.2
            </Badge>
          </div>
          <p className="truncate text-[11px] text-muted-foreground hidden sm:block border-l border-border pl-2.5">
            Tra cứu văn bản pháp luật &amp; tiêu chuẩn sức khỏe nghĩa vụ quân sự
          </p>
        </div>

        {/* System health status — the one live element on the chrome */}
        <div className="flex items-center" role="status" aria-live="polite">
          <div className="flex items-center gap-1.5">
            <span
              role="img"
              aria-label={
                backendStatus === "connected"
                  ? "Hệ thống chạy"
                  : backendStatus === "connecting"
                  ? "Đang kết nối"
                  : "Hệ thống dừng"
              }
              className={`h-2 w-2 rounded-full ${
                backendStatus === "connected"
                  ? "bg-emerald-600 dark:bg-emerald-500"
                  : backendStatus === "connecting"
                  ? "bg-amber-500"
                  : "bg-destructive"
              }`}
            />
            <span className="text-xs text-muted-foreground hidden md:inline-block">
              {backendStatus === "connected"
                ? "Hệ thống chạy"
                : backendStatus === "connecting"
                ? "Đang kết nối"
                : "Mất kết nối"}
            </span>
          </div>
        </div>
      </div>
    </header>
  )
}