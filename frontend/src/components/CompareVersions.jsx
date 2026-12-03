import { formatMetric, metricLabel, describeSettings } from '../lib/display.js'
import StatusBadge from './StatusBadge.jsx'

const SCORES = ['accuracy', 'recall', 'precision', 'f1', 'roc_auc']

// Every version side by side on the same held-out test cases. The best score in each column is highlighted.
export default function CompareVersions({ versions, cards }) {
  if (!versions?.length) return null
  const best = Object.fromEntries(SCORES.map((s) => {
    const values = versions.map((v) => cards[v.versionId]?.testMetrics?.[s]).filter((x) => x != null)
    return [s, values.length > 1 ? Math.max(...values) : null]
  }))
  const anyScores = versions.some((v) => cards[v.versionId]?.testMetrics)

  return (
    <section data-testid="compare-versions" className="mb-6 min-w-0">
      <h3 className="font-semibold">Compare versions</h3>
      <p className="mb-2 text-xs text-slate-500">
        {anyScores
          ? 'Scores on the same 119 held-out test cases, so they compare fairly. Green = best in its column. Recall is the share of real cancers the model caught.'
          : 'Scores appear here for versions trained from the team dataset (run the app with --real).'}
      </p>
      <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 text-slate-500">
            <tr>
              <th className="p-3">Version</th>
              <th className="pr-3">Model and settings</th>
              {SCORES.map((s) => <th key={s} className="whitespace-nowrap pr-3">{metricLabel(s).replace(' (cancers caught)', '')}</th>)}
            </tr>
          </thead>
          <tbody>
            {versions.map((v) => {
              const card = cards[v.versionId]
              return (
                <tr key={v.versionId} className="border-b border-slate-100 align-top">
                  <td className="p-3">
                    <span className="block font-medium">{v.label}</span>
                    <StatusBadge status={v.status} />
                  </td>
                  <td className="min-w-48 py-3 pr-3">
                    <span className="block">{card?.algorithm ?? 'Unknown model'}</span>
                    <span className="block text-xs text-slate-500">{describeSettings(card?.hyperparameters)}</span>
                  </td>
                  {SCORES.map((s) => {
                    const value = card?.testMetrics?.[s]
                    const isBest = value != null && value === best[s]
                    return (
                      <td key={s} className={`py-3 pr-3 ${isBest ? 'font-semibold text-green-700' : ''}`}>
                        {value == null ? '—' : formatMetric(s, value)}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
