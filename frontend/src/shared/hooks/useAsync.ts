import { useCallback, useEffect, useState, type DependencyList } from 'react'

interface State<T> {
  data?: T
  error?: Error
  loading: boolean
}

/** Tải dữ liệu khi mở màn hình hoặc khi `deps` đổi; `reload()` để tải lại. */
export function useAsync<T>(load: (signal: AbortSignal) => Promise<T>, deps: DependencyList = []) {
  const [state, setState] = useState<State<T>>({ loading: true })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setState((previous) => ({ data: previous.data, loading: true }))
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ data, loading: false })
      },
      (error: Error) => {
        if (!controller.signal.aborted) setState({ error, loading: false })
      },
    )
    return () => controller.abort()
    // `load` thường là hàm viết tại chỗ, nên chỉ chạy lại theo `deps`
  }, [...deps, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])
  const updateData = useCallback((update: (current: T) => T) => {
    setState((current) => current.data === undefined
      ? current
      : { ...current, data: update(current.data) })
  }, [])
  return { ...state, reload, updateData }
}
