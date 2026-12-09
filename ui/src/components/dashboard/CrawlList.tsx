import type { Crawl } from '../../api/types'

type Props = { crawls: Crawl[] | undefined }

export default function CrawlList({ crawls }: Props) {
  // 'Still loading' and 'empty' look the same to the user, so one message covers both.
  if (!crawls || crawls.length === 0) return <p className='empty'>No crawls yet.</p>
  // The progress max is at least 1, so a crawl that has found no URLs yet still renders a valid bar.
  return (
    <table>
      <thead>
        <tr>
          <th>Site</th>
          <th>Mode</th>
          <th>Status</th>
          <th>Progress</th>
        </tr>
      </thead>
      <tbody>
        {crawls.map((crawl) => (
          <tr key={crawl.id}>
            <td>{crawl.site_key}</td>
            <td>{crawl.mode}</td>
            <td>
              <span className={'badge ' + crawl.status}>{crawl.status}</span>
            </td>
            <td>
              <progress value={crawl.finished} max={Math.max(crawl.total, 1)} /> {crawl.finished}/
              {crawl.total}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
