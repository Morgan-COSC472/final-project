// Hosts the monitoring chart and the insights panel. Version picker, metric picker,
// 10-second refresh, and data loading are already wired; see MetricsChart.jsx and InsightsPanel.jsx.
import { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { useApi } from '../hooks/useApi.js'
import { useReleases } from '../hooks/useReleases.js'
import PageHeader from '../components/PageHeader.jsx'
import MetricsChart from '../components/charts/MetricsChart.jsx'
import InsightsPanel from '../components/insights/InsightsPanel.jsx'

// PLACEHOLDER metric names: agree on the real ones with the team (docs/team-workflow.md step 1).
const METRICS = ['accuracy', 'latency_ms']
const REFRESH_MS = 10_000

export default function Monitoring() {
  const { versions } = useReleases()
  const [versionId, setVersionId] = useState(null)
  const [metric, setMetric] = useState(METRICS[0])

  // Default to the active version once versions load
  useEffect(() => {
    if (versions && !versionId) setVersionId((versions.find((v) => v.status === 'active') ?? versions[0])?.versionId)
  }, [versions, versionId])

  const { data: buckets, loading, error } = useApi(
    () => (versionId ? api.getMetrics({ versionId, name: metric }) : Promise.resolve([])),
    [versionId, metric],
    { refreshMs: REFRESH_MS },
  )

  return (
    <>
      <PageHeader title="Monitoring & Insights" subtitle={`Performance by version. Refreshes every ${REFRESH_MS / 1000} seconds.`}>
        <div className="flex gap-2">
          <select
            data-testid="metric-version-select"
            value={versionId ?? ''}
            onChange={(e) => setVersionId(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            {versions?.map((v) => <option key={v.versionId} value={v.versionId}>{v.versionId} ({v.status})</option>)}
          </select>
          <select
            data-testid="metric-name-select"
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            {METRICS.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
      </PageHeader>

      {error && <p className="mb-4 text-sm text-red-600">{error.message}</p>}
      {loading && !buckets ? <p className="text-sm text-slate-500">Loading metrics…</p> : <MetricsChart buckets={buckets} metric={metric} />}

      <div className="mt-6">
        <InsightsPanel key={versionId} versionId={versionId} />
      </div>
    </>
  )
}
