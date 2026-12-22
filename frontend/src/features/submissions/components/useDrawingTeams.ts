import { useRef, useState } from 'react'

import { useAsync } from '../../../shared/hooks/useAsync'
import { listTeams } from '../api/submissions'

export function useDrawingTeams(
  ids: number[], selected: Set<number>, initial: Record<number, number> = {},
) {
  const teams = useAsync(signal => listTeams(signal), [])
  const [owners, setOwners] = useState(initial)
  const anchor = useRef<number>(undefined)
  const multiple = ids.length > 1
  const options = teams.data?.filter(team => ids.includes(team.team_id)) ?? []
  // Ignore deselected drawings and teams, even if a previous choice is still in memory.
  const data: Record<number, number> = {}
  let missing = 0
  if (multiple) {
    for (const id of selected) {
      const owner = owners[id]
      if (owner && ids.includes(owner)) data[id] = owner
      else missing++
    }
  }

  function assign(team: number, drawings: number[]) {
    setOwners(current => {
      const next = { ...current }
      for (const id of drawings) next[id] = team
      return next
    })
  }

  function choose(team: number, id: number) {
    anchor.current = team ? id : undefined
    assign(team, [id])
  }

  function copyTeam(id: number, order: number[], range: boolean) {
    const start = anchor.current
    if (start === undefined || start === id) return false
    const team = data[start]
    const from = order.indexOf(start)
    const to = order.indexOf(id)
    if (!team || from < 0 || to < 0) return false
    assign(team, range ? order.slice(Math.min(from, to), Math.max(from, to) + 1) : [id])
    return true
  }

  function startAt(id: number) {
    anchor.current = data[id] ? id : undefined
  }

  return { teams, multiple, options, data, missing, choose, copyTeam, startAt, changed: owners !== initial }
}

export type DrawingTeams = ReturnType<typeof useDrawingTeams>
