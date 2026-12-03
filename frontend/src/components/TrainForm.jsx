import { useState } from 'react'
import { api, usingMocks } from '../api/client.js'
import { formatMetric } from '../lib/display.js'

// The settings each algorithm exposes, with plain-English hints. Ranges match the registry's
// validation (registry_service/training.py), which has the final say.
const ALGORITHMS = {
  xgboost: {
    name: 'XGBoost',
    about: 'Many small decision trees, each correcting the last. Grace’s best model.',
    fields: [
      { key: 'n_estimators', label: 'Number of trees', type: 'integer', min: 10, max: 1000, step: 10, value: 100,
        hint: 'More trees can learn more, but take longer and may memorize the training data. Grace used 100.' },
      { key: 'max_depth', label: 'Tree depth', type: 'integer', min: 1, max: 10, step: 1, value: 3,
        hint: 'How many questions each tree may ask. Deeper = more complex patterns. Grace used 3.' },
      { key: 'learning_rate', label: 'Learning rate', type: 'number', min: 0.01, max: 1, step: 0.01, value: 0.1,
        hint: 'How strongly each tree corrects the last. Smaller is more careful and usually needs more trees. Grace used 0.1.' },
      { key: 'scale_pos_weight', label: 'Cancer weight', type: 'number', min: 0.5, max: 5, step: 0.1, value: 1,
        hint: 'How much a missed cancer counts while training. Above 1 gives positive cases more weight; compare measured recall and precision. Grace used 1.' },
    ],
  },
  svm: {
    name: 'SVM',
    about: 'Draws the best boundary between benign and malignant cases. Grace’s second model.',
    fields: [
      { key: 'C', label: 'C (strictness)', type: 'number', min: 0.01, max: 100, step: 0.1, value: 1,
        hint: 'Higher = fits the training cases more tightly, but may memorize noise. Lower = smoother, simpler boundary. Grace used 1.' },
      { key: 'kernel', label: 'Boundary shape', type: 'choice', value: 'rbf',
        options: { rbf: 'Curved (rbf)', linear: 'Straight line (linear)' },
        hint: 'A curved boundary can fit more complex patterns. Grace used curved.' },
      { key: 'class_weight', label: 'Class balance', type: 'choice', value: 'none',
        options: { none: 'Treat both equally', balanced: 'Balanced (more weight to cancer)' },
        hint: 'Balanced gives the rarer class (cancer) more say, which usually catches more cancers. Grace used equal.' },
    ],
  },
}

const defaultsFor = (algorithm) => Object.fromEntries(ALGORITHMS[algorithm].fields.map((f) => [f.key, String(f.value)]))

export default function TrainForm({ nextLabel, onTrained }) {
  const [algorithm, setAlgorithm] = useState('xgboost')
  const [values, setValues] = useState(defaultsFor('xgboost'))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const demo = import.meta.env.VITE_DEMO_MODE === 'true'
  const spec = ALGORITHMS[algorithm]

  const choose = (next) => { setAlgorithm(next); setValues(defaultsFor(next)); setError(null) }

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null); setResult(null)
    try {
      const hyperparameters = Object.fromEntries(spec.fields.map((f) => {
        if (f.type === 'choice') return [f.key, values[f.key]]
        const n = Number(values[f.key])
        if (values[f.key] === '' || !Number.isFinite(n)) throw new Error(`${f.label} needs a number.`)
        return [f.key, n]
      }))
      const trained = await api.trainVersion({ algorithm, hyperparameters })
      setResult({ ...trained, label: nextLabel })
      onTrained?.(trained)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} data-testid="train-form" className="min-w-0 space-y-3 rounded-lg bg-white p-4 shadow-sm">
      <div>
        <h3 className="font-semibold">Train a new version</h3>
        <p className="text-xs text-slate-500">
          Pick a model type and adjust its settings. The server trains it on the team's mammogram dataset and scores it on
          the same test cases as every other version. It's saved as {nextLabel}, not made live.
        </p>
      </div>

      {(demo || usingMocks) && (
        <p className="rounded bg-amber-50 p-2 text-xs text-amber-800">
          Training uses the real dataset, so it's off in demo mode. Start the app with <code>python infra/dev.py --real</code>.
        </p>
      )}

      <div className="flex gap-2" role="radiogroup" aria-label="Model type">
        {Object.entries(ALGORITHMS).map(([key, a]) => (
          <button
            key={key}
            type="button"
            role="radio"
            aria-checked={algorithm === key}
            data-testid={`train-algorithm-${key}`}
            onClick={() => choose(key)}
            className={`flex-1 rounded-md border px-3 py-1.5 text-sm ${algorithm === key ? 'border-indigo-600 bg-indigo-50 font-medium text-indigo-700' : 'border-slate-300 text-slate-600'}`}
          >
            {a.name}
          </button>
        ))}
      </div>
      <p className="text-xs text-slate-500">{spec.about}</p>

      {spec.fields.map((f) => (
        <label key={f.key} className="block text-sm">
          <span className="text-slate-700">{f.label}</span>
          {f.type === 'choice' ? (
            <select
              data-testid={`train-field-${f.key}`}
              value={values[f.key]}
              onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            >
              {Object.entries(f.options).map(([v, text]) => <option key={v} value={v}>{text}</option>)}
            </select>
          ) : (
            <input
              data-testid={`train-field-${f.key}`}
              type="number"
              min={f.min}
              max={f.max}
              step={f.type === 'integer' ? 1 : 'any'}
              value={values[f.key]}
              onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
            />
          )}
          <span className="block text-xs text-slate-500">{f.hint}</span>
        </label>
      ))}

      {error && <p data-testid="train-error" className="text-sm text-red-600">{error}</p>}
      {result && (
        <div data-testid="train-result" className="rounded-md bg-green-50 p-3 text-sm text-green-800">
          <p className="font-medium">Trained {result.label}.</p>
          <p>
            Accuracy {formatMetric('accuracy', result.testMetrics.accuracy)}, catches{' '}
            {formatMetric('recall', result.testMetrics.recall)} of cancers, precision{' '}
            {formatMetric('precision', result.testMetrics.precision)}.
          </p>
          <p className="mt-1 text-xs">Compare it with the others below. To use it, deploy it on the Deployments page.</p>
        </div>
      )}

      <button
        data-testid="train-submit"
        disabled={busy || demo || usingMocks}
        className="w-full rounded-md bg-indigo-600 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {busy ? 'Training… (a few seconds)' : `Train ${spec.name}`}
      </button>
    </form>
  )
}
