import type { CrawlMode } from '../constants/config'

// These types mirror the JSON the API returns (Section 10). If a field changes there, change it here too.
export type Role = 'admin' | 'viewer'
export type Me = { email: string; role: Role }
export type Health = {
  status: string
  db: boolean
  redis: boolean
  queue_depth: number | null
  active_workers: number
}
export type Site = { key: string; name: string; base_url: string; fetch_mode: string; rps: number }

export type Crawl = {
  id: string
  site_key: string
  mode: CrawlMode
  status: string
  total: number
  finished: number
}
export type CrawlError = {
  url: string
  status: string
  attempts: number
  last_error: string
  updated_at: string
}
export type CrawlDetail = Crawl & { counts: Record<string, number>; errors: CrawlError[] }
export type DeadLetter = {
  id: number
  crawl_id: string
  site_key: string
  url: string
  attempts: number
  last_error: string
  failed_at: string
  status: string
}

export type DocumentSummary = {
  id: string
  site_key: string
  url: string
  status: string
  // title is null when a document has no stored version yet
  title: string | null
}
export type DocumentList = {
  items: DocumentSummary[]
  total: number
  limit: number
  offset: number
}
export type SearchHit = {
  id: string
  site_key: string
  url: string
  title: string
  snippet: string
}

// One content block of a document; which of the data fields exist depends on its type.
export type Block = {
  position: number
  type: 'heading' | 'paragraph' | 'list' | 'table' | 'code'
  level: number | null
  text: string
  data: { items?: string[]; ordered?: boolean; headers?: string[]; rows?: string[][] }
}
export type DocumentVersion = {
  version_number: number
  title: string
  crawled_at: string
  fields: Record<string, string>
  blocks: Block[]
}
export type DocumentLink = { target_url: string; link_text: string }
export type DocumentDetail = {
  id: string
  site: string
  url: string
  status: string
  page_id: number
  current: DocumentVersion
  links: DocumentLink[]
}
export type VersionSummary = { version_number: number; crawled_at: string; content_hash: string }
export type RawPage = { status_code: number; fetched_at: string; html: string }
export type Citation = { number: number; url: string; snippet: string; chunk_id: number | string }
export type Claim = { text: string; citations: Citation[] }
export type Source = {
  number: number
  chunk_id: number
  url: string
  site_key: string
  heading_path: string[]
  document_version: number
  text: string
  score: number
  keyword_rank: number | null
  vector_rank: number | null
  fetched_at?: string | null
  document_id?: string | null
}
export type AskDone = {
  id: string
  status: 'done'
  mode: 'rag' | 'graph'
  question: string
  answered: boolean
  answer: string
  claims: Claim[]
  removed: number
  sources: AnySource[]
  subgraph?: Subgraph
  scope?: 'local' | 'global'
  model: string
  latency_ms: number
}
export type AskQueued = { id: string; status: 'queued' }
export type AskReply = AskDone | AskQueued
export type FactSource = {
  number: number
  kind: 'fact'
  edge_id: number
  edge_ids?: number[]
  strength?: number | null
  url: string
  urls: string[]
  text: string
}
export type ReportSource = {
  number: number
  kind: 'report'
  community_id: number
  title: string
  url: string
  urls: string[]
  text: string
}
export type AnySource = Source | FactSource | ReportSource
export type GraphNode = { id: number; type: string; name: string; depth: number }
export type GraphEdge = {
  id: number
  type: string
  src: number
  dst: number
  props: Record<string, string>
  strength?: number
}
export type Subgraph = { nodes: GraphNode[]; edges: GraphEdge[]; truncated: boolean }
export type NodeHit = { id: number; type: string; key: string; name: string; degree: number }
export type EdgeEvidence = {
  url: string
  span: string
  document_version: number
  chunk_id: number | null
}
