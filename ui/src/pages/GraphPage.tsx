import { useState } from 'react'
import EvidencePanel from '../components/graph/EvidencePanel'
import GraphView from '../components/graph/GraphView'
import AppNav from '../components/layout/AppNav'
import { useNeighbors, useNodeSearch } from '../hooks/useGraph'

export default function GraphPage() {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  const [root, setRoot] = useState<number | null>(null)
  const [depth, setDepth] = useState(1)
  const [edge, setEdge] = useState<number | null>(null)
  const found = useNodeSearch(query)
  const sub = useNeighbors(root, depth)
  const open = (id: number) => {
    setRoot(id)
    setEdge(null)
  }
  return (
    <main>
      <AppNav />
      <h1>Graph</h1>
      <form
        className='toolbar'
        onSubmit={(event) => {
          event.preventDefault()
          setQuery(text.trim())
        }}
      >
        <input
          name='node-search'
          id='graph-search'
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder='Find a package, license, keyword...'
          aria-label='Search nodes'
        />
        <select
          name='steps'
          id='graph-steps'
          value={depth}
          onChange={(e) => setDepth(Number(e.target.value))}
          aria-label='Steps'
        >
          {[1, 2, 3].map((d) => (
            <option key={d} value={d}>
              {d} step{d > 1 ? 's' : ''}
            </option>
          ))}
        </select>
        <button type='submit'>Find</button>
      </form>
      {found.error && <p role='alert'>{found.error.message}</p>}
      <ul className='node-hits'>
        {(found.data?.nodes ?? []).map((n) => (
          <li key={n.id}>
            <button type='button' onClick={() => open(n.id)}>
              {n.name}
            </button>{' '}
            <span className='badge'>{n.type}</span>{' '}
            <span className='meta-line'>{n.degree} links</span>
          </li>
        ))}
      </ul>
      {sub.error && <p role='alert'>{sub.error.message}</p>}
      {sub.data && (
        <>
          {sub.data.truncated && (
            <p className='meta-line'>Only part of the neighborhood is shown.</p>
          )}
          <GraphView subgraph={sub.data} onSelectNode={open} onSelectEdge={setEdge} />
        </>
      )}
      {edge !== null && <EvidencePanel edgeId={edge} />}
    </main>
  )
}
