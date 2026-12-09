import type { CrawlError } from '../../api/types'

type Props = { errors: CrawlError[] }

export default function ErrorList({ errors }: Props) {
  // No errors is a good state, so say so instead of rendering an empty table.
  if (errors.length === 0) return <p className='empty'>No errors.</p>
  return (
    <table>
      <thead>
        <tr>
          <th>URL</th>
          <th>Status</th>
          <th>Attempts</th>
          <th>Error</th>
        </tr>
      </thead>
      <tbody>
        {errors.map((error) => (
          <tr key={error.url}>
            <td className='url'>{error.url}</td>
            <td>{error.status}</td>
            <td>{error.attempts}</td>
            <td>{error.last_error}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
