import { useQuery } from '@tanstack/react-query'
import { getDocument, getRawPage, getVersion, getVersions } from '../api/endpoints'
import { queryKeys } from '../constants/queryKeys'

export function useDocument(id: string | undefined) {
  return useQuery({
    queryKey: queryKeys.document(id),
    queryFn: () => getDocument(id!),
    enabled: id !== undefined,
  })
}

export function useVersions(id: string | undefined) {
  return useQuery({
    queryKey: queryKeys.versions(id),
    queryFn: () => getVersions(id!),
    enabled: id !== undefined,
  })
}

// An older version chosen in the list; fetched only once one is selected.
export function useVersion(id: string | undefined, number: number | null) {
  return useQuery({
    queryKey: queryKeys.version(id, number),
    queryFn: () => getVersion(id!, number!),
    enabled: id !== undefined && number !== null,
  })
}

// The raw HTML is large, so it is fetched only when the user opens the panel (enabled).
export function useRawPage(pageId: number | undefined, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.rawPage(pageId),
    queryFn: () => getRawPage(pageId!),
    enabled: enabled && pageId !== undefined,
  })
}
