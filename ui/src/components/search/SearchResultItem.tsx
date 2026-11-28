import { Link } from 'react-router-dom'
import type { SearchHit } from '../../api/types'
import { ROUTES } from '../../constants/routes'
import Snippet from './Snippet'

type Props = { hit: SearchHit }

export default function SearchResultItem({ hit }: Props) {
  // The hit id is the document id, so the title links straight to the document page.
  return (
    <article>
      <h2><Link to={ROUTES.document(hit.id)}>{hit.title}</Link></h2>
      <small>{hit.site_key} | {hit.url}</small>
      <Snippet text={hit.snippet} />
    </article>
  )
}