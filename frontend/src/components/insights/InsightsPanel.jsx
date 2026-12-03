import { useState } from 'react'
import { api } from '../../api/client.js'
import { formatMetric, metricLabel } from '../../lib/display.js'

const SUGGESTED = [
  'Why is accuracy changing?',
  'What hyperparameters should I tune next?',
  'Is this version safe to keep in staging?',
]

export default function InsightsPanel({ versionId, versionLabel }) {
  const name = versionLabel || versionId
  const [question, setQuestion] = useState('')
  const [context, setContext] = useState('{}')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  const ask = async (q) => {
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      setResult(await api.askInsights({ versionId, question: q, modelContext: JSON.parse(context) }))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-lg bg-white p-4 shadow-sm">
      <h3 className="font-semibold">Ask the assistant</h3>
      <p className="mb-3 text-sm text-slate-500">
        Ask a question in plain English about {name ?? 'this version'}. The assistant reads the metrics above and explains
        what they suggest. Not sure what to ask? Click one of the suggestions.
      </p>
      <form onSubmit={(e) => { e.preventDefault(); if (question.trim()) ask(question) }} className="flex gap-2">
        <input
          data-testid="insights-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={`e.g. Is ${name ?? 'this version'} getting worse?`}
          className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
        />
        <button
          data-testid="insights-submit"
          disabled={!versionId || !question.trim() || loading}
          className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? 'Thinking…' : 'Ask'}
        </button>
      </form>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-slate-600">Advanced: add model settings or error messages (optional)</summary>
        <p className="mt-2 text-xs text-slate-500">Add your algorithm, hyperparameters, datasetInfo, or errors to make tuning and debugging advice more specific.</p>
        <textarea data-testid="insights-context" aria-label="Model context JSON" value={context} onChange={(e) => setContext(e.target.value)}
          rows={4} className="mt-2 w-full rounded border border-slate-300 p-2 font-mono text-xs"
          placeholder={'{"algorithm":"SVM","hyperparameters":{"C":1},"errors":[]}'} />
      </details>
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
          {result.forecasts?.length > 0 && <div data-testid="insights-forecasts">
            <p className="font-medium text-slate-600">Rough prediction for the next hour</p>
            <ul className="list-disc pl-5 text-slate-600">{result.forecasts.map((f) =>
              <li key={f.metric}>Next {f.metric === 'accuracy' ? 'accuracy' : metricLabel(f.metric).toLowerCase()} reading: about {formatMetric(f.metric, f.predictedMean)} around {new Date(f.forecastTimestamp).toLocaleString()} (based on {f.observations} hours of data)</li>)}</ul>
            <p className="mt-1 text-xs text-slate-500">This just extends the recent trend line. It's a rough guess, not a guarantee, and it doesn't explain why anything changed.</p>
          </div>}
          {result.evidence?.length > 0 && (
            <div>
              <p className="font-medium text-slate-600">What it looked at</p>
              <ul className="list-disc pl-5 text-slate-600">
                {result.evidence.map((e, i) => (
                  <li key={i}>{typeof e === 'string' ? e : `${metricLabel(e.metric)} for ${name} (ID ${e.versionId}), ${e.window}: ${e.detail}`}</li>
                ))}
              </ul>
            </div>
          )}
          {result.recommendations?.length > 0 && (
            <div>
              <p className="font-medium text-slate-600">What it suggests</p>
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
