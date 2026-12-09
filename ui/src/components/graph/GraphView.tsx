import cytoscape from 'cytoscape'
import { useEffect, useRef } from 'react'
import type { Subgraph } from '../../api/types'

const COLORS: Record<string, string> = {
  Package: '#2563eb',
  License: '#16a34a',
  Keyword: '#9333ea',
  Category: '#ea580c',
  Registry: '#64748b',
}

type Props = {
  subgraph: Subgraph
  onSelectNode?: (id: number) => void
  onSelectEdge?: (id: number) => void
}

// Draws a subgraph. Click a node or an edge to tell the page which one. The drawing is rebuilt
// only when the subgraph changes, not when the page re-renders.
export default function GraphView({ subgraph, onSelectNode, onSelectEdge }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const handlers = useRef({ onSelectNode, onSelectEdge })

  useEffect(() => {
    handlers.current = { onSelectNode, onSelectEdge }
  })

  useEffect(() => {
    if (!box.current) return
    const known = new Set(subgraph.nodes.map((n) => n.id))
    const cy = cytoscape({
      container: box.current,
      elements: [
        ...subgraph.nodes.map((n) => ({
          data: { id: 'n' + n.id, nodeId: n.id, label: n.name, color: COLORS[n.type] ?? '#475569' },
        })),
        ...subgraph.edges
          .filter((e) => known.has(e.src) && known.has(e.dst))
          .map((e) => ({
            data: {
              id: 'e' + e.id,
              edgeId: e.id,
              source: 'n' + e.src,
              target: 'n' + e.dst,
              label: e.type,
            },
          })),
      ],
      layout: {
        name: 'cose',
        animate: false,
        nodeRepulsion: () => 40000,
        idealEdgeLength: () => 90,
        nodeOverlap: 20,
      },
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            width: 14,
            height: 14,
            label: '',
            color: '#e5e7eb',
            'font-size': 11,
            'text-valign': 'bottom',
            'text-margin-y': 4,
            'text-outline-color': '#0f1117',
            'text-outline-width': 2,
          },
        },
        { selector: 'node.hub', style: { width: 28, height: 28, label: 'data(label)' } },
        { selector: 'node:selected, node.hover', style: { label: 'data(label)', 'z-index': 10 } },
        {
          selector: 'edge',
          style: {
            width: 1,
            'line-color': '#64748b',
            opacity: 0.5,
            'target-arrow-color': '#64748b',
            'target-arrow-shape': 'triangle',
            'curve-style': 'haystack',
          },
        },
        {
          selector: 'edge:selected, edge.hover',
          style: {
            label: 'data(label)',
            color: '#e5e7eb',
            width: 2,
            opacity: 1,
            'curve-style': 'bezier',
          },
        },
      ],
    })
    const degrees = cy.nodes().map((n) => n.degree(false))
    const top = Math.max(...degrees, 0)
    cy.nodes()
      .filter((n) => n.degree(false) >= Math.max(top * 0.5, 5))
      .addClass('hub')
    cy.on('mouseover', 'node, edge', (event) => event.target.addClass('hover'))
    cy.on('mouseout', 'node, edge', (event) => event.target.removeClass('hover'))
    cy.on('tap', 'node', (event) => handlers.current.onSelectNode?.(event.target.data('nodeId')))
    cy.on('tap', 'edge', (event) => handlers.current.onSelectEdge?.(event.target.data('edgeId')))
    return () => cy.destroy()
  }, [subgraph])

  return <div ref={box} className='graph-view' role='img' aria-label='Knowledge graph' />
}
