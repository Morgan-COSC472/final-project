import { api } from '../api/client.js'
import { useApi } from './useApi.js'

// Versions + deployment state. Each version also gets a friendly `label` ("Version 1", "Version 2", ...)
// numbered in registration order (the registry returns versions oldest first).
export function useReleases() {
  const { data, loading, error, reload } = useApi(async () => {
    const [versions, deployments] = await Promise.all([api.listVersions(), api.getDeployments()])
    const deployedIds = new Set(deployments.history.filter((d) => d.status === 'succeeded').map((d) => d.versionId))
    return {
      deployments,
      versions: versions.map((v, i) => ({
        ...v,
        number: i + 1,
        label: `Version ${i + 1}`,
        status: v.versionId === deployments.activeVersionId ? 'active' : deployedIds.has(v.versionId) ? 'previously deployed' : 'registered',
      })),
    }
  }, [])
  const versions = data?.versions
  const labelFor = (id) => versions?.find((v) => v.versionId === id)?.label ?? id
  return { versions, deployments: data?.deployments, labelFor, loading, error, reload }
}
