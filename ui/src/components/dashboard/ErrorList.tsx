import type { CrawlError } from '../../api/types'

type Props = { errors: CrawlError[] }

export default function ErrorList({ errors }: Props) {
  // No errors is a good state, so say so instead of rendering an empty list.
  if (errors.length === 0) return <p>No errors.</p>
  return (
    <ul>
      {errors.map((error) => (
        <li key={error.url}>{error.status} x{error.attempts} {error.url}: {error.last_error}</li>
      ))}
    </ul>
  )
}