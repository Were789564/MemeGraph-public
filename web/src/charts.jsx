import React from 'react'
import { useLang } from './i18n.jsx'

// Small, dependency-free charts. Marks carry colour; all text uses text tokens.
// Every chart has a hover tooltip (data-tip) and a table view.

const fmt = (v, d = 0) => (typeof v === 'number' ? v.toLocaleString(undefined, { maximumFractionDigits: d }) : v)

export function Kpis({ items }) {
  return (
    <div className="kpis">
      {items.map((k) => (
        <div key={k.label} className="kpi">
          <b>{fmt(k.value)}</b>
          <span>{k.label}</span>
          {k.note && <small>{k.note}</small>}
        </div>
      ))}
    </div>
  )
}

function TableView({ caption, head, rows }) {
  const { t } = useLang()
  return (
    <details className="tableview">
      <summary>{t('以表格檢視', 'Show as table')}</summary>
      <table>
        <caption className="sr">{caption}</caption>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
      </table>
    </details>
  )
}

// Ranked horizontal bars, one series. rows: [{label, value, tip?, mark?, onClick?}]
export function BarList({ title, rows, unit = '', max, color = 'var(--ink)', valueDigits = 0, head }) {
  const { t } = useLang()
  const m = max ?? (Math.max(...rows.map((r) => r.value), 0) || 1)
  return (
    <figure className="chart barlist">
      {title && <figcaption>{title}</figcaption>}
      <ol>
        {rows.map((r) => {
          const tip = r.tip || `${r.label}：${fmt(r.value, valueDigits)}${unit}`
          const inner = (
            <>
              <span className="lab">{r.mark && <i className="key" style={{ background: r.mark }} />}{r.label}</span>
              <span className="track" data-tip={tip}>
                <b style={{ width: `${(r.value / m) * 100}%`, background: r.color || color }} />
                <output>{fmt(r.value, valueDigits)}{unit}</output>
              </span>
            </>
          )
          return (
            <li key={r.label}>
              {r.onClick ? <button type="button" onClick={r.onClick} aria-label={tip}>{inner}</button> : inner}
            </li>
          )
        })}
      </ol>
      <TableView caption={title} head={head || [t('項目', 'Item'), t('數值', 'Value')]}
        rows={rows.map((r) => [r.label, fmt(r.value, valueDigits) + unit])} />
    </figure>
  )
}

// Before -> after per item (e.g. collected -> kept per source).
export function Dumbbell({ title, rows, fromLabel, toLabel }) {
  const m = Math.max(...rows.map((r) => r.from), 1)
  return (
    <figure className="chart dumbbell">
      {title && <figcaption>{title}</figcaption>}
      <div className="legend">
        <span><i className="dot hollow" />{fromLabel}</span><span><i className="dot" />{toLabel}</span>
      </div>
      <ol>
        {rows.map((r) => (
          <li key={r.label}>
            <span className="lab">{r.label}</span>
            <span className="track" data-tip={`${r.label}：${fromLabel} ${r.from} → ${toLabel} ${r.to}`}>
              <b style={{ left: `${(r.to / m) * 100}%`, width: `${((r.from - r.to) / m) * 100}%` }} />
              <i className="dot" style={{ left: `${(r.to / m) * 100}%` }} />
              <i className="dot hollow" style={{ left: `${(r.from / m) * 100}%` }} />
            </span>
            <output>{r.from} → {r.to}</output>
          </li>
        ))}
      </ol>
      <TableView caption={title} head={['', fromLabel, toLabel]} rows={rows.map((r) => [r.label, r.from, r.to])} />
    </figure>
  )
}

// One whole split into a few parts, read at a glance. parts: [{label, value, color}]
export function SegBar({ title, parts }) {
  const total = parts.reduce((s, p) => s + p.value, 0) || 1
  return (
    <figure className="chart segbar">
      {title && <figcaption>{title}</figcaption>}
      <div className="bar">
        {parts.map((p) => (
          <b key={p.label} style={{ flexGrow: p.value, background: p.color }}
            data-tip={`${p.label}：${p.value}（${Math.round((p.value / total) * 100)}%）`} />
        ))}
      </div>
      <div className="legend">
        {parts.map((p) => (
          <span key={p.label}><i className="key" style={{ background: p.color }} />{p.label} <b>{p.value}</b></span>
        ))}
      </div>
    </figure>
  )
}

// A ratio against its whole, e.g. review acceptance.
export function Meter({ label, value, color = 'var(--ink)', digits = 1, suffix = '%' }) {
  return (
    <div className="kmeter" data-tip={`${label}：${fmt(value * 100, digits)}${suffix}`}>
      <span>{label}</span>
      <b><i style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%`, background: color }} /></b>
      <output>{fmt(value * 100, digits)}{suffix}</output>
    </div>
  )
}
