import React, { useEffect, useState } from 'react'
import { getJSON, replaceURL } from './nav.js'
import { Link } from './link.jsx'
import { useLang } from './i18n.jsx'

// Ontology & reasoning: the TBox as one diagram, why Usage is a node, the rules, and one inference chain
// (M123) stepped through with asserted vs inferred facts.

function Diagram() {
  const { t } = useLang()
  // hand-placed boxes; arrows are object properties
  const box = (x, y, w, cls, title, sub) => (
    <g className={`obox ${cls}`} transform={`translate(${x},${y})`}>
      <rect width={w} height={sub ? 62 : 46} rx="12" />
      <text x={w / 2} y={sub ? 26 : 29} className="otitle">{title}</text>
      {sub && <text x={w / 2} y={46} className="osub">{sub}</text>}
    </g>
  )
  const arrow = (d, label, lx, ly, cls = '') => (
    <g className={`oarrow ${cls}`}>
      <path d={d} markerEnd="url(#ah)" />
      <text x={lx} y={ly}>{label}</text>
    </g>
  )
  return (
    <svg className="odiagram" viewBox="0 0 920 360" role="img"
      aria-label={t('本體圖：梗圖有多個用法，每個用法連到情境、意圖、情緒、對象與語氣；情境之間有上位關係。',
        'Ontology: a meme has several usages; each usage links a situation, an intent, an emotion, a target and a tone; situations have broader links.')}>
      <defs>
        <marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" />
        </marker>
      </defs>
      {box(20, 150, 150, 'meme', t('梗圖', 'Meme'), 'mg:Meme')}
      {box(290, 150, 170, 'usage', t('用法', 'Usage'), t('一次使用的情境', 'one way it is used'))}
      {box(620, 30, 200, 'sit', t('情境', 'Situation'), t('發生了什麼事', 'what happened'))}
      {box(620, 150, 200, 'int', t('意圖', 'Intent'), t('想做什麼（言語行為）', 'what you want to do'))}
      {box(620, 270, 200, 'emo', t('情緒', 'Emotion'), t('感受到什麼', 'what you feel'))}
      {box(290, 290, 170, 'lit', t('對象・語氣', 'target · tone'), t('自己／他人／事件', 'self / others / event'))}
      {arrow('M170,181 L288,181', 'hasUsage', 229, 172)}
      {arrow('M460,165 L618,72', 'inSituation', 520, 104)}
      {arrow('M460,181 L618,181', 'hasIntent', 540, 172)}
      {arrow('M460,197 L618,292', 'expressesEmotion', 548, 262)}
      {arrow('M375,212 L375,288', t('資料屬性', 'data properties'), 386, 256, 'data')}
      <g className="oarrow broader">
        <path d="M820,48 C 860,48 860,92 820,92" markerEnd="url(#ah)" />
        <text x="760" y="116">broader ({t('可遞移', 'transitive')})</text>
      </g>
    </svg>
  )
}

const assertedCount = (chain) => chain.steps.filter((s) => s.kind === 'asserted').length

function Chain({ chain, shown, setShown }) {
  const { t } = useLang()
  const steps = chain.steps
  return (
    <div className="chain">
      <ol>
        {steps.map((s, i) => (
          <li key={i} className={`${s.kind} ${i < shown ? 'shown' : 'pending'}`}>
            <span className="kind">{s.kind === 'asserted' ? t('資料中寫的', 'asserted') : t('推理得到', 'inferred')}{s.rule && <b> {s.rule}</b>}</span>
            <span className="triple">
              <span>{s.subject_label || s.subject}</span>
              <code>{s.predicate}</code>
              <span>{s.object_label || s.object}</span>
            </span>
          </li>
        ))}
      </ol>
      <div className="chainctl">
        <button type="button" onClick={() => setShown(Math.min(steps.length, shown + 1))} disabled={shown >= steps.length}>
          {t('推理下一步', 'Next inference')}</button>
        <button type="button" className="ghost" onClick={() => setShown(steps.length)} disabled={shown >= steps.length}>{t('全部推完', 'Run all')}</button>
        <button type="button" className="ghost" onClick={() => setShown(assertedCount(chain))}>{t('重來', 'Reset')}</button>
        <Link to={{ mode: 'meme', id: chain.meme }}>{t('看這張梗圖', 'Open this meme')}</Link>
      </div>
    </div>
  )
}

