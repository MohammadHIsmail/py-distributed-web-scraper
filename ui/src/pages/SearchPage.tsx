import { useState } from 'react'
import AppNav from '../components/layout/AppNav'
import SearchForm from '../components/search/SearchForm'
import SearchResultItem from '../components/search/SearchResultItem'
import type { SearchQuery } from '../hooks/useSearch'
import { useSearch } from '../hooks/useSearch'
import { useSites } from '../hooks/useSites'

export default function SearchPage() {
  // null until the first submit, which keeps the search hook idle.
  const [query, setQuery] = useState<SearchQuery | null>(null)
  const sites = useSites()
  const results = useSearch(query)
  return (
    <main>
      <AppNav />
      <h1>Search</h1>
      <SearchForm sites={sites.data ?? []} onSearch={setQuery} />
      {results.isLoading && <p>Searching...</p>}
      {results.isError && <p role='alert'>{results.error.message}</p>}
      {results.data?.length === 0 && <p>No results.</p>}
      {results.data?.map((hit) => <SearchResultItem key={hit.id} hit={hit} />)}
    </main>
  )
}