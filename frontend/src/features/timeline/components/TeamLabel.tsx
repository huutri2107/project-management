import { createContext, Fragment, useContext } from 'react'
import type { Submission } from '../../submissions'

export const TimelineTeamNames = createContext<ReadonlyMap<number, string>>(new Map())

// High-contrast colors for small team names on the dark grid.
const colors = ['#bcf53c', '#ff7868', '#56e1b9', '#ffca72', '#ff92b5', '#65dfe8']

function teamColor(id: number) {
  return colors[id - 1] ?? `hsl(${(id * 137.508) % 360} 82% 74%)`
}

export function TeamLabel({ submission }: { submission: Submission }) {
  const names = useContext(TimelineTeamNames)
  const { team_ids: ids, team_name: label } = submission
  if (!label || !ids.length) return label
  // Keep the complete label while loading. Team names can themselves contain separators.
  if (ids.length > 1 && ids.some(id => !names.has(id))) return label
  return (
    <span>
      {ids.map((id, index) => (
        <Fragment key={id}>
          {index > 0 && ' · '}
          <span style={{ color: teamColor(id) }}>{ids.length === 1 ? label : names.get(id)}</span>
        </Fragment>
      ))}
    </span>
  )
}
