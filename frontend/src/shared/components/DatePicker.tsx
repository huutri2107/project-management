import { useEffect, useState, type KeyboardEvent } from 'react'

import { Icon } from './Icon'
import { usePopover } from '../hooks/usePopover'
import { formatDate, fromDay, monthName, toDay, todayIso, weekday, weekdayShort } from '../lib/dates'

/** Phím mũi tên đi bao nhiêu ngày */
const STEPS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }

interface Props {
  label: string
  /** 'YYYY-MM-DD' */
  value: string
  onChange: (value: string) => void
  disabled?: boolean
}

/** Chọn ngày bằng lịch, tuần bắt đầu từ Thứ Hai như trên timeline. */
export function DatePicker({ label, value, onChange, disabled = false }: Props) {
  const { open, setOpen, close, rootProps } = usePopover()
  /** Ngày đang trỏ tới; tháng của nó là tháng đang xem */
  const [cursor, setCursor] = useState(value)

  useEffect(() => {
    if (open) rootProps.ref.current!.querySelector<HTMLElement>(`[data-date="${cursor}"]`)?.focus()
  }, [open, cursor, rootProps.ref])

  const month = cursor.slice(0, 7)
  const firstOfMonth = toDay(`${month}-01`)
  const start = firstOfMonth - weekday(firstOfMonth)
  const today = todayIso()

  function moveMonth(by: number) {
    const [year, number] = month.split('-').map(Number) as [number, number]
    setCursor(new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 10))
  }

  function pick(date: string) {
    onChange(date)
    close()
  }

  function onGridKey(event: KeyboardEvent) {
    const step = STEPS[event.key]
    if (!step) return
    event.preventDefault()
    setCursor(fromDay(toDay(cursor) + step))
  }

  return (
    <div className="field">
      <span>{label}</span>
      <div className="menu picker" {...rootProps}>
        <button
          type="button"
          className="picker-trigger"
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-label={`${label}: ${formatDate(value)}`}
          disabled={disabled}
          onClick={() => {
            setCursor(value)
            setOpen(!open)
          }}
        >
          <span>
            {weekdayShort(toDay(value))}, {formatDate(value)}
          </span>
          <Icon name="calendar" />
        </button>

        {open && (
          <div className="menu-panel calendar" role="dialog" aria-label={label}>
            <header>
              <strong aria-live="polite">{monthName(cursor)}</strong>
              <button
                type="button"
                className="ghost icon-button"
                aria-label="Previous month"
                disabled={disabled}
                onClick={() => moveMonth(-1)}
              >
                <Icon name="left" />
              </button>
              <button
                type="button"
                className="ghost icon-button"
                aria-label="Next month"
                disabled={disabled}
                onClick={() => moveMonth(1)}
              >
                <Icon name="right" />
              </button>
            </header>

            <div className="calendar-grid" onKeyDown={onGridKey}>
              {Array.from({ length: 7 }, (_, index) => (
                <abbr key={index}>{weekdayShort(start + index).slice(0, 2)}</abbr>
              ))}
              {/* Luôn 6 tuần để khung không đổi chiều cao khi lật tháng */}
              {Array.from({ length: 42 }, (_, index) => {
                const date = fromDay(start + index)
                return (
                  <button
                    type="button"
                    key={date}
                    data-date={date}
                    tabIndex={date === cursor ? 0 : -1}
                    className={[
                      !date.startsWith(month) && 'outside',
                      index % 7 > 4 && 'weekend',
                      date === today && 'today',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                    disabled={disabled}
                    aria-label={formatDate(date)}
                    aria-pressed={date === value}
                    onClick={() => pick(date)}
                  >
                    {Number(date.slice(8))}
                  </button>
                )
              })}
            </div>

            <button type="button" className="small calendar-today" disabled={disabled} onClick={() => pick(today)}>
              Today
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
