import { Link } from 'react-router-dom'
import type { SearchHit } from '../../api/types'
import { ROUTES } from '../../constants/routes'
import Snippet from './Snippet'

type Props = { hit: SearchHit }

export default function SearchResultItem({ hit }: Props) {
  // The hit id is the document id, so the title links straight to the document page.
  return (
    <article>
      <h2>
        <Link to={ROUTES.document(hit.id)}>{hit.title}</Link>
      </h2>
      <div className='meta-line'>
        <span className='badge'>{hit.site_key}</span> <span className='url'>{hit.url}</span>
      </div>
      <Snippet text={hit.snippet} />
    </article>
  )
}
