import React, { useEffect, useId, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, AlertCircle, Inbox, Loader2, X } from 'lucide-react'

export function PageHeader({ title, description, actions, badge }) {
  return (
    <div className="mb-6 flex flex-col gap-3 border-b border-ivory-200 pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 id="page-main-heading" tabIndex={-1} className="text-xl font-semibold tracking-tight text-slateink-900 sm:text-2xl">
            {title}
          </h1>
          {badge}
        </div>
        {description && <p className="mt-1 text-sm text-slateink-500">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function KpiMetric({ label, value, subtext, tone = 'neutral' }) {
  const toneClasses = {
    neutral: 'text-slateink-900',
    sage: 'text-sage-700',
    amber: 'text-ochre-600',
    crimson: 'text-crimson-600',
    steel: 'text-steel-600',
  }
  return (
    <div className="rounded-lg border border-ivory-200 bg-white px-4 py-3.5">
      <div className="text-xs font-medium uppercase tracking-wider text-slateink-500">{label}</div>
      <div className={`mt-1.5 text-2xl font-semibold tabular-nums ${toneClasses[tone] || toneClasses.neutral}`}>
        {value}
      </div>
      {subtext && <div className="mt-1 text-xs text-slateink-500">{subtext}</div>}
    </div>
  )
}

export function RiskBadge({ level, probability }) {
  const map = {
    low: 'border-sage-100 bg-sage-50 text-sage-700',
    medium: 'border-amber-200 bg-ochre-50 text-ochre-600',
    high: 'border-red-200 bg-crimson-50 text-crimson-600',
  }
  const normalized = (level || 'low').toLowerCase()
  const label = normalized.charAt(0).toUpperCase() + normalized.slice(1)
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${map[normalized] || map.low}`}>
      <span>{label}</span>
      {typeof probability === 'number' && (
        <span className="tabular-nums opacity-80">({(probability * 100).toFixed(1)}%)</span>
      )}
    </span>
  )
}

export function StatusBadge({ status }) {
  const styles = {
    pending: 'border-amber-200 bg-ochre-50 text-ochre-600',
    confirmed: 'border-sky-200 bg-steel-50 text-steel-600',
    checked_in: 'border-sage-100 bg-sage-50 text-sage-700',
    completed: 'border-ivory-300 bg-ivory-100 text-slateink-700',
    cancelled: 'border-red-200 bg-crimson-50 text-crimson-600',
    no_show: 'border-red-200 bg-crimson-50 text-crimson-600',
    active: 'border-sage-100 bg-sage-50 text-sage-700',
    operational: 'border-sage-100 bg-sage-50 text-sage-700',
    maintenance: 'border-amber-200 bg-ochre-50 text-ochre-600',
    out_of_service: 'border-red-200 bg-crimson-50 text-crimson-600',
    inactive: 'border-ivory-300 bg-ivory-100 text-slateink-500',
    applied: 'border-sage-100 bg-sage-50 text-sage-700',
    acknowledged: 'border-sky-200 bg-steel-50 text-steel-600',
    dismissed: 'border-ivory-300 bg-ivory-100 text-slateink-500',
  }
  const text = (status || '').replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${styles[status] || styles.completed}`}>
      {text}
    </span>
  )
}

export function LoadingState({ message = 'Loading operational data...' }) {
  return (
    <div className="flex items-center justify-center gap-2.5 rounded-lg border border-ivory-200 bg-white py-14 text-sm text-slateink-500">
      <Loader2 className="h-4 w-4 animate-spin text-sage-600" aria-hidden="true" />
      <span>{message}</span>
    </div>
  )
}

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null
  return (
    <div role="alert" className="mb-4 flex items-center justify-between gap-3 rounded-lg border border-red-200 bg-crimson-50 px-4 py-3 text-sm text-crimson-600">
      <div className="flex items-center gap-2">
        <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{error}</span>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded border border-red-300 bg-white px-2.5 py-1 text-xs font-medium text-crimson-600 hover:bg-red-50"
        >
          Retry
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-ivory-300 bg-white px-6 py-12 text-center">
      <Inbox className="h-8 w-8 text-slateink-400" aria-hidden="true" />
      <h2 className="mt-3 text-sm font-semibold text-slateink-900">{title}</h2>
      {description && <p className="mt-1 max-w-md text-xs text-slateink-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function NativeDialog({ open, onClose, title, children, maxWidth = 'max-w-xl' }) {
  const dialogRef = useRef(null)
  const titleId = useId()

  useEffect(() => {
    const el = dialogRef.current
    if (!el) return
    if (open && !el.open) {
      el.showModal()
    } else if (!open && el.open) {
      el.close()
    }
  }, [open])

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose()
      }}
      className={`w-full ${maxWidth} rounded-xl border border-ivory-200 bg-white p-0 text-slateink-900 shadow-lg`}
    >
      <div className="flex items-center justify-between border-b border-ivory-200 px-5 py-3.5">
        <h2 id={titleId} className="text-base font-semibold text-slateink-900">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="rounded p-1 text-slateink-500 hover:bg-ivory-100 hover:text-slateink-900"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <div className="max-h-[80vh] overflow-y-auto px-5 py-4">{children}</div>
    </dialog>
  )
}

