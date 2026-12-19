import { useId } from 'react'

export function ProjectSiteIcon({ className }: { className: string }) {
  const id = useId()
  const glass = `url(#${id}-glass)`
  const shade = `url(#${id}-shade)`

  return (
    <svg className={className} viewBox="0 0 48 48" aria-hidden="true">
      <defs>
        <linearGradient id={`${id}-glass`} x1="0" y1="0" x2="0.3" y2="1">
          <stop stopColor="#c9f1ff" />
          <stop offset=".52" stopColor="currentColor" />
          <stop offset="1" stopColor="#477ce4" />
        </linearGradient>
        <linearGradient id={`${id}-shade`} x1="0" y1="0" x2=".65" y2="1">
          <stop stopColor="#6099f9" />
          <stop offset="1" stopColor="#224299" />
        </linearGradient>
      </defs>
      <g fill="#e0f4ff">
        <path d="M3 9 17 2l14 7-14 7Z" />
        <path d="M23 22 34 16.5 45 22l-11 5.5Z" />
      </g>
      <g fill={glass}>
        <path d="m3 9 14 7v25L3 34Z" />
        <path d="m23 22 11 5.5v18L23 40Z" />
      </g>
      <g fill={shade}>
        <path d="m17 16 14-7v6.5l-10 5V39l-4 2Z" />
        <path d="m34 27.5 11-5.5v18l-11 5.5Z" />
      </g>
      <path fill="#fff" opacity=".22" d="m3 9 14 7v5L3 29Zm20 13 11 5.5v2L23 36Z" />
      <path stroke="#244c9b" strokeWidth="1.5" opacity=".72" d="M7.7 11.35v25m4.6-22.7v25M28.5 24.75v18" />
      <path stroke="#d5efff" d="M17 16v24.5M34 27.5V45" />
    </svg>
  )
}
