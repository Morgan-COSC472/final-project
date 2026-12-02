import { useEffect, useState } from 'react'
import { api, usingMocks } from '../api/client.js'

export default function PredictionPanel({ activeVersionId }) {
  const [schema, setSchema] = useState(null)
  const [input, setInput] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let current = true
    setResult(null)
    setSchema(null)
    setError(null)
    if (!activeVersionId || usingMocks) return
    api.getSchema().then((data) => {
      if (current) { setSchema(data); setInput(JSON.stringify(data.sampleInput)) }
    }).catch((err) => { if (current) setError(err.message) })
    return () => { current = false }
  }, [activeVersionId])
  if (usingMocks) return null
  const submit = async (event) => {
    event.preventDefault()
    setBusy(true); setError(null); setResult(null)
    try { setResult(await api.predict(JSON.parse(input))) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return (
    <section className="mb-6 rounded-lg bg-white p-4 shadow-sm">
      <h3 className="font-semibold">Try the active model</h3>
      {!activeVersionId && <p className="text-sm text-slate-500">Deploy a version to make predictions.</p>}
      {schema && <form onSubmit={submit} className="mt-3 space-y-2">
        <label className="block text-sm">Feature order: {schema.featureNames.join(', ')}
          <textarea data-testid="prediction-input" value={input} onChange={(e) => setInput(e.target.value)}
            className="mt-2 block w-full rounded border border-slate-300 p-2 font-mono text-sm" rows={3} />
        </label>
        <button data-testid="prediction-submit" disabled={busy}
          className="rounded bg-indigo-600 px-3 py-2 text-sm text-white disabled:opacity-50">{busy ? 'Predicting…' : 'Predict'}</button>
      </form>}
      {error && <p data-testid="prediction-error" className="mt-2 text-sm text-red-600">{error}</p>}
      {result && <div data-testid="prediction-result" className="mt-3 break-all text-sm">
        <p>Version: <span data-testid="prediction-version">{result.versionId}</span></p>
        <p>Predictions: {JSON.stringify(result.predictions)}</p>
        {result.probabilities && <p>Probabilities (classes {JSON.stringify(result.classes)}): {JSON.stringify(result.probabilities)}</p>}
      </div>}
    </section>
  )
}
