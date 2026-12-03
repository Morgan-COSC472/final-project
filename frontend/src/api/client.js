import { mockApi } from './mocks.js'
import { ApiError } from './errors.js'

export { ApiError }

const env = import.meta.env
const USE_MOCKS = env.VITE_USE_MOCKS === 'true'
export const MODEL_ID = env.VITE_MODEL_ID ?? 'mammographic-demo'
const REGISTRY = env.VITE_REGISTRY_URL ?? '/api/registry'
const MONITORING = env.VITE_MONITORING_URL ?? '/api/monitoring'
const INSIGHTS = env.VITE_INSIGHTS_URL ?? '/api/insights'

async function request(base, path, { method = 'GET', body, query } = {}) {
  const qs = query
    ? '?' + new URLSearchParams(Object.entries(query).filter(([, v]) => v != null && v !== '')).toString()
    : ''
  const res = await fetch(`${base}${path}${qs}`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    throw new ApiError(res.status, data?.error?.code ?? 'unknown', data?.error?.message ?? res.statusText)
  }
  return data
}


const list = (data, key) => (Array.isArray(data) ? data : data?.[key] ?? [])

const m = encodeURIComponent(MODEL_ID)


const realApi = {
  listVersions: async () => list(await request(REGISTRY, `/models/${m}/versions`), 'versions'),
  registerVersion: ({ commitSha, artifactUri }) =>
    request(REGISTRY, `/models/${m}/versions`, { method: 'POST', body: { commitSha, artifactUri } }),
  getDeployments: () => request(REGISTRY, `/models/${m}/deployments`),
  deploy: (versionId) =>
    request(REGISTRY, `/models/${m}/deployments`, { method: 'POST', body: { versionId } }),
  rollback: (versionId) =>
    request(REGISTRY, `/models/${m}/rollback`, { method: 'POST', body: { versionId } }),

  getVersionCard: (versionId) => request(REGISTRY, `/models/${m}/versions/${encodeURIComponent(versionId)}/card`),
  trainVersion: ({ algorithm, hyperparameters }) =>
    request(REGISTRY, `/models/${m}/train`, { method: 'POST', body: { algorithm, hyperparameters } }),
  getSchema: () => request(REGISTRY, `/models/${m}/schema`),
  predict: (instances) => request(REGISTRY, `/models/${m}/predict`, { method: 'POST', body: { instances } }),

  getMetrics: async ({ versionId, name, from, to }) =>
    list(await request(MONITORING, `/models/${m}/metrics`, { query: { versionId, name, from, to } }), 'buckets'),

  askInsights: ({ versionId, question, modelContext }) =>
    request(INSIGHTS, '/insights', { method: 'POST', body: { modelId: MODEL_ID, versionId, question, modelContext } }),
}

export const api = USE_MOCKS ? mockApi : realApi
export const usingMocks = USE_MOCKS
