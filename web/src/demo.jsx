import React, { useEffect, useRef, useState } from 'react'
import { useLang } from './i18n.jsx'
import { demoData, go } from './nav.js'

// Demo mode (?demo=1): the normal website for the talk and the video. Search answers for the recorded
// sentences come from /demo/snapshot.json (nav.js), so nothing waits on the LLM; the header says so.
// A small step control at the bottom walks through the talk's pages; ← / → (or a clicker's PageUp /
// PageDown) do the same, H hides the control for recording.

const COMFORT = '朋友考試考砸了，想安慰他'
const SELF = '我考試考砸了，想自嘲'
// `to` is a normal page URL; `anchor` is scrolled into view once the page has drawn it
export const STEPS = [
  { zh: '本體推理', en: 'Ontology reasoning', to: { mode: 'ontology' } },
  { zh: '一張梗圖，多種用法', en: 'One meme, several usages', to: { mode: 'meme', id: 'M123' } },
  { zh: '依情境推薦', en: 'Context-aware recommendation', to: { mode: 'search' } },
  { zh: '和傳統 RAG 比較', en: 'Vector-only vs GraphRAG', to: { mode: 'search', q: COMFORT, view: 'compare' }, anchor: '.answer' },
  { zh: '多跳推理', en: 'Multi-hop retrieval', to: { mode: 'search', q: SELF }, anchor: '.result.multihop' },
  { zh: '在圖譜上看路徑', en: 'Paths on the graph', to: { mode: 'graph', q: SELF } },
  { zh: '圖分析', en: 'Graph analysis', to: { mode: 'insights' } },
]

function scrollWhenReady(selector) {
  const t0 = performance.now()
  const tick = () => {
    const el = document.querySelector(selector)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    else if (performance.now() - t0 < 6000) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

export function goStep(n) {
  const s = STEPS[n - 1]
  go({ ...s.to, demo: '1', step: String(n) })
  if (s.anchor) scrollWhenReady(s.anchor)
}

// leave demo mode on the same page
function exitHref() {
  const p = new URLSearchParams(window.location.search)
  p.delete('demo'); p.delete('step')
  return '?' + p.toString()
}

export function DemoTag() {
  const { t, lang } = useLang()
  const [meta, setMeta] = useState(null)
  const [open, setOpen] = useState(false)
  useEffect(() => { demoData().then((d) => setMeta(d.meta)).catch(() => setMeta({ missing: true })) }, [])
  const box = useRef(null)
  useEffect(() => {
    if (!open) return
    const close = (e) => { if (e.key === 'Escape' || (e.type === 'pointerdown' && !box.current?.contains(e.target))) setOpen(false) }
    window.addEventListener('keydown', close); window.addEventListener('pointerdown', close)
    return () => { window.removeEventListener('keydown', close); window.removeEventListener('pointerdown', close) }
  }, [open])
  const day = meta?.generated_at ? new Date(meta.generated_at).toLocaleDateString(lang === 'en' ? 'en-US' : 'zh-TW', { month: 'numeric', day: 'numeric' }) : ''
  return (
    <div className="demotag" ref={box}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}>
        {meta?.missing ? t('Demo 資料不存在', 'Demo data missing') : t(`Demo 資料 · ${day} 錄製`, `Demo data · recorded ${day}`)}
      </button>
      {open && (
        <div className="demopop" role="dialog" aria-label={t('Demo 資料', 'Demo data')}>
          <p>{t('搜尋和並排比較的結果是事先用這套系統跑出來、存下來的，所以不用等 LLM；只收錄「試試看」的幾個句子。圖分析使用已保存的實驗資料，情境排序在瀏覽器內計算。本體、圖譜和梗圖頁讀取 API。',
            'Search and comparison results were produced by this system beforehand and saved, so there is no LLM wait; only the example sentences are recorded. Graph analysis uses saved study data and ranks situations in your browser. Ontology, graph and meme pages use the API.')}</p>
          {meta && !meta.missing && (
            <dl>
              <dt>{t('錄製時間', 'Recorded')}</dt><dd>{meta.generated_at.replace('T', ' ')}</dd>
              <dt>{t('解析模型', 'Parse model')}</dt><dd>{meta.llm_model || t('沒有 LLM（e5 概念連結）', 'no LLM (e5 concept linking)')}</dd>
              <dt>{t('程式／資料版本', 'Code / data')}</dt><dd>{meta.code_version} · {meta.data_fingerprint}</dd>
            </dl>
          )}
          <a href={exitHref()}>{t('離開 Demo 模式', 'Leave demo mode')}</a>
        </div>
      )}
    </div>
  )
}

export function DemoBar({ step }) {
  const { t } = useLang()
  const n = Math.min(STEPS.length, Math.max(1, Number(step) || 1))
  const [hidden, setHidden] = useState(false)
  const nRef = useRef(n)
  nRef.current = n
  useEffect(() => {
    const on = (e) => {
      const tag = e.target?.tagName
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag) || e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key
      if ((k === 'ArrowRight' || k === 'PageDown') && nRef.current < STEPS.length) { e.preventDefault(); goStep(nRef.current + 1) }
      else if ((k === 'ArrowLeft' || k === 'PageUp') && nRef.current > 1) { e.preventDefault(); goStep(nRef.current - 1) }
      else if (k === 'h' || k === 'H') setHidden((x) => !x)
    }
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [])
  // opening a step URL directly (or reloading) also scrolls to its focus
  useEffect(() => { const a = STEPS[n - 1].anchor; if (a) scrollWhenReady(a) }, []) // eslint-disable-line
  const s = STEPS[n - 1]
  return (
    <nav className={`demobar ${hidden ? 'hidden' : ''}`} aria-label={t('Demo 步驟', 'Demo steps')}>
      <button type="button" onClick={() => goStep(n - 1)} disabled={n === 1} aria-label={t('上一步', 'Previous step')}>‹</button>
      <button type="button" className="here" onClick={() => goStep(n)} title={t('回到這一步的畫面', 'Back to this step’s page')}>
        <b>{n} / {STEPS.length}</b> {t(s.zh, s.en)}
      </button>
      <button type="button" onClick={() => goStep(n + 1)} disabled={n === STEPS.length} aria-label={t('下一步', 'Next step')}>›</button>
    </nav>
  )
}

// A sentence (or method) that was not recorded: say so and offer the recorded ones.
export function DemoMissNote({ kind, onPick }) {
  const { t } = useLang()
  const [list, setList] = useState([])
  useEffect(() => { demoData().then((d) => setList(d.queries)).catch(() => {}) }, [])
  return (
    <div className="demomiss" role="status">
      <p>{kind === 'method'
        ? t('Demo 模式只收錄 GraphRAG（M）和並排比較的結果。要試其他方法，請離開 Demo 模式。', 'Demo mode has recorded results for GraphRAG (M) and the comparison only. Leave demo mode to try other methods.')
        : t('Demo 模式只收錄下面這幾句的結果：', 'Demo mode has recorded results for these sentences only:')}</p>
      {kind !== 'method' && (
        <div className="examples">
          {list.map((e) => <button key={e.q} type="button" onClick={() => onPick(e.q)} title={e.gloss}>{t(e.q, e.gloss)}</button>)}
        </div>
      )}
    </div>
  )
}
