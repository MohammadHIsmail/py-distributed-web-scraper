import type { SubmitEvent } from 'react'
import { useState } from 'react'
import type { Site } from '../../api/types'
import type { SearchQuery } from '../../hooks/useSearch'

type Props = { sites: Site[]; onSearch: (query: SearchQuery) => void }

export default function SearchForm({ sites, onSearch }: Props) {
  const [q, setQ] = useState('')
  const [site, setSite] = useState('')
  function submit(event: SubmitEvent<HTMLFormElement>) {
    // Stop the browser's full page reload; the search runs through the query hook instead.
    event.preventDefault()
    // Ignore blank searches rather than send a pointless request.
    if (q.trim()) onSearch({ q: q.trim(), site })
  }
  return (
    <form onSubmit={submit}>
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder='Keywords' />
      <select value={site} onChange={(e) => setSite(e.target.value)}>
        <option value=''>All sites</option>
        {sites.map((s) => <option key={s.key} value={s.key}>{s.name}</option>)}
      </select>
      <button type='submit'>Search</button>
    </form>
  )
}