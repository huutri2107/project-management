import { Icon } from './Icon'
import { usePopover } from '../hooks/usePopover'

export interface DropdownOption {
  value: string
  label: string
  note?: string
}

interface Props {
  label: string
  placeholder: string
  options: DropdownOption[]
  value: string
  onChange: (value: string) => void
}

/** Chọn một mục trong danh sách; thay cho <select> để theo giao diện của app. */
export function Dropdown({ label, placeholder, options, value, onChange }: Props) {
  const { open, setOpen, close, rootProps } = usePopover()
  const selected = options.find((option) => option.value === value)

  return (
    <div className="field">
      <span>{label}</span>
      <div className="menu picker" {...rootProps}>
        <button
          type="button"
          className="picker-trigger"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-label={`${label}: ${selected?.label ?? placeholder}`}
          onClick={() => setOpen(!open)}
        >
          <span>{selected?.label ?? placeholder}</span>
          <Icon name="down" />
        </button>
        {open && (
          <ul className="menu-panel" role="listbox" aria-label={label}>
            {options.map((option) => (
              <li key={option.value} role="option" aria-selected={option.value === value}>
                <button
                  type="button"
                  className="menu-item"
                  onClick={() => {
                    close()
                    onChange(option.value)
                  }}
                >
                  <span>
                    {option.label}
                    {option.note && <small>{option.note}</small>}
                  </span>
                  {option.value === value && <Icon name="check" />}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
