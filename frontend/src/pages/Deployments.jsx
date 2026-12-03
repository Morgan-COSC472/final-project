import { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { useReleases } from '../hooks/useReleases.js'
import { useVersionCards } from '../hooks/useVersionCards.js'
import { shortId } from '../lib/display.js'
import PageHeader from '../components/PageHeader.jsx'
import Explainer from '../components/Explainer.jsx'
import PredictionPanel from '../components/PredictionPanel.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import CompareVersions from '../components/CompareVersions.jsx'

const ACTION_LABELS = { deploy: 'Made live', rollback: 'Rolled back to' }

export default function Deployments() {
  const { versions, deployments, labelFor, loading, error, reload } = useReleases()
  const cards = useVersionCards(versions)
  const [busy, setBusy] = useState(null) // versionId being deployed, or 'rollback'
  const [message, setMessage] = useState(null)
  const [rollbackTarget, setRollbackTarget] = useState('')

  const active = versions?.find((v) => v.status === 'active')
  // The registry only allows rolling back to a version that was live before.
  const rollbackOptions = versions?.filter((v) => v.status === 'previously deployed') ?? []

  useEffect(() => {
    if (!rollbackOptions.some((v) => v.versionId === rollbackTarget)) {
      setRollbackTarget(rollbackOptions.at(-1)?.versionId ?? '')
    }
  }, [rollbackOptions, rollbackTarget])

  const run = async (key, action, verb) => {
    setBusy(key)
    setMessage(null)
    try {
      const res = await action()
      setMessage({ type: 'ok', text: `${verb} ${labelFor(res.activeVersionId)}. It's now the live version.` })
      reload()
    } catch (err) {
      setMessage({ type: 'err', text: err.message })
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <PageHeader title="Deployments" subtitle="Choose which version is live, and switch back if something goes wrong." />

      <Explainer>
        Only one version is <strong>live</strong> at a time. It's the one that answers predictions. Make a different
        version live with <strong>Deploy</strong>. If it turns out worse, <strong>Roll back</strong> switches to a version
        that was live before. Try it: predict below, roll back, then predict again and see which version answers.
      </Explainer>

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
            <div className="min-w-0 rounded-lg bg-white p-4 shadow-sm">
              <p className="text-sm text-slate-500">Live right now</p>
              <p className="text-2xl font-semibold">{active?.label ?? 'Nothing deployed yet'}</p>
              {/* Selenium compares this element's text to the raw version ID. Keep it ID-only. */}
              <p className="mt-1 text-xs text-slate-400">
                ID <span data-testid="active-version" className="break-all font-mono">{active?.versionId ?? '—'}</span>
              </p>
              {active && <p className="text-xs text-slate-400">Built from commit <span className="font-mono">{shortId(active.commitSha)}</span></p>}
            </div>
            <div className="min-w-0 rounded-lg bg-white p-4 shadow-sm">
              <p className="text-sm text-slate-500">Roll back to an earlier live version</p>
              <div className="mt-2 flex gap-2">
                <select
                  data-testid="rollback-select"
                  value={rollbackTarget}
                  onChange={(e) => setRollbackTarget(e.target.value)}
                  disabled={!rollbackOptions.length}
                  className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
                >
                  {!rollbackOptions.length && <option value="">No earlier live versions</option>}
                  {rollbackOptions.map((v) => (
                    <option key={v.versionId} value={v.versionId}>{v.label} (commit {shortId(v.commitSha)})</option>
                  ))}
                </select>
                <button
                  data-testid="rollback-button"
                  onClick={() => run('rollback', () => api.rollback(rollbackTarget), 'Rolled back to')}
                  disabled={!rollbackTarget || !!busy}
                  className="rounded-md border border-red-300 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  {busy === 'rollback' ? 'Rolling back…' : 'Roll back'}
                </button>
              </div>
            </div>
          </div>

          <PredictionPanel activeVersionId={deployments.activeVersionId} labelFor={labelFor} />

          <CompareVersions versions={versions} cards={cards} />

          <h3 className="mb-2 font-semibold">All versions</h3>
          <div className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {versions.map((v) => (
              <div key={v.versionId} className="min-w-0 rounded-lg bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">{v.label}</span>
                  <StatusBadge status={v.status} />
                </div>
                <p className="mt-1 font-mono text-xs text-slate-400" title={`${v.versionId} / ${v.commitSha}`}>
                  ID {shortId(v.versionId)} · commit {shortId(v.commitSha)}
                </p>
                <button
                  data-testid={`deploy-button-${v.versionId}`}
                  onClick={() => run(v.versionId, () => api.deploy(v.versionId), 'Deployed')}
                  disabled={v.status === 'active' || !!busy}
                  className="mt-3 w-full rounded-md bg-indigo-600 py-1.5 text-sm text-white hover:bg-indigo-700 disabled:opacity-40"
                >
                  {busy === v.versionId ? 'Deploying…' : v.status === 'active' ? 'Live now' : 'Deploy (make live)'}
                </button>
              </div>
            ))}
          </div>

          <h3 className="mb-2 font-semibold">Release history</h3>
          <p className="mb-2 text-xs text-slate-500">Every switch of the live version, newest first.</p>
          <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
            <table data-testid="release-history" className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr><th className="p-3">When</th><th>What happened</th><th className="pr-3">Result</th></tr>
              </thead>
              <tbody>
                {[...deployments.history].reverse().map((d) => (
                  <tr key={d.deploymentId} title={`Deployment ${d.deploymentId}`} className="border-b border-slate-100">
                    <td className="whitespace-nowrap p-3 text-xs text-slate-500">{new Date(d.createdAt).toLocaleString()}</td>
                    <td className="pr-2">{ACTION_LABELS[d.action] ?? 'Deployed'} {labelFor(d.versionId)}</td>
                    <td className="pr-3"><StatusBadge status={d.status} /></td>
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
