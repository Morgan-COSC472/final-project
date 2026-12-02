import { useCallback, useEffect, useRef, useState } from 'react'

export function useApi(fn, deps = [], { refreshMs } = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const sequence = useRef(0)
  const load = useCallback(async ({ silent = false } = {}) => {
    const current = ++sequence.current
    if (!silent) setLoading(true)
    setError(null)
    try {
      const result = await fn()
      if (current === sequence.current) setData(result)
    } catch (e) {
      if (current === sequence.current) setError(e)
    } finally {
      if (current === sequence.current) setLoading(false)
    }
  }, deps)
  useEffect(() => {
    setData(null)
    load()
    const id = refreshMs ? setInterval(() => load({ silent: true }), refreshMs) : null
    return () => { sequence.current++; if (id) clearInterval(id) }
  }, [load, refreshMs])
  return { data, loading, error, reload: load }
}
