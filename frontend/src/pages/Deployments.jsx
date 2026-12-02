import { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { useReleases } from '../hooks/useReleases.js'
import PageHeader from '../components/PageHeader.jsx'
import PredictionPanel from '../components/PredictionPanel.jsx'
import StatusBadge from '../components/StatusBadge.jsx'

export default function Deployments() {
  const { versions, deployments, loading, error, reload } = useReleases()
  const [busy, setBusy] = useState(null) // versionId being deployed, or 'rollback'
  const [message, setMessage] = useState(null)
  const [rollbackTarget, setRollbackTarget] = useState('')

  const active = versions?.find((v) => v.status === 'active')
  const rollbackOptions = versions?.filter((v) => v.status === 'previously deployed') ?? []

  useEffect(() => {
    if (!rollbackOptions.some((v) => v.versionId === rollbackTarget)) {
      setRollbackTarget(rollbackOptions.at(-1)?.versionId ?? '')
    }
  }, [rollbackOptions, rollbackTarget])

  const run = async (key, action, label) => {
    setBusy(key)
    setMessage(null)
    try {
      const res = await action()
      setMessage({ type: 'ok', text: `${label}: ${res.activeVersionId} is now active` })
      reload()
    } catch (err) {
      setMessage({ type: 'err', text: err.message })
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <PageHeader title="Deployments" subtitle="Promote a version to staging, or roll back to one deployed earlier." />

      {message && (
        <p
          data-testid="deploy-message"
          className={`mb-4 rounded-md px-3 py-2 text-sm ${message.type === 'ok' ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}
        >
          {message.text}
        </p>
      )}
      {loading && <p className="text-sm text-slate-500">Loading…</p>}
      {error && <p className="text-sm text-red-600">{error.message}</p>}

      {versions && (
        <>
          <div className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-lg bg-white p-4 shadow-sm">
              <p className="text-sm text-slate-500">Active on staging</p>
              <p data-testid="active-version" className="break-all text-xl font-semibold">{active?.versionId ?? '—'}</p>
              {active && <p className="font-mono text-xs text-slate-400">{active.commitSha}</p>}
            </div>
            <div className="rounded-lg bg-white p-4 shadow-sm">
              <p className="mb-2 text-sm text-slate-500">Roll back to</p>
              <div className="flex gap-2">
                <select
                  data-testid="rollback-select"
                  value={rollbackTarget}
                  onChange={(e) => setRollbackTarget(e.target.value)}
                  disabled={!rollbackOptions.length}
                  className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                >
                  {!rollbackOptions.length && <option value="">No earlier deployments</option>}
                  {rollbackOptions.map((v) => <option key={v.versionId} value={v.versionId}>{v.versionId} ({v.commitSha})</option>)}
                </select>
                <button
                  data-testid="rollback-button"
                  onClick={() => run('rollback', () => api.rollback(rollbackTarget), 'Rolled back')}
                  disabled={!rollbackTarget || !!busy}
                  className="rounded-md border border-red-300 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  {busy === 'rollback' ? 'Rolling back…' : 'Roll back'}
                </button>
              </div>
            </div>
          </div>

          <PredictionPanel activeVersionId={deployments.activeVersionId} />

          <h3 className="mb-2 font-semibold">Versions</h3>
          <div className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {versions.map((v) => (
              <div key={v.versionId} className="rounded-lg bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="break-all font-medium">{v.versionId}</span>
                  <StatusBadge status={v.status} />
                </div>
                <p className="mt-1 font-mono text-xs text-slate-400">{v.commitSha}</p>
                <button
                  data-testid={`deploy-button-${v.versionId}`}
                  onClick={() => run(v.versionId, () => api.deploy(v.versionId), 'Deployed')}
                  disabled={v.status === 'active' || !!busy}
                  className="mt-3 w-full rounded-md bg-indigo-600 py-1.5 text-sm text-white hover:bg-indigo-700 disabled:opacity-40"
                >
                  {busy === v.versionId ? 'Deploying…' : v.status === 'active' ? 'Active' : 'Deploy'}
                </button>
              </div>
            ))}
          </div>

          <h3 className="mb-2 font-semibold">Release history</h3>
          <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
            <table data-testid="release-history" className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr><th className="p-3">Deployment</th><th>Version</th><th>Status</th><th>When</th></tr>
              </thead>
              <tbody>
                {[...deployments.history].reverse().map((d) => (
                  <tr key={d.deploymentId} className="border-b border-slate-100">
                    <td className="p-3 font-mono text-xs">{d.deploymentId}</td>
                    <td>{d.versionId}</td>
                    <td><StatusBadge status={d.status} /></td>
                    <td className="text-xs text-slate-500">{new Date(d.createdAt).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
}
