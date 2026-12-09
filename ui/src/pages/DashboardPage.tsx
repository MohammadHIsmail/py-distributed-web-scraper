import CrawlList from '../components/dashboard/CrawlList'
import DeadLetterTable from '../components/dashboard/DeadLetterTable'
import ErrorList from '../components/dashboard/ErrorList'
import HealthSummary from '../components/dashboard/HealthSummary'
import StartCrawlForm from '../components/dashboard/StartCrawlForm'
import AppNav from '../components/layout/AppNav'
import { useCrawlDetail, useCrawls } from '../hooks/useCrawls'
import { useHealth } from '../hooks/useHealth'
import { useMe } from '../hooks/useMe'

export default function DashboardPage() {
  // Only hides admin panels. The API still enforces the role; this just avoids showing buttons that would fail.
  const isAdmin = useMe().data?.role === 'admin'
  const health = useHealth()
  const crawls = useCrawls()
  // Errors come from the first crawl in the list; undefined makes the hook wait until the list has loaded.
  const detail = useCrawlDetail(crawls.data?.[0]?.id)
  return (
    <main>
      <AppNav />
      <h1>Dashboard</h1>
      <HealthSummary health={health.data} />
      {isAdmin && <StartCrawlForm />}
      <section className='panel'>
        <h2>Crawls</h2>
        <CrawlList crawls={crawls.data} />
      </section>
      <section className='panel'>
        <h2>Recent errors (latest crawl)</h2>
        <ErrorList errors={detail.data?.errors ?? []} />
      </section>
      {isAdmin && <DeadLetterTable />}
    </main>
  )
}
