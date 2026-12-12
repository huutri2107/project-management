import type { KeyboardEvent, Ref } from 'react'

import { Icon } from './Icon'

interface Props {
  ref?: Ref<HTMLInputElement>
  value: string
  placeholder: string
  label: string
  describedBy?: string
  onChange: (value: string) => void
  onKeyDown?: (event: KeyboardEvent) => void
}

/** Ô tìm kiếm, có gợi ý phím `/`. Esc xoá chữ đang tìm (và không đóng ngăn kéo đang chứa nó). */
export function SearchInput({ ref, value, placeholder, label, describedBy, ...handlers }: Props) {
  return (
    <div className="search-box">
      <Icon name="search" />
      <input
        ref={ref}
        type="search"
        value={value}
        placeholder={placeholder}
        aria-label={label}
        aria-describedby={describedBy}
        onChange={(event) => handlers.onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Escape' && value) {
            event.preventDefault()
            handlers.onChange('')
          } else handlers.onKeyDown?.(event)
        }}
      />
      <kbd>/</kbd>
    </div>
  )
}
