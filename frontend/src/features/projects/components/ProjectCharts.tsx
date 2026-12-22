import { useEffect, useRef } from 'react'

import { Icon } from '../../../shared/components/Icon'
import { ErrorMessage } from '../../../shared/components/ErrorMessage'
import { Skeleton } from '../../../shared/components/Loading'
import { useAsync } from '../../../shared/hooks/useAsync'
import { STATUS } from '../../../shared/lib/codes'
import { getDashboard, type DashboardStats, type Project } from '../api/projects'

function percent(value: number, total: number) {
  return total ? (value / total) * 100 : 0
}

const blue = 'var(--chart-v)'
const amber = 'var(--chart-p)'
const green = 'var(--chart-f)'
const grey = 'var(--chart-muted)'

type Slice = [label: string, value: number | null, color?: string]

function Ring({ rows, value, caption, unit = '', showShare = false }: {
  rows: Slice[]
  value: string | number
  caption: string
  unit?: string
  showShare?: boolean
}) {
  // Only colored rows form slices. Reference totals stay in the legend.
  const total = rows.reduce((sum, [, n, color]) => sum + (color && n ? n : 0), 0)
  let end = 0
  const stops = rows.flatMap(([, n, color]) => {
    if (!color || !n) return []
    const start = end
    end += percent(n, total)
    return [`${color} ${start}% ${end}%`]
  })
  const background = total ? `conic-gradient(${stops.join(', ')})` : undefined
  return (
    <div className="chart-status">
      <div className="chart-ring" style={{ background }}>
        <div><b>{value}</b>{caption}</div>
      </div>
      <div className="chart-legend">
        {rows.map(([label, n, color]) => (
          <div key={`${label}-${color}`}>
            <i style={{ background: color }} />
            <span>{label}</span>
            <b>{n === null ? 'Not set' : n.toLocaleString('en') + unit}</b>
            {showShare && n !== null && <b>{+percent(n, total).toFixed(2)}%</b>}
          </div>
        ))}
      </div>
    </div>
  )
}

function DrawingQuantity({ total, estimate }: { total: number; estimate: number | null }) {
  const over = estimate !== null && total > estimate
  const rows: Slice[] = [
    ['Current', total, estimate === null || over ? undefined : 'var(--chart-quantity)'],
    ['Estimated', estimate, over ? 'var(--chart-quantity)' : undefined],
  ]
  if (estimate !== null && total !== estimate) {
    rows.push(over ? ['Over estimate', total - estimate, amber] : ['Remaining', estimate - total, grey])
  }
  return (
    <Ring
      rows={rows}
      value={estimate ? `${+percent(total, estimate).toFixed(1)}%` : total}
      caption={estimate ? 'of estimate' : 'Current'}
    />
  )
}

const teamColors = [blue, '#b698ff', green, amber, '#f389a6', '#5fced6']

function TeamParticipation({ teams, metric, uniqueSubmissions }: {
  uniqueSubmissions?: number
  teams: DashboardStats['teams']
  metric: 'drawing_count' | 'submission_count'
}) {
  const submissions = metric === 'submission_count'
  const total = teams.reduce((sum, team) => sum + team[metric], 0)
  const rows: Slice[] = teams.filter((team) => team[metric] > 0).map((team) => {
    const id = team.team_id
    const color = id === null ? 'var(--chart-unassigned)'
      : teamColors[id - 1] ?? `hsl(${(id * 137.508) % 360} 58% 48%)`
    return [team.team_name ?? 'Unassigned', team[metric], color]
  })
  const shared = uniqueSubmissions !== undefined && total > uniqueSubmissions
  const noun = shared ? 'Participation' : submissions ? 'Submission' : 'Drawing'

  return (
    <section className="chart-teams chart-team-card">
      <h3>{submissions ? 'Submissions by team' : 'Submitted drawings by team'}</h3>
      {total ? (
        <Ring rows={rows} value={total} caption={total === 1 ? noun : noun + 's'} showShare />
      ) : (
        <p>{submissions ? 'No submissions yet.' : 'No drawings submitted yet.'}</p>
      )}
    </section>
  )
}

function Charts({ stats, project }: { stats: DashboardStats; project: Project }) {
  const { status, unsubmitted } = stats
  const submitted = status.V + status.P + status.F
  const total = submitted + unsubmitted
  const progress = percent(submitted, total)
  const missing = [
    stats.pending_nt && `${stats.pending_nt} NT pending`,
    stats.unreadable_nt && `${stats.unreadable_nt} NT unavailable`,
    stats.pending_ot && `${stats.pending_ot} OT pending`,
  ].filter(Boolean)
  return (
    <div className="chart-grid">
      <section className="chart-status-card">
        <h3>Latest drawing status</h3>
        <Ring
          rows={(['V', 'P', 'F'] as const).map((code) => [
            `${code} · ${STATUS[code].label}`, status[code], `var(--chart-${code.toLowerCase()})`,
          ])}
          value={submitted}
          caption="Submitted"
        />
      </section>
      <section className="chart-progress-card">
        <h3>Submission progress</h3>
        <Ring
          rows={[['Submitted', submitted, green], ['Not submitted', unsubmitted, grey]]}
          value={total ? `${+progress.toFixed(1)}%` : '—'}
          caption={total ? 'Submitted' : 'No drawings'}
        />
      </section>
      <section className="chart-hours-card">
        <h3>Recorded hours</h3>
        <Ring
          rows={[['NT', stats.nt_hours, blue], ['OT', stats.ot_hours, amber]]}
          value={(stats.nt_hours + stats.ot_hours).toLocaleString('en')}
          caption="Hours"
          unit=" h"
        />
        {missing.length > 0 && <p className="chart-warning">Incomplete hours · {missing.join(' · ')}</p>}
      </section>
      <section className="chart-quantity-card">
        <h3>Drawing quantity</h3>
        <DrawingQuantity total={total} estimate={project.estimated_drawing_count} />
      </section>
      <TeamParticipation teams={stats.teams} metric="drawing_count" />
      <TeamParticipation teams={stats.teams} metric="submission_count" uniqueSubmissions={project.submission_count} />
    </div>
  )
}

export function ProjectCharts({ project, scrollOnSelect }: { project: Project; scrollOnSelect: boolean }) {
  const panel = useRef<HTMLElement>(null)
  const { data, error, reload } = useAsync(
    (signal) => getDashboard(project.project_id, signal),
    [project.project_id, project.drawing_count, project.submission_count],
  )

  useEffect(() => {
    const el = panel.current
    if (scrollOnSelect && el && el.getBoundingClientRect().top > window.innerHeight * 0.6) {
      el.scrollIntoView({ block: 'start' })
    }
  }, [scrollOnSelect])

  return (
    <aside className="project-charts" ref={panel} aria-label={`Charts for ${project.project_id}`}>
      <header>
        <h2><Icon name="insights" />Project insights</h2>
        <span>{project.project_id}</span>
      </header>
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {!data && !error && <Skeleton label="Loading project charts…" rows={6} />}
      {data && <Charts stats={data} project={project} />}
    </aside>
  )
}
