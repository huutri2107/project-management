import { describeCode, type CodeMeaning } from '../../../shared/lib/codes'

interface Props<T extends string> {
  label: string
  tone?: 'status'
  displayCodeOnly?: boolean
  displayLabelOnly?: boolean
  options: Record<T, CodeMeaning>
  value: T
  onChange: (value: T) => void
}

/** Chọn một mã (V/P/F…), mỗi mã kèm nghĩa. Là nhóm radio nên đổi được bằng phím mũi tên. */
export function ChoiceGroup<T extends string>(props: Props<T>) {
  const { label, tone, displayCodeOnly, displayLabelOnly, options, value, onChange } = props
  return (
    <fieldset className="field">
      <legend>{label}</legend>
      <div className={`choices${tone ? ` choices-${tone}` : ''}${displayLabelOnly ? ' choices-label-only' : ''}`}>
        {(Object.keys(options) as T[]).map((code) => {
          const meaning = options[code]
          return (
            <label
              key={code}
              className={tone ? `${tone}-choice ${tone}-choice-${code.toLowerCase()}` : undefined}
              title={describeCode(code, meaning)}
            >
              <input
                type="radio"
                name={label}
                checked={value === code}
                onChange={() => onChange(code)}
              />
              <span>{displayCodeOnly ? code : meaning.label}</span>
              <small>{meaning.note ? `${code} · ${meaning.note}` : code}</small>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
