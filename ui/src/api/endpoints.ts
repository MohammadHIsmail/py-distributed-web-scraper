import type { CrawlMode } from '../constants/config'
import { PAGE_SIZE } from '../constants/config'
import { request } from './client'
import type {
  AskReply,
  Crawl,
  CrawlDetail,
  DeadLetter,
  DocumentDetail,
  DocumentList,
  DocumentVersion,
  EdgeEvidence,
  Health,
  Me,
  NodeHit,
  RawPage,
  SearchHit,
  Site,
  Subgraph,
  VersionSummary,
} from './types'

// Builds the options for a POST request; a body is sent as JSON only when one is given.
const post = (body?: unknown): RequestInit => ({
  method: 'POST',
  body: body === undefined ? undefined : JSON.stringify(body),
})

// One small function per API route. Hooks call these and never use fetch directly.
export const getMe = () => request<Me>('/auth/me')
export const login = (email: string, password: string) =>
  request<Me>('/auth/login', post({ email, password }))
export const logout = () => request<{ ok: boolean }>('/auth/logout', post())

export const getHealth = () => request<Health>('/health')
export const getSites = () => request<Site[]>('/sites')

export const getCrawls = () => request<Crawl[]>('/crawls')
export const getCrawl = (id: string) => request<CrawlDetail>('/crawls/' + id)
export const startCrawl = (siteKey: string, mode: CrawlMode) =>
  request<{ id: string }>('/crawls', post({ site_key: siteKey, mode }))

export const getDeadLetters = () => request<DeadLetter[]>('/dlq')
export const retryDeadLetter = (id: number) =>
  request<{ ok: boolean }>('/dlq/' + id + '/retry', post())

// limit is PAGE_SIZE + 1 on purpose: the extra row only tells the screen that a next page exists.
export const searchDocuments = (q: string, site: string, page = 0) => {
  const params = new URLSearchParams({
    q,
    limit: String(PAGE_SIZE + 1),
    offset: String(page * PAGE_SIZE),
  })
  // The site filter is left out of the URL when no site is chosen.
  if (site) params.set('site', site)
  return request<SearchHit[]>('/search?' + params.toString())
}

// One page of a site's documents. This route returns a total, so no extra row is needed.
export const getDocuments = (site: string, page = 0, status: 'active' | 'removed' = 'active') => {
  const params = new URLSearchParams({
    site,
    status,
    limit: String(PAGE_SIZE),
    offset: String(page * PAGE_SIZE),
  })
  return request<DocumentList>('/documents?' + params.toString())
}
export const getDocument = (id: string) => request<DocumentDetail>('/documents/' + id)
export const getVersions = (id: string) =>
  request<VersionSummary[]>('/documents/' + id + '/versions')
export const getVersion = (id: string, number: number) =>
  request<DocumentVersion>('/documents/' + id + '/versions/' + number)
export const getRawPage = (pageId: number) => request<RawPage>('/pages/' + pageId + '/raw')
export const searchNodes = (q: string) =>
  request<{ nodes: NodeHit[] }>('/graph/nodes?q=' + encodeURIComponent(q))
export const getNeighbors = (id: number, depth: number) =>
  request<Subgraph>('/graph/nodes/' + id + '/neighbors?depth=' + depth)
export const getEdgeEvidence = (id: number) =>
  request<{ evidence: EdgeEvidence[] }>('/graph/edges/' + id + '/evidence')
// The API answers 200 with the result, or 202 with an id while the job is still running.
export const askQuestion = (question: string, site: string, mode: 'rag' | 'graph' = 'rag') =>
  request<AskReply>('/ask', post({ question, site: site || null, mode }))
export const getAsk = (id: string) => request<AskReply>('/ask/' + id)
