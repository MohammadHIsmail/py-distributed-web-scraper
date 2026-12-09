import { useState, type SyntheticEvent } from 'react'
import AnswerView from '../components/ask/AnswerView'
import AppNav from '../components/layout/AppNav'
import { useAsk } from '../hooks/useAsk'
import { useSites } from '../hooks/useSites'

export default function AskPage() {
  const [question, setQuestion] = useState('')
  const [site, setSite] = useState('')
  const sites = useSites()
  const ask = useAsk()
  const submit = (event: SyntheticEvent) => {
    event.preventDefault()
    if (question.trim().length >= 3) ask.mutate({ question: question.trim(), site })
  }
  return (
    <main>
      <AppNav />
      <h1>Ask</h1>
      <form onSubmit={submit} className='toolbar'>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder='Ask a question about the crawled pages'
          aria-label='Question'
          maxLength={500}
        />
        <select value={site} onChange={(e) => setSite(e.target.value)} aria-label='Site'>
          <option value=''>All sites</option>
          {(sites.data ?? []).map((s) => (
            <option key={s.key} value={s.key}>
              {s.name}
            </option>
          ))}
        </select>
        <button type='submit' disabled={ask.isPending}>
          Ask
        </button>
      </form>
      {ask.isPending && <p>Thinking...</p>}
      {ask.error && <p role='alert'>{ask.error.message}</p>}
      {ask.data && <AnswerView result={ask.data} />}
    </main>
  )
}
