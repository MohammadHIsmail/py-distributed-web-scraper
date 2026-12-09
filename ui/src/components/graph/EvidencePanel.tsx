import { useEdgeEvidence } from '../../hooks/useGraph'

// The proof of one edge: every page that states it, with the exact quote.
export default function EvidencePanel({ edgeId }: { edgeId: number }) {
  const { data, isPending, error } = useEdgeEvidence(edgeId)
  if (isPending) return <p>Loading evidence...</p>
  if (error) return <p role='alert'>{error.message}</p>
  return (
    <section className='evidence' aria-label='Evidence'>
      <h2>Evidence</h2>
      <ul>
        {data.evidence.map((e, i) => (
          <li key={i}>
            <a href={e.url} target='_blank' rel='noreferrer'>
              {e.url}
            </a>
            <span className='meta-line'>version {e.document_version}</span>
            <blockquote>{e.span}</blockquote>
          </li>
        ))}
      </ul>
    </section>
  )
}
