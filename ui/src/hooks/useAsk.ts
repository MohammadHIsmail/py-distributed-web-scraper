import { useMutation } from '@tanstack/react-query'
import { askQuestion, getAsk } from '../api/endpoints'
import type { AskDone } from '../api/types'

const POLL_MS = 2000
const MAX_POLLS = 60 // about two minutes, then give up
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export type AskVars = { question: string; site: string; mode?: 'rag' | 'graph' }

// Sends the question; when the API says 202 (still working) it asks again every two seconds.
export function useAsk() {
  return useMutation({
    mutationFn: async (vars: AskVars): Promise<AskDone> => {
      let reply = await askQuestion(vars.question, vars.site, vars.mode ?? 'rag')
      let polls = 0
      while (reply.status === 'queued') {
        if (polls++ >= MAX_POLLS)
          throw new Error('The answer is taking too long. Try again in a moment.')
        await sleep(POLL_MS)
        reply = await getAsk(reply.id)
      }
      return reply
    },
  })
}
