//one content block, chosen by its type
import type { Block } from '../../api/types'

type Props = { block: Block }

export default function BlockView({ block }: Props) {
  switch (block.type) {
    case 'heading': {
      // Clamp the level to h1-h6, so odd data cannot produce an invalid tag.
      const Tag = ('h' + Math.min(6, Math.max(1, block.level ?? 2))) as 'h2'
      return <Tag>{block.text}</Tag>
    }
    case 'paragraph':
      return <p>{block.text}</p>
    case 'list': {
      // '?? []' tolerates a list block that carries no items.
      const items = (block.data.items ?? []).map((item, i) => <li key={i}>{item}</li>)
      return block.data.ordered ? <ol>{items}</ol> : <ul>{items}</ul>
    }
    case 'table':
      return (
        <table>
          {block.data.headers && block.data.headers.length > 0 && (
            <thead>
              <tr>
                {block.data.headers.map((h, i) => (
                  <th key={i}>{h}</th>
                ))}
              </tr>
            </thead>
          )}
          <tbody>
            {(block.data.rows ?? []).map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )
    // <pre> keeps the whitespace; the text is rendered as text, never as HTML.
    case 'code':
      return <pre>{block.text}</pre>
  }
}
