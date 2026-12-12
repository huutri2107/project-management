import { Icon, type IconName } from '../../../shared/components/Icon'
import { describeCode, type CodeMeaning } from '../../../shared/lib/codes'

interface Props<T extends string> {
  label: string
  options: Record<T, CodeMeaning>
  icons: Record<T, IconName>
  value: T
  onChange: (value: T) => void
}

/** Chọn một mã (V/P/F…), mỗi mã kèm nghĩa. Là nhóm radio nên đổi được bằng phím mũi tên. */
export function ChoiceGroup<T extends string>(props: Props<T>) {
  const { label, options, icons, value, onChange } = props
  return (
    <fieldset className="field">
      <legend>{label}</legend>
      <div className="choices">
        {(Object.keys(options) as T[]).map((code) => {
          const meaning = options[code]
          return (
            <label key={code} title={describeCode(code, meaning)}>
              <input
                type="radio"
                name={label}
                checked={value === code}
                onChange={() => onChange(code)}
              />
              <b>
                <Icon name={icons[code]} />
              </b>
              <span>{meaning.label}</span>
              <small>{meaning.note ? `${code} · ${meaning.note}` : code}</small>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
