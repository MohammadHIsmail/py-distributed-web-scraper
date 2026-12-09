import { useDeadLetters, useRetryDeadLetter } from '../../hooks/useDeadLetters'

export default function DeadLetterTable() {
  const jobs = useDeadLetters()
  // A retry puts the job back on the queue; the hook refreshes this list afterwards.
  const retry = useRetryDeadLetter()
  return (
    <section className='panel'>
      <h2>Dead-letter queue</h2>
      {jobs.data?.length === 0 && <p className='empty'>No failed jobs.</p>}
      {jobs.data && jobs.data.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Site</th>
              <th>URL</th>
              <th>Attempts</th>
              <th>Last error</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {jobs.data.map((job) => (
              <tr key={job.id}>
                <td>{job.site_key}</td>
                <td className='url'>{job.url}</td>
                <td>{job.attempts}</td>
                <td>{job.last_error}</td>
                <td>
                  <button
                    className='secondary small'
                    onClick={() => retry.mutate(job.id)}
                    disabled={retry.isPending}
                  >
                    Retry
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
