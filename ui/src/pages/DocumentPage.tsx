import { useState } from 'react'
import { useParams } from 'react-router-dom'
import BlockView from '../components/document/BlockView'
import LinkList from '../components/document/LinkList'
import RawHtml from '../components/document/RawHtml'
import VersionList from '../components/document/VersionList'
import AppNav from '../components/layout/AppNav'
import { useDocument, useVersion, useVersions } from '../hooks/useDocument'

export default function DocumentPage() {
  const { id } = useParams()
  const [selected, setSelected] = useState<number | null>(null)
  const doc = useDocument(id)
  const versions = useVersions(id)
  // An older version loads only once one is picked; until then the current version is shown.
  const chosen = useVersion(id, selected)
  // Early returns come after every hook call, because hooks must run in the same order on each render.
  if (doc.isLoading) return <p>Loading...</p>
  if (doc.isError || !doc.data) return <p role='alert'>{doc.error?.message ?? 'Not found'}</p>
  const shown = chosen.data ?? doc.data.current
  return (
    <main>
      <AppNav />
      <h1>
        {shown.title} {doc.data.status === 'removed' && <em>(removed)</em>}
      </h1>
      <p className='meta'>
        Site: {doc.data.site} | Version {shown.version_number} | Source:{' '}
        <a href={doc.data.url} target='_blank' rel='noopener noreferrer'>
          {doc.data.url}
        </a>
      </p>
      {Object.entries(shown.fields ?? {}).length > 0 && (
        <dl>
          {Object.entries(shown.fields).map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      <h2>Version history</h2>
      <VersionList versions={versions.data ?? []} selected={selected} onSelect={setSelected} />
      <h2>Content</h2>
      {shown.blocks.map((block) => (
        <BlockView key={block.position} block={block} />
      ))}
      <h2>Links on this page</h2>
      <LinkList links={doc.data.links} />
      <RawHtml pageId={doc.data.page_id} />
    </main>
  )
}
