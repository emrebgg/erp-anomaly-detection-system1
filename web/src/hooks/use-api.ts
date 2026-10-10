import { useCallback, useEffect, useState } from 'react'

import { getJson } from '@/lib/api'

export interface ApiState<T> {
  data: T | undefined
  error: Error | undefined
  /** True while a request is in flight; `data` keeps the previous result so the frame does not jump. */
  loading: boolean
  reload: () => void
}

/** GET a JSON resource; pass `null` to skip. A new URL keeps showing the old data until the new one arrives. */
export function useApi<T>(url: string | null): ApiState<T> {
  const [data, setData] = useState<T>()
  const [error, setError] = useState<Error>()
  const [version, setVersion] = useState(0)
  // The request that has finished; loading is simply "the current request is not that one".
  const [settled, setSettled] = useState<string | null>(null)
  const request = url === null ? null : `${version}:${url}`

  useEffect(() => {
    if (url === null) return
    const controller = new AbortController()
    getJson<T>(url, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return
        setData(result)
        setError(undefined)
        setSettled(`${version}:${url}`)
      })
      .catch((reason: Error) => {
        if (controller.signal.aborted) return
        setError(reason)
        setSettled(`${version}:${url}`)
      })
    return () => controller.abort()
  }, [url, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])
  return { data, error, loading: request !== null && settled !== request, reload }
}
