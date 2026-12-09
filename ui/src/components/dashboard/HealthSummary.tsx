import type { Health } from '../../api/types'

type Props = { health: Health | undefined }

export default function HealthSummary({ health }: Props) {
  // The first poll has not returned yet.
  if (!health) return <p>Loading status...</p>
  // queue_depth can be missing, so show n/a rather than a misleading 0.
  return (
    <div className='stats'>
      <span className='stat'>Status: {health.status}</span>
      <span className='stat'>Queue length: {health.queue_depth ?? 'n/a'}</span>
      <span className='stat'>Active workers: {health.active_workers}</span>
    </div>
  )
}
