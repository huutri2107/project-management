import type { Project } from '../../projects'
import { DatePicker } from '../../../shared/components/DatePicker'
import { Dropdown } from '../../../shared/components/Dropdown'
import {
  CHANNEL,
  FORMAT,
  STATUS,
  type Channel,
  type Format,
  type Status,
} from '../../../shared/lib/codes'
import { ChoiceGroup } from './ChoiceGroup'

export interface Fields {
  submission_date: string
  status: Status
  format: Format
  channel: Channel
}

interface Props {
  projects: Project[]
  projectId: string
  fields: Fields
  disabled: boolean
  onProject: (projectId: string) => void
  onChange: (fields: Fields) => void
}

export const isValidDate = (date: string) => /^20\d\d-\d\d-\d\d$/.test(date)

/** Dự án, ngày gửi, status, format, kênh gửi. */
export function SubmissionFields({
  projects,
  projectId,
  fields,
  disabled,
  onProject,
  onChange,
}: Props) {
  return (
    <fieldset className="form-fields" disabled={disabled}>
      <Dropdown
        label="Project"
        placeholder="Choose a project…"
        options={projects.map((project) => ({
          value: project.project_id,
          label: project.project_id,
          note: project.project_name ?? undefined,
        }))}
        value={projectId}
        onChange={onProject}
      />

      <DatePicker
        label="Date"
        value={fields.submission_date}
        onChange={(submission_date) => onChange({ ...fields, submission_date })}
      />

      <ChoiceGroup
        label="Status"
        options={STATUS}
        icons={{ V: 'pencil', P: 'eye', F: 'approved' }}
        value={fields.status}
        onChange={(status) => onChange({ ...fields, status })}
      />
      <ChoiceGroup
        label="Format"
        options={FORMAT}
        icons={{ H: 'drawing', S: 'monitor' }}
        value={fields.format}
        onChange={(format) => onChange({ ...fields, format })}
      />
      <ChoiceGroup
        label="Channel"
        options={CHANNEL}
        icons={{ P: 'truck', M: 'mail', W: 'globe' }}
        value={fields.channel}
        onChange={(channel) => onChange({ ...fields, channel })}
      />
    </fieldset>
  )
}
