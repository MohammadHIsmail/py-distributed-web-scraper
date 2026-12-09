import { useState } from 'react'
import { Link } from 'react-router-dom'
import AppNav from '../components/layout/AppNav'
import Pagination from '../components/search/Pagination'
import SearchForm from '../components/search/SearchForm'
import SearchResultItem from '../components/search/SearchResultItem'
import { PAGE_SIZE } from '../constants/config'
import { ROUTES } from '../constants/routes'
import { useDocuments } from '../hooks/useDocuments'
import type { SearchQuery } from '../hooks/useSearch'
import { useSearch } from '../hooks/useSearch'
import { useSites } from '../hooks/useSites'

export default function SearchPage() {
  // null until the first submit, which keeps both hooks idle.
  const [query, setQuery] = useState<SearchQuery | null>(null)
  const sites = useSites()
  // Keywords mean a search; no keywords but a site means browsing that site; neither means do nothing.
  const searching = query !== null && query.q !== ''
  const browsing = query !== null && query.q === '' && query.site !== ''
  const results = useSearch(searching ? query : null)
  // Browse mode can list the documents whose pages have vanished from the site instead of the live ones.
  const [showRemoved, setShowRemoved] = useState(false)
  const documents = useDocuments(browsing ? query : null, showRemoved)
  const page = query?.page ?? 0
  // Switching the list starts again from its first page.
  const toggleRemoved = (value: boolean) => {
    setShowRemoved(value)
    setQuery(query && { ...query, page: 0 })
  }
  // Changing the page keeps the keywords and the site.
  const goToPage = (next: number) => setQuery(query && { ...query, page: next })
  // The API sends one row more than a page; it only signals that a next page exists.
  const hits = results.data?.slice(0, PAGE_SIZE) ?? []
  const error = results.error ?? documents.error
  return (
    <main>
      <AppNav />
      <h1>Search</h1>
      <SearchForm sites={sites.data ?? []} onSearch={setQuery} />
      {(results.isLoading || documents.isLoading) && <p>Loading...</p>}
      {error && <p role='alert'>{error.message}</p>}
      {searching && results.data && (
        <>
          {hits.length === 0 && <p>No results.</p>}
          {hits.map((hit) => (
            <SearchResultItem key={hit.id} hit={hit} />
          ))}
          <Pagination page={page} hasNext={results.data.length > PAGE_SIZE} onPage={goToPage} />
        </>
      )}
      {browsing && (
        <label className='toggle'>
          <input
            name='show-removed'
            id='show-removed'
            type='checkbox'
            checked={showRemoved}
            onChange={(e) => toggleRemoved(e.target.checked)}
          />
          Show removed pages
        </label>
      )}
      {browsing && documents.data && (
        <>
          {documents.data.items.length === 0 && (
            <p className='empty'>
              {showRemoved
                ? 'No removed documents for this site.'
                : 'No documents for this site yet.'}
            </p>
          )}
          {documents.data.items.map((d) => (
            <article key={d.id}>
              <h2>
                <Link to={ROUTES.document(d.id)}>{d.title ?? d.url}</Link>
              </h2>
              <div className='meta-line'>
                <span className='badge'>{d.site_key}</span>
                {d.status === 'removed' && <span className='badge failed'>removed</span>}
                <span className='url'>{d.url}</span>
              </div>
            </article>
          ))}
          <Pagination
            page={page}
            hasNext={(page + 1) * PAGE_SIZE < documents.data.total}
            totalPages={Math.ceil(documents.data.total / PAGE_SIZE)}
            onPage={goToPage}
          />
        </>
      )}
    </main>
  )
}
