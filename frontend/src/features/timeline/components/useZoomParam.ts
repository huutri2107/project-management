import { useSearchParams } from 'react-router'

import { ZOOMS, type Zoom } from './layout'

// Giá trị trên URL của từng chế độ xem
const ZOOM_PARAMS: Record<Zoom, string> = { week: 'tuan', month: 'thang', quarter: 'quy' }

/** Chế độ xem nằm trên URL (`?xem=…`). */
export function useZoomParam() {
  const [params, setParams] = useSearchParams()
  const zoom =
    (Object.keys(ZOOMS) as Zoom[]).find((value) => ZOOM_PARAMS[value] === params.get('xem')) ??
    'month'

  function setZoom(value: Zoom) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current)
        next.set('xem', ZOOM_PARAMS[value])
        return next
      },
      { replace: true },
    )
  }

  return { zoom, setZoom }
}
