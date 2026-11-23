// ===================== OWNED BY: AI insights =====================
// Calls POST /insights with { modelId, versionId, question } and shows
// { answer, evidence, recommendations } (docs/api-contract.md).
// Working as-is against mock data. The insights owner can restyle it and decide how
// `evidence` items are displayed once the real response shape is settled.
// ===================================================================
import { useState } from 'react'
import { api } from '../../api/client.js'

const SUGGESTED = [
  'Why is accuracy changing?',
  'What hyperparameters should I tune next?',
  'Is this version safe to keep in staging?',
]

export default function InsightsPanel({ versionId }) {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  const ask = async (q) => {
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      setResult(await api.askInsights({ versionId, question: q }))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-lg bg-white p-4 shadow-sm">
      <h3 className="mb-3 font-semibold">Ask the assistant</h3>
      <form onSubmit={(e) => { e.preventDefault(); if (question.trim()) ask(question) }} className="flex gap-2">
        <input
          data-testid="insights-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={`Ask about ${versionId ?? 'this version'}…`}
          className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
        />
        <button
          data-testid="insights-submit"
          disabled={!versionId || !question.trim() || loading}
          className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? 'Thinking…' : 'Ask'}
        </button>
      </form>
      <div className="mt-2 flex flex-wrap gap-2">
        {SUGGESTED.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => { setQuestion(q); ask(q) }}
            disabled={!versionId || loading}
            className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-600 hover:bg-slate-200"
          >
            {q}
          </button>
        ))}
      </div>

      {error && <p data-testid="insights-error" className="mt-3 text-sm text-red-600">{error}</p>}
      {result && (
        <div data-testid="insights-answer" className="mt-4 space-y-3 text-sm">
          <p>{result.answer}</p>
          {result.evidence?.length > 0 && (
            <div>
              <p className="font-medium text-slate-600">Evidence</p>
              <ul className="list-disc pl-5 text-slate-600">
                {result.evidence.map((e, i) => (
                  <li key={i}>{typeof e === 'string' ? e : `${e.metric} (${e.versionId}, ${e.window}): ${e.detail}`}</li>
                ))}
              </ul>
            </div>
          )}
          {result.recommendations?.length > 0 && (
            <div>
              <p className="font-medium text-slate-600">Recommendations</p>
              <ul className="list-disc pl-5 text-slate-600">
                {result.recommendations.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
