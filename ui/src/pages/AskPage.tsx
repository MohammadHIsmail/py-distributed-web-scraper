import { useState, type SyntheticEvent } from 'react'
import AnswerView from '../components/ask/AnswerView'
import AppNav from '../components/layout/AppNav'
import { useAsk } from '../hooks/useAsk'
import { useSites } from '../hooks/useSites'

export default function AskPage() {
  const [question, setQuestion] = useState('')
  const [site, setSite] = useState('')
  const [mode, setMode] = useState<'rag' | 'graph'>('rag')
  const sites = useSites()
  const ask = useAsk()
  const submit = (event: SyntheticEvent) => {
    event.preventDefault()
    if (question.trim().length >= 3) ask.mutate({ question: question.trim(), site, mode })
  }
  return (
    <main>
      <AppNav />
      <h1>Ask</h1>
      <form onSubmit={submit} className='toolbar'>
        <input
          name='question'
          id='ask-question'
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder='Ask a question about the crawled pages'
          aria-label='Question'
          maxLength={500}
        />
        <select
          name='site'
          id='ask-site'
          value={site}
          onChange={(e) => setSite(e.target.value)}
          aria-label='Site'
        >
          <option value=''>All sites</option>
          {(sites.data ?? []).map((s) => (
            <option key={s.key} value={s.key}>
              {s.name}
            </option>
          ))}
        </select>
        <select
          name='mode'
          id='ask-mode'
          value={mode}
          onChange={(e) => setMode(e.target.value as 'rag' | 'graph')}
          aria-label='Mode'
        >
          <option value='rag'>RAG</option>
          <option value='graph'>GraphRAG</option>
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
