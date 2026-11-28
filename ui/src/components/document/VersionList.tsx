import type { VersionSummary } from '../../api/types'

type Props = { versions: VersionSummary[]; selected: number | null; onSelect: (number: number) => void }

export default function VersionList({ versions, selected, onSelect }: Props) {
  // The open version's button is disabled, which also shows which one is selected.
  return (
    <ul>
      {versions.map((version) => (
        <li key={version.version_number}>
          <button onClick={() => onSelect(version.version_number)} disabled={selected === version.version_number}>
            Version {version.version_number}
          </button>{' '}
          {version.crawled_at}
        </li>
      ))}
    </ul>
  )
}