import type { SubmitEvent } from 'react'
import { useState } from 'react'
import type { Site } from '../../api/types'
import type { SearchQuery } from '../../hooks/useSearch'

type Props = { sites: Site[]; onSearch: (query: SearchQuery) => void }

export default function SearchForm({ sites, onSearch }: Props) {
  const [q, setQ] = useState('')
  const [site, setSite] = useState('')
  function run(nextSite: string) {
    // Keywords, or only a site (browse mode), are enough to run; both empty means there is nothing to ask for.
    if (q.trim() || nextSite) onSearch({ q: q.trim(), site: nextSite, page: 0 })
  }
  function submit(event: SubmitEvent<HTMLFormElement>) {
    // Stop the browser's full page reload; the search runs through the query hook instead.
    event.preventDefault()
    run(site)
  }
  return (
    <form onSubmit={submit} className='toolbar'>
      <input
        name='q'
        id='search-q'
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder='Keywords'
      />
      {/* Remember the new site and search again at once. The new value is passed in because the
          'site' state variable only updates after this handler returns. */}
      <select
        name='site'
        id='search-site'
        value={site}
        onChange={(e) => {
          setSite(e.target.value)
          run(e.target.value)
        }}
      >
        <option value=''>All sites</option>
        {sites.map((s) => (
          <option key={s.key} value={s.key}>
            {s.name}
          </option>
        ))}
      </select>
      <button type='submit'>Search</button>
    </form>
  )
}
