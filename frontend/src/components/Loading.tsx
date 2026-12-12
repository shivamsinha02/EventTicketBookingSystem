export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div
      className="flex items-center justify-center gap-3 py-16 text-sm font-medium text-slate-600"
      role="status"
      aria-live="polite"
    >
      <span
        aria-hidden="true"
        className="size-5 animate-spin rounded-full border-2 border-emerald-700 border-t-transparent"
      />
      {label}
    </div>
  )
}
