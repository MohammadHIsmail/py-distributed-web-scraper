import { useQuery } from '@tanstack/react-query'
import { getEdgeEvidence, getNeighbors, searchNodes } from '../api/endpoints'

export const useNodeSearch = (q: string) =>
  useQuery({
    queryKey: ['graph', 'nodes', q],
    queryFn: () => searchNodes(q),
    enabled: q.trim().length >= 2,
  })

export const useNeighbors = (id: number | null, depth: number) =>
  useQuery({
    queryKey: ['graph', 'neighbors', id, depth],
    queryFn: () => getNeighbors(id as number, depth),
    enabled: id !== null,
  })

export const useEdgeEvidence = (id: number | null) =>
  useQuery({
    queryKey: ['graph', 'evidence', id],
    queryFn: () => getEdgeEvidence(id as number),
    enabled: id !== null,
  })
