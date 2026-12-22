import { getTotalHours, type Project, type SubmissionRef } from '../api/projects'
import { useAsync } from '../../../shared/hooks/useAsync'
import { Icon } from '../../../shared/components/Icon'

// Small isometric drawings use the metric's own accent color.
function Buildings() {
  return (
    <g strokeLinejoin="round">
      <path d="m13 85 65-32 84 40-66 33Z" fill="currentColor" fillOpacity=".06" opacity=".65" />
      {([[106, 102, 43], [68, 92, 70], [88, 113, 40]] as const).map(([x, y, h]) => (
        <g key={x} transform={`translate(${x} ${y})`} fill="#141e34">
          <path d={`M0 0l-23-11.5v-${h}l23-11.5 23 11.5v${h}Z`} />
          <g fill="currentColor">
            <path d={`M0 0l-23-11.5v-${h}L0 -${h}Z`} opacity=".22" />
            <path d={`M0 0l23-11.5v-${h}L0 -${h}Z`} opacity=".08" />
            <g transform={`translate(0 -${h})`}>
              <path d="m0 0-23-11.5L0-23l23 11.5Z" fillOpacity=".34" />
              <path d="m0-4-15-7.5 15-7.5 15 7.5Z" fill="none" opacity=".7" />
            </g>
          </g>
          <path d={`M0 0v-${h}`} />
          {[-17, -11, -5, 5, 11, 17].map((dx) => (
            <path key={dx} d={`M${dx} -${Math.abs(dx) / 2}v-${h}`} opacity=".55" />
          ))}
          {Array.from({ length: Math.floor(h / 8) }, (_, i) => (
            <path key={i} d={`M-23 -${19.5 + i * 8}l23 11.5 23-11.5`} fill="none" opacity=".6" />
          ))}
        </g>
      ))}
    </g>
  )
}

function Plans() {
  return (
    <g strokeLinejoin="round">
      {[38, 19, 0].map((offset) => (
        <g key={offset} transform={`translate(84 ${12 + offset})`}>
          <path d="M0 0 65 32.5 0 65-65 32.5Z" fill="#201b37" />
          <path d="M0 0 65 32.5 0 65-65 32.5Z" fill="currentColor" fillOpacity={offset ? 0.09 : 0.23} />
          <g transform="matrix(1 .5 -1 .5 0 5)" fill="none">
            <path d="M0 0H55V55H0ZM0 23H19M24 23H35V0M35 23V36H55M17 55V38H0M17 38H31M36 38V55" strokeWidth="1.8" />
            <path d="M4 4h12v7H4zM39 5h11v22H39zM21 44h9v7h-9zM24 23a5 5 0 0 1-5 5v-5M3 28h9m-9 3h9m-9 3h9" opacity=".7" />
          </g>
        </g>
      ))}
      <path d="M19 35v57m130-57v57M84 67v54" strokeDasharray="2 3" opacity=".75" />
    </g>
  )
}

function Flight() {
  return (
    <g strokeLinejoin="round" strokeLinecap="round">
      <path d="M-11 100C40 133 65 80 37 87S31 122 76 83" strokeDasharray="4 5" fill="none" />
      <g fill="#112b2c">
        <path d="M27 51 144 17 106 101 81 77 65 90 61 63Z" />
        <g fill="currentColor">
          <path d="m27 51 117-34L61 63Z" fillOpacity=".18" />
          <path d="M61 63 144 17 72 68 65 90Z" fillOpacity=".37" />
          <path d="m72 68 72-51-38 84Z" fillOpacity=".2" />
        </g>
      </g>
      <path d="M37 51 119 27M80 67l51-37-26 61Z" opacity=".6" fill="none" />
    </g>
  )
}

function Timepiece({ overtime }: { overtime: boolean }) {
  return (
    <g transform={overtime ? 'translate(0 8)' : undefined} strokeLinejoin="round">
      {overtime && (
        <path d="M78 19V8h12v11M73 8V1h22v7ZM110 27l6-7-2-2 4-5 11 9-4 5-2-2-6 7Z"
          fill="currentColor" fillOpacity=".25" />
      )}
      <g transform="translate(84 61)">
        <circle r="45" fill="currentColor" fillOpacity=".12" />
        <circle r="40" strokeOpacity=".6" />
        {Array.from({ length: 12 }, (_, i) => (
          <path key={i} transform={`rotate(${i * 30})`} d="M0-36v5" strokeWidth="2" />
        ))}
        {overtime && <path d="M0 0V-28A28 28 0 0 1 24 14Z" fill="currentColor" fillOpacity=".3" />}
        <path d={overtime ? 'M0 0l18-20' : 'M-17-11 0 0l19-18'} strokeWidth="3" strokeLinecap="round" />
        <circle r="3" fill="currentColor" />
      </g>
    </g>
  )
}

interface Props {
  projects: Project[]
  latestSent: ReadonlyMap<string, SubmissionRef>
}

export function ProjectMetrics({ projects, latestSent }: Props) {
  const { data: hours, error, reload } = useAsync(getTotalHours, [projects])
  const submissions = projects.reduce((sum, project) => sum + (latestSent.get(project.project_id)?.versand_nr ?? 0), 0)
  const missingNT = hours && [
    hours.pending_nt && `${hours.pending_nt} pending`,
    hours.unreadable_nt && `${hours.unreadable_nt} unreadable`,
  ].filter(Boolean).join(', ')
  const metrics = [
    { label: 'Projects', count: projects.length, icon: 'folder', art: <Buildings /> },
    { label: 'Drawings', count: projects.reduce((n, p) => n + p.drawing_count, 0), icon: 'layers', art: <Plans /> },
    { label: 'Submissions', count: submissions, icon: 'send', art: <Flight /> },
    { label: 'NT', detail: 'Extra charges', count: hours?.nt_hours, icon: 'clock', art: <Timepiece overtime={false} />,
      warning: missingNT && `Incomplete NT hours: ${missingNT}` },
    { label: 'OT', detail: 'Overtime', count: hours?.ot_hours, icon: 'timer', art: <Timepiece overtime />,
      warning: hours?.pending_ot ? `Incomplete OT hours: ${hours.pending_ot} pending` : undefined },
  ] as const

  return (
    <section className="project-dashboard-metrics" aria-label="Project totals">
      {metrics.map((metric) => {
        const { label, count, icon, art } = metric
        const detail = 'detail' in metric ? metric.detail : undefined
        const warning = 'warning' in metric ? metric.warning : undefined
        const value = count?.toLocaleString('en')
        return (
          <article className="project-dashboard-metric" key={label}>
            <span>
              <Icon name={icon} />
              {label}
              {detail && <span className="metric-detail">· {detail}</span>}
              {warning && (
                <span className="metric-warning" role="img" title={warning} aria-label={warning}>
                  <Icon name="alert" />
                </span>
              )}
            </span>
            <strong className={value && value.length > 5 ? 'metric-long' : undefined}>
              {value ?? (error ? '—' : '…')}
              {detail && count !== undefined && <small>h</small>}
            </strong>
            <svg viewBox="0 0 168 120" fill="none" stroke="currentColor" aria-hidden="true">
              {art}
            </svg>
          </article>
        )
      })}
      {error && (
        <div className="metric-error" role="alert">
          Unable to load NT and OT hours.
          <button className="small" type="button" onClick={reload}>Retry</button>
        </div>
      )}
    </section>
  )
}
