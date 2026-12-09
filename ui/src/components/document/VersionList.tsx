import type { VersionSummary } from '../../api/types'
import { formatDateTime } from '../../utils/format'

type Props = {
  versions: VersionSummary[]
  selected: number | null
  onSelect: (number: number) => void
}

export default function VersionList({ versions, selected, onSelect }: Props) {
  // Until one is picked, the newest version is the one on screen.
  const shown = selected ?? Math.max(0, ...versions.map((v) => v.version_number))
  // The open version's button is disabled, which also shows which one is selected.
  return (
    <ul className='version-list'>
      {versions.map((version) => (
        <li key={version.version_number}>
          <button
            className={version.version_number === shown ? 'current' : 'secondary'}
            onClick={() => onSelect(version.version_number)}
            disabled={selected === version.version_number}
          >
            Version {version.version_number}
          </button>
          <time dateTime={version.crawled_at}>{formatDateTime(version.crawled_at)}</time>
        </li>
      ))}
    </ul>
  )
}
