import { api } from '../api/client.js'
import { useApi } from './useApi.js'

// Each version's card (algorithm, settings, test scores), keyed by versionId.
// A version whose card can't be loaded just shows blanks.
export function useVersionCards(versions) {
  const ids = versions?.map((v) => v.versionId) ?? []
  const { data } = useApi(async () => {
    const cards = await Promise.all(ids.map((id) => api.getVersionCard(id).catch(() => null)))
    return Object.fromEntries(ids.map((id, i) => [id, cards[i]]))
  }, [ids.join(',')])
  return data ?? {}
}
