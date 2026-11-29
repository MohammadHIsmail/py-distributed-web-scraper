type Props = {
  page: number
  hasNext: boolean
  onPage: (page: number) => void
  // Known only when the API returns a total (browsing a site); a search does not know how many pages exist.
  totalPages?: number
}

// The numbers to show: with a known total a window around the current page, otherwise the pages seen so far.
function pageNumbers(page: number, totalPages: number | undefined): number[] {
  if (totalPages === undefined) return Array.from({ length: page + 1 }, (_, i) => i)
  const start = Math.max(0, Math.min(page - 2, totalPages - 5))
  const end = Math.min(totalPages, start + 5)
  return Array.from({ length: end - start }, (_, i) => start + i)
}

// Previous, page numbers and Next. Pages are counted from 0 in code and shown from 1.
export default function Pagination({ page, hasNext, onPage, totalPages }: Props) {
  // A single page needs no controls.
  if (page === 0 && !hasNext) return null
  return (
    <nav className='pagination' aria-label='Pages'>
      <button className='secondary' disabled={page === 0} onClick={() => onPage(page - 1)}>Previous</button>
      {pageNumbers(page, totalPages).map((n) => (
        <button
          key={n}
          className={n === page ? 'page current' : 'page secondary'}
          aria-current={n === page ? 'page' : undefined}
          disabled={n === page}
          onClick={() => onPage(n)}
        >
          {n + 1}
        </button>
      ))}
      <button className='secondary' disabled={!hasNext} onClick={() => onPage(page + 1)}>Next</button>
    </nav>
  )
}
