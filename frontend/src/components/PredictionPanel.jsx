import { useEffect, useState } from 'react'
import { api, usingMocks } from '../api/client.js'
import { CLASS_LABELS, FEATURE_INFO, isMammographic } from '../lib/display.js'

// "Try the live model": one input per feature (dropdowns where the dataset uses codes),
// then shows the answer in words with the model's confidence.
export default function PredictionPanel({ activeVersionId, labelFor = (id) => id }) {
  const [schema, setSchema] = useState(null)
  const [values, setValues] = useState({})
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
      if (!current) return
      setSchema(data)
      // Pre-fill with the model's sample input so Predict works straight away.
      const sample = data.sampleInput?.[0]
      const start = Array.isArray(sample)
        ? Object.fromEntries(data.featureNames.map((n, i) => [n, sample[i]]))
        : sample ?? {}
      setValues(Object.fromEntries(data.featureNames.map((n) => [n, String(start[n] ?? '')])))
    }).catch((err) => { if (current) setError(err.message) })
    return () => { current = false }
  }, [activeVersionId])

  if (usingMocks) return null

  const friendly = isMammographic(schema?.featureNames)

  const submit = async (event) => {
    event.preventDefault()
    setBusy(true); setError(null); setResult(null)
    try {
      const row = schema.featureNames.map((n) => Number(values[n]))
      if (schema.featureNames.some((name) => !String(values[name] ?? '').trim()) || row.some((x) => !Number.isFinite(x))) throw new Error('Fill in every field with a number.')
      setResult(await api.predict([row]))
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  // Probability of the predicted class, if the model reports probabilities.
  const prediction = result?.predictions?.[0]
  const confidence = result?.probabilities && result?.classes
    ? result.probabilities[0][result.classes.indexOf(prediction)]
    : null
  const answer = friendly ? CLASS_LABELS[prediction] ?? String(prediction) : String(prediction)

  return (
    <section className="mb-6 rounded-lg bg-white p-4 shadow-sm">
      <h3 className="font-semibold">Try the live model</h3>
      <p className="text-sm text-slate-500">
        {friendly
          ? 'Describe a breast mass from a mammogram. The live model predicts whether it is benign (harmless) or malignant (cancerous).'
          : 'Enter one value per feature. The live model returns its prediction.'}
      </p>
      {!activeVersionId && <p className="mt-2 text-sm text-slate-500">Deploy a version to make predictions.</p>}

      {schema && (
        <form onSubmit={submit} className="mt-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {schema.featureNames.map((name) => {
              const info = friendly ? FEATURE_INFO[name] : null
              const common = {
                value: values[name] ?? '',
                onChange: (e) => setValues({ ...values, [name]: e.target.value }),
                className: 'mt-1 w-full min-w-0 rounded-md border border-slate-300 px-2 py-1.5 text-sm',
                'data-testid': `prediction-field-${name}`,
              }
              return (
                <label key={name} className="block min-w-0 text-sm">
                  <span className="font-medium text-slate-700">{name}</span>
                  {info?.help && <span className="block text-xs text-slate-500">{info.help}</span>}
                  {info?.options ? (
                    <select {...common}>
                      {Object.entries(info.options).map(([code, text]) => <option key={code} value={code}>{text}</option>)}
                    </select>
                  ) : (
                    <input type="number" step="any" min={info?.min} max={info?.max} {...common} />
                  )}
                </label>
              )
            })}
          </div>
          <button
            data-testid="prediction-submit"
            disabled={busy}
            className="mt-3 rounded bg-indigo-600 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {busy ? 'Predicting…' : 'Predict'}
          </button>
        </form>
      )}

      {error && <p data-testid="prediction-error" className="mt-2 text-sm text-red-600">{error}</p>}
      {result && (
        <div data-testid="prediction-result" className="mt-4 rounded-md border border-slate-200 p-3 text-sm">
          <p className="text-lg">
            Prediction: <strong className={friendly && prediction === 1 ? 'text-red-700' : 'text-green-700'}>{answer}</strong>
            {confidence != null && <span className="text-slate-500"> ({Math.round(confidence * 100)}% estimated class probability)</span>}
          </p>
          {/* Selenium compares prediction-version's text to the raw version ID. Keep it ID-only. */}
          <p className="mt-1 break-all text-slate-600">
            Answered by <strong>{labelFor(result.versionId)}</strong>{' '}
            <span className="text-xs text-slate-400">(ID <span data-testid="prediction-version" className="font-mono">{result.versionId}</span>)</span>
          </p>
          {friendly && (
            <p className="mt-1 text-xs text-amber-700">
              {import.meta.env.VITE_DEMO_MODE === 'true'
                ? 'Demo model trained on made-up data. Not a medical prediction.'
                : 'Class project model trained on the public UCI mammographic mass dataset. Not a medical tool.'}
            </p>
          )}
          <p className="mt-2 break-all font-mono text-xs text-slate-400">
            Raw output: Predictions: {JSON.stringify(result.predictions)}
            {result.probabilities && <> · probabilities for classes {JSON.stringify(result.classes)}: {JSON.stringify(result.probabilities)}</>}
          </p>
        </div>
      )}
    </section>
  )
}
