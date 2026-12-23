import { useRef } from 'react'
import { Icon } from '../../../shared/components/Icon'
import { usePopover } from '../../../shared/hooks/usePopover'
import { displaySubject, SUBJECT_TYPES, subjectType } from '../subjectTypes'

interface Props {
  value: string
  onChange: (subject: string) => void
}

export function SubjectField({ value, onChange }: Props) {
  const picker = usePopover()
  const input = useRef<HTMLInputElement>(null)
  const subject = displaySubject(value)
  const current = subjectType(subject)
  const suffix = current ? subject.slice(current.label.length).replace(/^ /, '') : subject
  const prefix = current ? current.label + ' ' : ''

  return (
    <div className="field">
      <span>Subject</span>
      <div className="subject-input">
        <div className="menu" {...picker.rootProps}
          onBlur={event => {
            if (!event.currentTarget.contains(event.relatedTarget)) picker.setOpen(false)
          }}>
          <button type="button" className="subject-trigger small" data-subject-kind={current?.id}
            aria-label={`Subject type: ${current?.label ?? 'Choose type'}`}
            aria-expanded={picker.open} onClick={() => picker.setOpen(!picker.open)}>
            {current?.label ?? 'Type'}
            <Icon name="down" />
          </button>
          {picker.open && (
            <div className="menu-panel" role="group" aria-label="Subject type">
              {SUBJECT_TYPES.filter(type => type !== current).map(type => {
                const next = suffix ? type.label + ' ' + suffix : type.label
                return (
                  <button key={type.id} type="button" className="menu-item small" data-subject-kind={type.id}
                    disabled={next.length > 200}
                    title={next.length > 200 ? 'Shorten the subject first (200 characters maximum)' : undefined}
                    onClick={() => {
                      onChange(next)
                      picker.setOpen(false)
                      input.current?.focus()
                      input.current?.setSelectionRange(suffix.length, suffix.length)
                    }}>
                    {type.label}
                  </button>
                )
              })}
            </div>
          )}
        </div>
        <input ref={input} type="text" aria-label="Subject" value={suffix}
          maxLength={200 - prefix.length}
          placeholder={current ? 'Add text…' : 'Enter a subject'}
          onChange={event => onChange(event.target.value ? prefix + event.target.value : current?.label ?? '')} />
      </div>
    </div>
  )
}
