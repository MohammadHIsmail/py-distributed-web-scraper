type Props = { page: number; hasNext: boolean; onPage: (page: number) => void }

// Previous and Next buttons. Pages are counted from 0 in code and shown from 1.
export default function Pagination({ page, hasNext, onPage }: Props) {
  // A single page needs no controls.
  if (page === 0 && !hasNext) return null
  return (
    <div className='pagination'>
      <button disabled={page === 0} onClick={() => onPage(page - 1)}>Previous</button>
      <span>Page {page + 1}</span>
      <button disabled={!hasNext} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  )
}