export function SortableTable({
  caption,
  columns,
  rows,
  rowKey,
  emptyTitle = 'No records found',
  emptyDescription = 'Adjust your filters or add a new record.',
}) {
  const captionId = useId()
  const [sortCol, setSortCol] = useState(null)
  const [sortDir, setSortDir] = useState('ascending')

  const handleSort = (col) => {
    if (!col.sortable) return
    if (sortCol === col.key) {
      setSortDir((prev) => (prev === 'ascending' ? 'descending' : 'ascending'))
    } else {
      setSortCol(col.key)
      setSortDir('ascending')
    }
  }

  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' })
  const sortedRows = React.useMemo(() => {
    if (!sortCol) return rows
    const colDef = columns.find((c) => c.key === sortCol)
    const factor = sortDir === 'ascending' ? 1 : -1
    return [...rows].sort((a, b) => {
      const av = colDef?.sortValue ? colDef.sortValue(a) : a[sortCol]
      const bv = colDef?.sortValue ? colDef.sortValue(b) : b[sortCol]
      if (colDef?.type === 'number') {
        return factor * ((Number(av) || 0) - (Number(bv) || 0))
      }
      return factor * collator.compare(String(av ?? ''), String(bv ?? ''))
    })
  }, [rows, sortCol, sortDir, columns])

  if (!rows.length) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />
  }

  return (
    <div className="rounded-lg border border-ivory-200 bg-white">
      <div
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
        className="overflow-x-auto"
      >
        <table className="min-w-full border-collapse text-left text-sm">
          <caption id={captionId} className="visually-hidden">
            {caption}
          </caption>
          <thead className="border-b border-ivory-200 bg-ivory-50 text-xs font-semibold uppercase tracking-wider text-slateink-500">
            <tr>
              {columns.map((col) => {
                const isSorted = sortCol === col.key
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={isSorted ? sortDir : undefined}
                    className={col.sortable ? 'p-0' : 'px-4 py-3 whitespace-nowrap'}
                  >
                    {col.sortable ? (
                      <button
                        type="button"
                        aria-description="Sortable"
                        onClick={() => handleSort(col)}
                        className="flex w-full items-center gap-1.5 px-4 py-3 text-left font-semibold uppercase tracking-wider text-slateink-500 hover:bg-ivory-100 hover:text-slateink-900 whitespace-nowrap"
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sortDir === 'ascending' ? (
                            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3.5 w-3.5 opacity-40" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-ivory-200">
            {sortedRows.map((row) => (
              <tr key={rowKey(row)} className="hover:bg-ivory-50/70">
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3 align-middle ${col.cellClass || ''}`}>
                    {col.render ? col.render(row) : row[col.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
