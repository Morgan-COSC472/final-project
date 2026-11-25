import { useState } from 'react'
import { api } from '../api/client.js'
import { useReleases } from '../hooks/useReleases.js'
import PageHeader from '../components/PageHeader.jsx'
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
      setCreated(versionId)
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
      <PageHeader title="Model Registry" subtitle="Register a trained artifact with the Git commit that produced it." />

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={submit} className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
          <h3 className="font-semibold">Register a version</h3>
          <label className="block text-sm">
            <span className="text-slate-600">Git commit SHA</span>
            <input
              required
              data-testid="register-commit-sha"
              value={form.commitSha}
              onChange={(e) => setForm({ ...form, commitSha: e.target.value })}
              placeholder="e4f5a6b"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono"
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">Artifact URI</span>
            <input
              required
              data-testid="register-artifact-uri"
              value={form.artifactUri}
              onChange={(e) => setForm({ ...form, artifactUri: e.target.value })}
              placeholder="s3://mlaa-artifacts/sentiment-clf/v3.joblib"
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-1.5 font-mono text-xs"
            />
          </label>
          {formError && <p data-testid="register-error" className="text-sm text-red-600">{formError}</p>}
          {created && <p data-testid="register-success" className="text-sm text-green-700">Registered {created}</p>}
          <button
            data-testid="register-submit"
            disabled={submitting}
            className="w-full rounded-md bg-indigo-600 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? 'Registering…' : 'Register'}
          </button>
        </form>

        <div className="overflow-x-auto rounded-lg bg-white shadow-sm lg:col-span-2">
          {loading && <p className="p-4 text-sm text-slate-500">Loading…</p>}
          {error && <p className="p-4 text-sm text-red-600">{error.message}</p>}
          {versions && (
            <table data-testid="versions-table" className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr><th className="p-3">Version</th><th>Commit</th><th>Artifact</th><th>Created</th><th className="pr-3">Status</th></tr>
              </thead>
              <tbody>
                {versions.map((v) => (
                  <tr key={v.versionId} data-testid={`version-row-${v.versionId}`} className="border-b border-slate-100">
                    <td className="p-3 font-medium">{v.versionId}</td>
                    <td className="font-mono text-xs">{v.commitSha}</td>
                    <td className="max-w-56 truncate font-mono text-xs" title={v.artifactUri}>{v.artifactUri}</td>
                    <td className="text-xs text-slate-500">{new Date(v.createdAt).toLocaleString()}</td>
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
