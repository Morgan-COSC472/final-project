import { useState } from 'react'
import { api } from '../api/client.js'
import { useReleases } from '../hooks/useReleases.js'
import { shortId } from '../lib/display.js'
import PageHeader from '../components/PageHeader.jsx'
import Explainer from '../components/Explainer.jsx'
import StatusBadge from '../components/StatusBadge.jsx'

const emptyForm = { commitSha: '', artifactUri: '' }

export default function Registry() {
  const { versions, loading, error, reload } = useReleases()
  const [form, setForm] = useState(emptyForm)
  const [formError, setFormError] = useState(null)
  const [created, setCreated] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setFormError(null)
    setCreated(null)
    setSubmitting(true)
    try {
      const { versionId } = await api.registerVersion(form)
      setCreated({ versionId, label: `Version ${(versions?.length ?? 0) + 1}` })
      setForm(emptyForm)
      reload()
    } catch (err) {
      setFormError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <PageHeader title="Model Registry" subtitle="Every saved version of the model, and the code that produced it." />

      <Explainer>
        Each time the model is retrained, the new copy is saved here as a <strong>version</strong>. The registry records
        which Git commit (snapshot of the training code) made it, so any version can be traced back to its code.
        Registering a version doesn't make it live. Do that on the <strong>Deployments</strong> page.
      </Explainer>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <form onSubmit={submit} className="min-w-0 space-y-3 rounded-lg bg-white p-4 shadow-sm">
          <h3 className="font-semibold">Register a new version</h3>
          <label className="block text-sm">
            <span className="text-slate-700">Git commit SHA</span>
            <span className="block text-xs text-slate-500">The training code's commit. Get it with <code>git rev-parse HEAD</code>.</span>
            <input
              required
              data-testid="register-commit-sha"
              value={form.commitSha}
              onChange={(e) => setForm({ ...form, commitSha: e.target.value })}
              placeholder="e.g. 8f20fc3"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono"
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-700">Model file (artifact URI)</span>
            <span className="block text-xs text-slate-500">The saved model file in the registry's <code>incoming</code> folder.</span>
            <input
              required
              data-testid="register-artifact-uri"
              value={form.artifactUri}
              onChange={(e) => setForm({ ...form, artifactUri: e.target.value })}
              placeholder="artifact:///demo-v1.joblib"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
            />
          </label>
          {formError && <p data-testid="register-error" className="text-sm text-red-600">{formError}</p>}
          {/* The Selenium test reads the last word of this message as the new version ID. Keep the ID last. */}
          {created && (
            <p data-testid="register-success" className="break-all text-sm text-green-700">
              Registered as {created.label}. ID: {created.versionId}
            </p>
          )}
          <button
            data-testid="register-submit"
            disabled={submitting}
            className="w-full rounded-md bg-indigo-600 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? 'Registering…' : 'Register'}
          </button>
        </form>

        <div className="min-w-0 overflow-x-auto rounded-lg bg-white shadow-sm lg:col-span-2">
          {loading && <p className="p-4 text-sm text-slate-500">Loading…</p>}
          {error && <p className="p-4 text-sm text-red-600">{error.message}</p>}
          {versions && !versions.length && <p className="p-4 text-sm text-slate-500">No versions yet. Register one to get started.</p>}
          {versions?.length > 0 && (
            <table data-testid="versions-table" className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="p-3">Version</th><th>Code commit</th><th>Model file</th><th>Registered</th><th className="pr-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {versions.map((v) => (
                  <tr key={v.versionId} data-testid={`version-row-${v.versionId}`} className="border-b border-slate-100">
                    <td className="p-3">
                      <span className="font-medium">{v.label}</span>
                      <span className="block font-mono text-xs text-slate-400" title={v.versionId}>ID {shortId(v.versionId)}</span>
                    </td>
                    <td className="font-mono text-xs" title={v.commitSha}>{shortId(v.commitSha)}</td>
                    <td className="max-w-48 truncate font-mono text-xs" title={v.artifactUri}>
                      {(v.sourceArtifactUri ?? v.artifactUri).replace('artifact:///', '')}
                    </td>
                    <td className="whitespace-nowrap pr-2 text-xs text-slate-500">{new Date(v.createdAt).toLocaleString()}</td>
                    <td className="pr-3"><StatusBadge status={v.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </>
  )
}
