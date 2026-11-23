import { useCallback, useEffect, useState } from 'react'

// const { data, loading, error, reload } = useApi(() => api.listVersions(), [])
// Pass refreshMs to re-fetch on an interval (the monitoring dashboard uses this).
export function useApi(fn, deps = [], { refreshMs } = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true)
    setError(null)
    try {
      setData(await fn())
    } catch (e) {
      setError(e)
    } finally {
      setLoading(false)
    }
  }, deps)

  useEffect(() => {
    load()
    if (!refreshMs) return
    const id = setInterval(() => load({ silent: true }), refreshMs)
    return () => clearInterval(id)
  }, [load, refreshMs])

  return { data, loading, error, reload: load }
}
