import type { ReactNode } from 'react'

import { Icon, type IconName } from './Icon'

interface Props {
  icon?: IconName
  title: string
  children?: ReactNode
}

/** Khi chưa có gì để hiện. `children` là lời giải thích và nút (trong `.actions`). */
export function EmptyState({ icon, title, children }: Props) {
  return (
    <section className="empty-state">
      {icon && <Icon name={icon} />}
      <h2>{title}</h2>
      {children}
    </section>
  )
}
