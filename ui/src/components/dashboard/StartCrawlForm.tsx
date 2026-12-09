import { useState } from 'react'
import type { CrawlMode } from '../../constants/config'
import { CRAWL_MODES } from '../../constants/config'
import { useStartCrawl } from '../../hooks/useCrawls'
import { useSites } from '../../hooks/useSites'

export default function StartCrawlForm() {
  const sites = useSites()
  const start = useStartCrawl()
  const [siteKey, setSiteKey] = useState('')
  // The options come from the shared constant, so they always match what the API accepts.
  const [mode, setMode] = useState<CrawlMode>('full')
  // Start stays disabled until a site is chosen and while a request is in flight, to stop double submits.
  return (
    <section className='panel'>
      <h2>Start a crawl</h2>
      <div className='toolbar'>
        <select
          name='site'
          id='crawl-site'
          value={siteKey}
          onChange={(e) => setSiteKey(e.target.value)}
        >
          <option value=''>Choose a site</option>
          {sites.data?.map((site) => (
            <option key={site.key} value={site.key}>
              {site.name}
            </option>
          ))}
        </select>
        <select
          name='mode'
          id='crawl-mode'
          value={mode}
          onChange={(e) => setMode(e.target.value as CrawlMode)}
        >
          {CRAWL_MODES.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
        <button
          disabled={!siteKey || start.isPending}
          onClick={() => start.mutate({ siteKey, mode })}
        >
          Start
        </button>
      </div>
      {start.isError && <p role='alert'>{start.error.message}</p>}
    </section>
  )
}
