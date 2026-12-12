export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <p className="loading" role="status">
      <span className="spinner" />
      {label}
    </p>
  )
}

/** Khung xám nhấp nháy giữ chỗ cho nội dung đang tải. */
export function Skeleton({ label = 'Loading…', rows = 6 }: { label?: string; rows?: number }) {
  return (
    <div className="skeleton" role="status" aria-label={label}>
      {Array.from({ length: rows }, (_, row) => (
        <i key={row} />
      ))}
    </div>
  )
}
