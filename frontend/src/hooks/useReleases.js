import { api } from '../api/client.js'
import { useApi } from './useApi.js'

// Versions + deployment state together, since the Registry and Deployments pages both need them.
// Each version gets a derived `status`: 'active', 'previously deployed', or 'registered'.
export function useReleases() {
  const { data, loading, error, reload } = useApi(async () => {
    const [versions, deployments] = await Promise.all([api.listVersions(), api.getDeployments()])
    const deployedIds = new Set(deployments.history.filter((d) => d.status === 'succeeded').map((d) => d.versionId))
    return {
      deployments,
      versions: versions.map((v) => ({
        ...v,
        status: v.versionId === deployments.activeVersionId ? 'active' : deployedIds.has(v.versionId) ? 'previously deployed' : 'registered',
      })),
    }
  }, [])
  return { versions: data?.versions, deployments: data?.deployments, loading, error, reload }
}
