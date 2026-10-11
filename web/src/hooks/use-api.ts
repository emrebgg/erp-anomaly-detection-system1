import { useCallback, useEffect, useState } from 'react'

import { getJson } from '@/lib/api'

export interface ApiState<T> {
  data: T | undefined
  error: Error | undefined
  /** True while this URL or its latest reload is in flight. */
  loading: boolean
  reload: () => void
}

interface Settled<T> {
  url: string
  request: string
  data?: T
  error?: Error
}

/** GET a JSON resource; data and errors are scoped to the exact URL being requested. */
export function useApi<T>(url: string | null): ApiState<T> {
  const [settled, setSettled] = useState<Settled<T>>()
  const [version, setVersion] = useState(0)
  const request = url === null ? null : `${version}:${url}`

  useEffect(() => {
    if (url === null) return
    const controller = new AbortController()
    getJson<T>(url, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return
        setSettled({ url, request: `${version}:${url}`, data: result })
      })
      .catch((reason: Error) => {
        if (controller.signal.aborted) return
        setSettled((previous) => ({
          url,
          request: `${version}:${url}`,
          data: previous?.url === url ? previous.data : undefined,
          error: reason,
        }))
      })
    return () => controller.abort()
  }, [url, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])
  const sameResource = url !== null && settled?.url === url
  return {
    data: sameResource ? settled.data : undefined,
    error: sameResource ? settled.error : undefined,
    loading: request !== null && (!sameResource || settled.request !== request),
    reload,
  }
}
