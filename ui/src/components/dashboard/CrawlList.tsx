import type { Crawl } from '../../api/types'

type Props = { crawls: Crawl[] | undefined }

export default function CrawlList({ crawls }: Props) {
  // 'Still loading' and 'empty' look the same to the user, so one message covers both.
  if (!crawls || crawls.length === 0) return <p>No crawls yet.</p>
  // The progress max is at least 1, so a crawl that has found no URLs yet still renders a valid bar.
  return (
    <>
      {crawls.map((crawl) => (
        <p key={crawl.id}>
          {crawl.site_key} ({crawl.mode}) {crawl.status}:{' '}
          <progress value={crawl.finished} max={Math.max(crawl.total, 1)} /> {crawl.finished}/{crawl.total}
        </p>
      ))}
    </>
  )
}