const TABS = [['reason', '推理', 'Reasoning'], ['design', '本體設計', 'Ontology design'], ['schema', '類別與屬性', 'Classes & properties']]

// Three tabs, each one screen on a desktop: the M123 inference chain with its rules, the design, the schema.
export default function OntologyView({ tab: initialTab }) {
  const { t, lang } = useLang()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState(TABS.some(([k]) => k === initialTab) ? initialTab : 'reason')
  const [shown, setShown] = useState(0)
  useEffect(() => {
    getJSON('/api/ontology').then((d) => { setData(d); setShown(assertedCount(d.example_chain)) }).catch((e) => setError(String(e)))
  }, [])
  const pick = (k) => { setTab(k); replaceURL({ mode: 'ontology', ...(k === 'reason' ? {} : { tab: k }) }) }
  // rules used by the inferences shown so far light up next to the chain
  const used = new Set((data?.example_chain.steps || []).slice(0, shown).map((s) => s.rule).filter(Boolean))
  const latest = data?.example_chain.steps[shown - 1]?.rule
  return (
    <section className="ontology fitpage">
      <div className="pagehead">
        <h1 className="title">{t('本體與推理', 'Ontology & reasoning')}</h1>
        <div className="tabs" role="tablist" aria-label={t('本體頁分頁', 'Ontology page sections')}>
          {TABS.map(([k, zh, en]) => (
            <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => pick(k)}>{t(zh, en)}</button>))}
        </div>
      </div>
      {error && <p className="error">{error}</p>}

      {tab === 'design' && (
        <div className="tabpanel tp-design" role="tabpanel">
          <div>
            <p className="lede">{t('同一張梗圖可以用在很不一樣的場合。所以我們不把標籤直接貼在梗圖上，而是先建一個「用法」節點，把一次使用的情境、意圖、情緒和對象綁在一起。',
              'One meme can be used in very different situations. So tags are not attached to the meme directly: a Usage node ties together the situation, intent, emotion and target of one way of using it.')}</p>
            <Diagram />
          </div>
          <div className="why">
            <div>
              <h3>{t('為什麼要有「用法」', 'Why a Usage node')}</h3>
              <p>{t('如果把「考試考砸」「安慰」「自嘲」都直接貼在同一張圖上，就分不出它是用來安慰別人還是嘲笑自己。用法節點是 n 元關係的標準做法（Noy & Rector, 2006）。',
                'Tagging one meme with “failed exam”, “comfort” and “self-mockery” loses which goes with which. A Usage node is the standard pattern for n-ary relations (Noy & Rector, 2006).')}</p>
            </div>
            <div>
              <h3>{t('意圖和情緒為什麼分開', 'Why intent ≠ emotion')}</h3>
              <p>{t('意圖是你想用這張圖「做」的事（言語行為，如安慰、吐槽），情緒是你「感受到」的狀態（如難過、傻眼）。同一個情緒可以配不同意圖。',
                'An intent is what you do with the meme (a speech act such as comforting or roasting); an emotion is what you feel. One emotion can serve different intents.')}</p>
            </div>
            <div>
              <h3>{t('為什麼只有情境有上位', 'Why only situations are layered')}</h3>
              <p>{t('「剛分手」屬於「感情不順」，再屬於「遭遇挫折」，往上找能補足資料少的情境；意圖往上找會把安慰和吐槽混在一起，所以不做。',
                '“Just broke up” is “relationship trouble”, which is a “setback”: climbing helps rare situations. Climbing intents would mix comfort with roasting, so we do not.')}</p>
            </div>
          </div>
        </div>
      )}

      {tab === 'reason' && data && (
        <div className="tabpanel tp-reason" role="tabpanel" id="chain">
          <div>
            <h2>{t('一條推理鏈：M123 為什麼算「挫折梗圖」', 'One inference chain: why M123 is a SetbackMeme')}</h2>
            <p className="how">{t('OWL 2 RL 推理器（owlrl）由資料中寫的事實推出新事實。按「推理下一步」逐步看，右邊會亮出用到的規則。',
              'An OWL 2 RL reasoner (owlrl) derives new facts from asserted ones. Step through with “Next inference”; the rule used lights up on the right.')}</p>
            <Chain chain={data.example_chain} shown={shown} setShown={setShown} />
          </div>
          <aside>
            <h2>{t('規則', 'Rules')}</h2>
            <ul className="rules">
              {data.rules.map((r) => (
                <li key={r.id} className={`${used.has(r.id) ? 'used' : ''} ${latest === r.id ? 'latest' : ''}`}>
                  <b>{r.id}</b>{lang === 'en' ? r.en : r.zh}</li>))}
            </ul>
            <div className="kpis">
              <div className="kpi"><b>{data.reasoning.asserted.toLocaleString()}</b><span>{t('資料中寫的三元組', 'asserted triples')}</span></div>
              <div className="kpi"><b>{data.reasoning.inferred.toLocaleString()}</b><span>{t('推理新增的三元組', 'inferred triples')}</span></div>
              <div className="kpi"><b>{data.reasoning.consistent ? t('一致', 'yes') : t('不一致', 'no')}</b><span>{t('本體一致', 'consistent')}</span>
                <small>{t(`違反限制 ${data.reasoning.violations ?? 0} 筆`, `${data.reasoning.violations ?? 0} violations`)}</small></div>
            </div>
          </aside>
        </div>
      )}

      {tab === 'schema' && data && (
        <div className="tabpanel tp-schema tableview" role="tabpanel">
          <h2>{t(`類別（${data.classes.length}）`, `Classes (${data.classes.length})`)}</h2>
          <table>
            <thead><tr><th>{t('類別', 'Class')}</th><th>{t('上層', 'Parent')}</th><th>{t('定義', 'Definition')}</th></tr></thead>
            <tbody>{data.classes.map((c) => (
              <tr key={c.id}><td>{lang === 'en' ? c.label_en || c.id : c.label || c.id}</td><td>{c.parent || '—'}</td>
                <td>{c.defined ? c.definition_text : '—'}</td></tr>))}</tbody>
          </table>
          <h2>{t(`物件屬性（${data.object_properties.length}）`, `Object properties (${data.object_properties.length})`)}</h2>
          <table>
            <thead><tr><th>{t('物件屬性', 'Object property')}</th><th>domain → range</th><th>{t('特性', 'Characteristics')}</th></tr></thead>
            <tbody>{data.object_properties.map((p) => (
              <tr key={p.id}><td><code>{p.id}</code></td><td>{p.domain} → {p.range}</td>
                <td>{[...(p.characteristics || []), p.inverse && `inverse ${p.inverse}`, p.chain?.length && `chain ${p.chain.join(' ∘ ')}`].filter(Boolean).join('; ') || '—'}</td></tr>))}</tbody>
          </table>
          {data.alignment?.length > 0 && (
            <>
              <h2>{t('Wikidata 對應', 'Wikidata alignment')}</h2>
              <table>
                <thead><tr>{Object.keys(data.alignment[0]).map((k) => <th key={k}>{k}</th>)}</tr></thead>
                <tbody>{data.alignment.map((row, i) => <tr key={i}>{Object.values(row).map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody>
              </table>
            </>
          )}
        </div>
      )}
    </section>
  )
}
