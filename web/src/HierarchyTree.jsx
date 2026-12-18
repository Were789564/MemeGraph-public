import React, { useEffect, useState } from 'react'
import { getJSON } from './nav.js'
import { Link } from './link.jsx'
import { useLang } from './i18n.jsx'

// Situation hierarchy (BROADER) as an indented tree. Bar = memes reachable from the concept
// (its own plus all narrower ones), so the reader sees how far multi-hop reasoning widens a query.

function Node({ n, max, depth }) {
  const { t, cname } = useLang()
  const [open, setOpen] = useState(depth < 2)
  const kids = n.children || []
  return (
    <li>
      <div className="trow">
        {kids.length > 0
          ? <button type="button" className="twist" aria-expanded={open} onClick={() => setOpen(!open)}
            aria-label={open ? t('收起', 'Collapse') : t('展開', 'Expand')}>{open ? '−' : '+'}</button>
          : <span className="twist leaf" />}
        <Link to={{ mode: 'situation', id: n.id }} className="tname">{cname(n)}</Link>
        <span className="tbar" data-tip={t(`直接 ${n.memes} 張，連同下位共 ${n.memes_total} 張`, `${n.memes} direct, ${n.memes_total} with narrower`)}>
          <b className="total" style={{ width: `${(n.memes_total / max) * 100}%` }} />
          <b className="direct" style={{ width: `${(n.memes / max) * 100}%` }} />
        </span>
        <output>{n.memes}{n.memes_total !== n.memes && <small> ({n.memes_total})</small>}</output>
      </div>
      {open && kids.length > 0 && <ul>{kids.map((k) => <Node key={k.id} n={k} max={max} depth={depth + 1} />)}</ul>}
    </li>
  )
}

export default function HierarchyTree() {
  const { t, cname } = useLang()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { getJSON('/api/hierarchy').then(setData).catch((e) => setError(String(e))) }, [])
  if (error) return <p className="error">{error}</p>
  if (!data) return <p className="thinking">{t('載入中…', 'Loading…')}</p>
  const max = Math.max(1, ...data.situations.map((s) => s.memes_total))
  return (
    <div className="tree">
      <div className="legend">
        <span><i className="key sit" />{t('直接標這個情境', 'tagged directly')}</span>
        <span><i className="key sit soft" />{t('連同下位情境（推理可達）', 'with narrower (reachable by reasoning)')}</span>
      </div>
      <ul className="troot">{data.situations.map((n) => <Node key={n.id} n={n} max={max} depth={0} />)}</ul>
      {data.flat_situations?.length > 0 && (
        <>
          <h4>{t(`不在階層裡的情境（${data.flat_situations.length}）`, `Situations outside the hierarchy (${data.flat_situations.length})`)}</h4>
          <p className="hint">{t('這些情境沒有更廣或更具體的情境，只能直接比對。', 'These have no broader or narrower situation, so they match directly only.')}</p>
          <div className="chips">
            {data.flat_situations.map((s) => (
              <Link key={s.id} to={{ mode: 'situation', id: s.id }} className="chip">{cname(s)} <small>{s.memes}</small></Link>))}
          </div>
        </>
      )}
    </div>
  )
}
