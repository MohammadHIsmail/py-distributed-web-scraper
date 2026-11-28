import type { Health } from '../../api/types'

type Props = { health: Health | undefined }

export default function HealthSummary({ health }: Props) {
  // The first poll has not returned yet.
  if (!health) return <p>Loading status...</p>
  // queue_depth can be missing, so show n/a rather than a misleading 0.
  return (
    <p>
      Status: {health.status} | Queue length: {health.queue_depth ?? 'n/a'} | Active workers: {health.active_workers}
    </p>
  )
}