import { Link } from 'react-router-dom'
import type { AskDone, Source } from '../../api/types'
import { ROUTES } from '../../constants/routes'

// The sorted, distinct citation numbers of one claim.
const numbersOf = (claim: AskDone['claims'][number]) =>
  [...new Set(claim.citations.map((c) => c.number))].sort((a, b) => a - b)

function SourceCard({ source, quotes }: { source: Source; quotes: string[] }) {
  return (
    <li id={'source-' + source.number} className='source'>
      <strong>[{source.number}]</strong>{' '}
      <a href={source.url} target='_blank' rel='noreferrer'>
        {source.url}
      </a>
      <div className='meta-line'>
        <span className='badge'>{source.site_key}</span>
        <span>version {source.document_version}</span>
        {source.fetched_at && <span>crawled {source.fetched_at.slice(0, 10)}</span>}
        <span>{source.heading_path.join(' › ')}</span>
        {source.document_id && <Link to={ROUTES.document(source.document_id)}>stored copy</Link>}
      </div>
      {quotes.map((q, i) => (
        <blockquote key={i}>{q}</blockquote>
      ))}
    </li>
  )
}

export default function AnswerView({ result }: { result: AskDone }) {
  // A refusal is shown as such: no citations, and a plain sentence that says why.
  if (!result.answered)
    return (
      <p className='refusal' role='status'>
        {result.answer}
      </p>
    )
  const quotes = new Map<number, string[]>()
  result.claims.forEach((claim) =>
    claim.citations.forEach((c) =>
      quotes.set(c.number, [...(quotes.get(c.number) ?? []), c.snippet]),
    ),
  )
  const cited = result.sources.filter((s) => quotes.has(s.number))
  const others = result.sources.filter((s) => !quotes.has(s.number))
  return (
    <section className='answer'>
      <p>
        {result.claims.map((claim, i) => (
          <span key={i}>
            {claim.text}{' '}
            {numbersOf(claim).map((n) => (
              <a key={n} className='cite' href={'#source-' + n}>
                [{n}]
              </a>
            ))}{' '}
          </span>
        ))}
      </p>
      <h2>Sources</h2>
      <ol className='sources'>
        {cited.map((s) => (
          <SourceCard key={s.number} source={s} quotes={quotes.get(s.number) ?? []} />
        ))}
      </ol>
      {others.length > 0 && (
        <details>
          <summary>Also retrieved ({others.length})</summary>
          <ol className='sources'>
            {others.map((s) => (
              <SourceCard key={s.number} source={s} quotes={[]} />
            ))}
          </ol>
        </details>
      )}
    </section>
  )
}
