import { useDeadLetters, useRetryDeadLetter } from '../../hooks/useDeadLetters'

export default function DeadLetterTable() {
  const jobs = useDeadLetters()
  // A retry puts the job back on the queue; the hook refreshes this list afterwards.
  const retry = useRetryDeadLetter()
  return (
    <section>
      <h2>Dead-letter queue</h2>
      {jobs.data?.length === 0 && <p>No failed jobs.</p>}
      {jobs.data?.map((job) => (
        <p key={job.id}>
          {job.site_key} {job.url} ({job.attempts} attempts): {job.last_error}{' '}
          <button onClick={() => retry.mutate(job.id)} disabled={retry.isPending}>Retry</button>
        </p>
      ))}
    </section>
  )
}