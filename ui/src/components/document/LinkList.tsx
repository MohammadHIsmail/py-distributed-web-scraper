import type { DocumentLink } from '../../api/types'

type Props = { links: DocumentLink[] }

export default function LinkList({ links }: Props) {
  if (links.length === 0) return <p>No links.</p>
  // Fall back to the URL for links with no text, such as image links.
  return (
    <ul>
      {links.map((link, i) => (
        <li key={i}>
          {link.link_text || link.target_url} ({link.target_url})
        </li>
      ))}
    </ul>
  )
}
