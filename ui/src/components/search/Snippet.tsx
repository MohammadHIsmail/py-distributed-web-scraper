// renders highlights as <mark>; no HTML is ever inserted, so scraped text cannot run scripts
import { splitSnippet } from '../../utils/snippet'

type Props = { text: string }

export default function Snippet({ text }: Props) {
  // Index keys are safe here: the parts are only rebuilt when the snippet changes, never reordered.
  return (
    <p>
      {splitSnippet(text).map((part, index) =>
        part.highlighted ? (
          <mark key={index}>{part.text}</mark>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </p>
  )
}
