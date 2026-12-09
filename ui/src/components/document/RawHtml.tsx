// the raw page is shown as plain text, never as markup
import { useState } from 'react'
import { useRawPage } from '../../hooks/useDocument'

type Props = { pageId: number }

export default function RawHtml({ pageId }: Props) {
  const [open, setOpen] = useState(false)
  // Passing 'open' means the large HTML is downloaded only once the panel is opened.
  const raw = useRawPage(pageId, open)
  return (
    <section>
      <button onClick={() => setOpen(!open)}>{open ? 'Hide' : 'Show'} raw HTML</button>
      {open && raw.data && <pre>{raw.data.html}</pre>}
    </section>
  )
}
