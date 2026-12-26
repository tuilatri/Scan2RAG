export interface CitationItem {
  id?: string
  document_id?: string
  document_name?: string
  breadcrumb?: string
  page_number: number
  is_table?: boolean
  is_superseded?: boolean
  rerank_score?: number | null
  snippet?: string
}

// Alias for CitationItem
export type Citation = CitationItem;

export interface StreamEvent {
  event: 'status' | 'citations' | 'token' | 'done' | 'error'
  status?: string
  message?: string
  citations?: CitationItem[]
  token?: string
  provider?: string
  model?: string
  latency_retrieval_ms?: number
  latency_rerank_ms?: number
  latency_total_ms?: number
}

export interface ChatMessage {
  id: string
  role: "user" | "assistant" | "system"
  content: string
  citations?: CitationItem[]
  provider?: string
  model?: string
  complexity?: "simple" | "complex"
  latency_total_ms?: number
  timestamp?: string
}

export interface QueryRequest {
  query: string
  top_k_retrieval?: number
  top_k_rerank?: number
  filter_superseded?: boolean
  /** Previous turns (oldest first) for follow-up resolution; empty = single-turn. */
  history?: { role: "user" | "assistant"; content: string }[]
}

export interface QueryResponse {
  query: string
  answer: string
  citations: CitationItem[]
  provider: string
  model: string
  complexity: string
  latency_retrieval_ms: number
  latency_rerank_ms: number
  latency_total_ms: number
  /** Set when an elliptical follow-up was resolved against history (multi-turn step 7). */
  resolved_query?: string | null
  query_resolved?: boolean
}
