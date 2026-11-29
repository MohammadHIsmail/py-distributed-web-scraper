import { useState } from 'react'
import AppNav from '../components/layout/AppNav'
import Pagination from '../components/search/Pagination'
import SearchForm from '../components/search/SearchForm'
import SearchResultItem from '../components/search/SearchResultItem'
import { PAGE_SIZE } from '../constants/config'
import type { SearchQuery } from '../hooks/useSearch'
import { useSearch } from '../hooks/useSearch'
import { useSites } from '../hooks/useSites'

export default function SearchPage() {
  // null until the first submit, which keeps the search hook idle.
  const [query, setQuery] = useState<SearchQuery | null>(null)
  const sites = useSites()
  const results = useSearch(query)
  // The API sends one row more than a page; it only signals that a next page exists.
  const hits = results.data?.slice(0, PAGE_SIZE) ?? []
  // Changing the page keeps the keywords and the site.
  const goToPage = (next: number) => setQuery(query && { ...query, page: next })
  return (
    <main>
      <AppNav />
      <h1>Search</h1>
      <SearchForm sites={sites.data ?? []} onSearch={setQuery} />
      {results.isLoading && <p>Searching...</p>}
      {results.isError && <p role='alert'>{results.error.message}</p>}
      {results.data && hits.length === 0 && <p>No results.</p>}
      {hits.map((hit) => <SearchResultItem key={hit.id} hit={hit} />)}
      {results.data && (
        <Pagination page={query?.page ?? 0} hasNext={results.data.length > PAGE_SIZE} onPage={goToPage} />
      )}
    </main>
  )
}
