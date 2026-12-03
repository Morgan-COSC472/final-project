import { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import { useReleases } from '../hooks/useReleases.js'
import { HIGHER_IS_BETTER, formatMetric, metricLabel } from '../lib/display.js'
import PageHeader from '../components/PageHeader.jsx'
import Explainer from '../components/Explainer.jsx'
import MetricsChart from '../components/charts/MetricsChart.jsx'
import InsightsPanel from '../components/insights/InsightsPanel.jsx'

const METRICS = ['accuracy', 'recall', 'precision', 'f1', 'roc_auc', 'latency_ms']
const METRIC_HELP = {
  accuracy: 'Share of predictions the model got right.',
  recall: 'Of the masses that really were cancer, the share the model flagged. Misses are the costly mistake here.',
  precision: 'Of the masses the model flagged as cancer, the share that really were.',
  f1: 'One number balancing precision and recall.',
  roc_auc: 'How well the model ranks cancer above non-cancer, from 0.5 (guessing) to 1 (perfect).',
  latency_ms: 'How long the model takes to answer one request. Recorded on every prediction.',
}
const REFRESH_MS = 10_000

const avg = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length

// One plain sentence about the chart: range, and whether it's getting better or worse.
function summarize(buckets, metric, label) {
  if (!buckets?.length) return null
  const means = buckets.map((b) => b.mean)
  // A test-set score is measured once, so there's no trend to describe.
  if (means.length === 1) {
    const v = formatMetric(metric, means[0])
    return {
      latest: v, average: v, low: v, high: v, trend: 'one measurement',
      sentence: `${label}'s ${metricLabel(metric).toLowerCase()} was measured once: ${v}${metric === 'latency_ms' ? '' : ', on the held-out test set'}.`,
    }
  }
  const hours = Math.max(1, Math.round((new Date(buckets.at(-1).timestamp) - new Date(buckets[0].timestamp)) / 3_600_000))
  const n = Math.max(1, Math.min(3, Math.floor(means.length / 3)))
  const change = avg(means.slice(-n)) - avg(means.slice(0, n))
  // "Steady" if the change is under 1 percentage point (accuracy) or under 10% of the average (others).
  const threshold = metric === 'accuracy' ? 0.01 : Math.abs(avg(means)) * 0.1
  let trend = 'steady'
  if (Math.abs(change) >= threshold) trend = (change > 0) === (HIGHER_IS_BETTER[metric] ?? true) ? 'improving' : 'getting worse'
  return {
    latest: formatMetric(metric, means.at(-1)),
    average: formatMetric(metric, avg(means)),
    low: formatMetric(metric, Math.min(...means)),
    high: formatMetric(metric, Math.max(...means)),
    trend,
    sentence: `Over the last ${hours} hours, ${label}'s ${metricLabel(metric).toLowerCase()} ranged from ${formatMetric(metric, Math.min(...means))} to ${formatMetric(metric, Math.max(...means))}. The trend is ${trend}.`,
  }
}

export default function Monitoring() {
  const { versions, labelFor } = useReleases()
  const [versionId, setVersionId] = useState(null)
  const [metric, setMetric] = useState(METRICS[0])

  useEffect(() => {
    if (versions && !versionId) setVersionId((versions.find((v) => v.status === 'active') ?? versions[0])?.versionId)
  }, [versions, versionId])

  const { data: buckets, loading, error } = useApi(
    () => (versionId ? api.getMetrics({ versionId, name: metric }) : Promise.resolve([])),
    [versionId, metric],
    { refreshMs: REFRESH_MS },
  )

  const versionLabel = versionId ? labelFor(versionId) : ''
  const summary = summarize(buckets, metric, versionLabel)
  const trendColor = { improving: 'text-green-700', 'getting worse': 'text-red-700', steady: 'text-slate-700', 'one measurement': 'text-slate-500' }

  return (
    <>
      <PageHeader title="Monitoring & Insights" subtitle={`How well each version is doing. Updates every ${REFRESH_MS / 1000} seconds.`}>
        <div className="flex w-full min-w-0 flex-wrap gap-2 lg:w-auto">
          <label className="min-w-0 text-xs text-slate-500">
            Version
            <select
              data-testid="metric-version-select"
              value={versionId ?? ''}
              onChange={(e) => setVersionId(e.target.value)}
              className="mt-1 block min-w-0 max-w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
            >
              {versions?.map((v) => (
                <option key={v.versionId} value={v.versionId}>{v.label}{v.status === 'active' ? ' (live)' : ''}</option>
              ))}
            </select>
          </label>
          <label className="min-w-0 text-xs text-slate-500">
            Measure
            <select
              data-testid="metric-name-select"
              value={metric}
              onChange={(e) => setMetric(e.target.value)}
              className="mt-1 block min-w-0 max-w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
            >
              {METRICS.map((m) => <option key={m} value={m}>{metricLabel(m)}</option>)}
            </select>
          </label>
        </div>
      </PageHeader>

      <Explainer>
        This page answers "is the model still doing a good job?" Pick a version and a measure.{' '}
        <strong>{metricLabel(metric)}</strong>: {METRIC_HELP[metric]} If a newly deployed version looks worse than the
        old one here, roll back on the Deployments page.
      </Explainer>

      {summary && (
        <div data-testid="metrics-summary" className="mb-4 rounded-lg bg-white p-4 shadow-sm">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[['Latest', summary.latest], ['Average', summary.average], ['Lowest', summary.low], ['Highest', summary.high]].map(([k, v]) => (
              <div key={k}>
                <p className="text-xs text-slate-500">{k}</p>
                <p className="text-lg font-semibold">{v}</p>
              </div>
            ))}
            <div>
              <p className="text-xs text-slate-500">Trend</p>
              <p className={`text-lg font-semibold ${trendColor[summary.trend]}`}>{summary.trend}</p>
            </div>
          </div>
          <p className="mt-3 text-sm text-slate-600">{summary.sentence}</p>
        </div>
      )}

      {error && <p className="mb-4 text-sm text-red-600">{error.message}</p>}
      {loading && !buckets
        ? <p className="text-sm text-slate-500">Loading metrics…</p>
        : <MetricsChart buckets={buckets} metric={metric} versionLabel={versionLabel} />}

      <div className="mt-6">
        <InsightsPanel key={versionId} versionId={versionId} versionLabel={versionLabel} />
      </div>
    </>
  )
}
