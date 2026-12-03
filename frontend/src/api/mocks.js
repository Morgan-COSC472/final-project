import { ApiError } from './errors.js'

const wait = (ms = 300) => new Promise((r) => setTimeout(r, ms))
const clone = (x) => structuredClone(x)
const now = () => new Date().toISOString()

let versions = [
  { versionId: 'v1', commitSha: 'a1b2c3d', artifactUri: 'artifact:///preview-v1.joblib', createdAt: '2026-11-10T14:00:00Z' },
  { versionId: 'v2', commitSha: 'e4f5a6b', artifactUri: 'artifact:///preview-v2.joblib', createdAt: '2026-11-18T09:30:00Z' },
]
let activeVersionId = 'v2'
let history = [
  { deploymentId: 'd1', versionId: 'v1', status: 'succeeded', createdAt: '2026-11-10T15:00:00Z' },
  { deploymentId: 'd2', versionId: 'v2', status: 'succeeded', createdAt: '2026-11-18T10:00:00Z' },
]

function recordDeployment(versionId) {
  const d = { deploymentId: `d${history.length + 1}`, versionId, status: 'succeeded', createdAt: now() }
  history = [...history, d]
  activeVersionId = versionId
  return { deploymentId: d.deploymentId, status: d.status, activeVersionId }
}

const BASE = { accuracy: { v1: 0.884, v2: 0.906 }, latency_ms: { v1: 48, v2: 55 } }

export const mockApi = {
  async listVersions() { await wait(); return clone(versions) },

  async registerVersion({ commitSha, artifactUri }) {
    await wait()
    if (!commitSha || !artifactUri) throw new ApiError(400, 'bad_request', 'commitSha and artifactUri are required')
    const v = { versionId: `v${versions.length + 1}`, commitSha, artifactUri, createdAt: now() }
    versions = [...versions, v]
    return { versionId: v.versionId }
  },

  async getVersionCard(versionId) { await wait(); return { versionId, algorithm: null, hyperparameters: null, testMetrics: null } },

  async trainVersion() {
    await wait()
    throw new ApiError(501, 'not_available', 'Training needs the real services: run python infra/dev.py --real')
  },

  async getDeployments() { await wait(); return clone({ activeVersionId, history }) },

  async deploy(versionId) {
    await wait(500)
    if (!versions.some((v) => v.versionId === versionId)) throw new ApiError(404, 'not_found', `Unknown version ${versionId}`)
    if (versionId === activeVersionId) throw new ApiError(409, 'invalid_transition', `${versionId} is already active`)
    return recordDeployment(versionId)
  },

  async rollback(versionId) {
    await wait(500)
    if (versionId === activeVersionId) throw new ApiError(409, 'invalid_transition', `${versionId} is already active`)
    if (!history.some((d) => d.versionId === versionId && d.status === 'succeeded')) {
      throw new ApiError(409, 'invalid_transition', `${versionId} was never deployed, so it can't be a rollback target`)
    }
    return recordDeployment(versionId)
  },

  async getMetrics({ versionId, name = 'accuracy' }) {
    await wait()
    const base = BASE[name]?.[versionId]
    if (base == null) return [] // new versions have no metrics yet
    const t = Date.now()
    return Array.from({ length: 24 }, (_, i) => ({
      timestamp: new Date(t - (23 - i) * 3600_000).toISOString(),
      mean: name === 'accuracy'
        ? +(base + Math.sin(i / 3) * 0.012 - i * 0.0006).toFixed(4)
        : Math.round(base + Math.sin(i / 2) * 6 + (i % 4)),
      count: 60 + Math.round((i * 7) % 60),
    }))
  },

  async askInsights({ versionId, question }) {
    await wait(800)
    if (!question?.trim()) throw new ApiError(400, 'bad_request', 'question is required')
    if (BASE.accuracy[versionId] == null) {
      return { answer: `Not enough historical metrics for ${versionId} to make a recommendation yet.`, evidence: [], recommendations: [] }
    }
    return {
      mode: 'preview',
      answer: `Accuracy for ${versionId} has drifted down about 1.4% over the last 24 hours while latency is stable, in this simulated preview. These fixtures do not establish the cause of any real performance change, and no OpenAI request was made.`,
      evidence: [
        { metric: 'accuracy', versionId, window: 'last 24h', detail: 'mean fell from 0.906 to 0.893' },
        { metric: 'latency_ms', versionId, window: 'last 24h', detail: 'mean steady around 55 ms' },
      ],
      recommendations: [
        'Compare the recent input distribution against the training set.',
        'Retrain on the most recent week of labeled data and register it as a new version.',
      ],
    }
  },
}
