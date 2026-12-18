import React, { useEffect, useState } from 'react'
import GraphView from './GraphView.jsx'
import OntologyView from './OntologyView.jsx'
import DataView from './DataView.jsx'
import InsightsView from './InsightsView.jsx'
import { LangProvider, FACETS, facetLabel, targetLabel, useLang } from './i18n.jsx'
import { TYPE_TO_FACET, getJSON, go, kindOf, params, replaceURL } from './nav.js'
import { Link } from './link.jsx'
import { DemoBar, DemoMissNote, DemoTag } from './demo.jsx'

const METHODS = ['M', 'B3', 'B2', 'B1', 'B0']
const methodLabel = (m, t) => ({
  M: t('GraphRAG 完整版', 'GraphRAG (full)'),
  B3: t('用法比對，不做多跳', 'usage match, no multi-hop'),
  B2: t('扁平標籤', 'flat tags'),
  B1: t('解析＋語意，不用圖譜', 'parse + semantic, no graph'),
  B0: t('傳統 RAG（純向量）', 'traditional RAG (vector only)'),
}[m])
const modeLabel = (m, t) => ({
  llm_parse: t('LLM 解析', 'LLM parse'), live_linking: t('e5 概念連結（備援）', 'e5 concept linking (fallback)'),
  cached_parse: t('快取解析', 'cached parse'), none: t('不解析，只比對文字', 'no parsing, text only'),
}[m] || m)
export const EXAMPLES = [
  ['朋友考試考砸了，想安慰他', 'My friend failed an exam and I want to comfort him'],
  ['我考試考砸了，想自嘲', 'I failed my exam and want to make fun of myself'],
  ['同事又雙標，好想吐槽', 'My coworker has double standards again; I want to roast him'],
  ['朋友說他終於脫單了', 'My friend says he finally has a partner'],
]

// ------------------------------------------------------------------ small pieces

// hits (optional): which of these tags matched the query -- concept ids, plus 'target'/'target-miss'.
// Matched tags get a check mark; the others are dimmed, so the card shows at a glance what fitted.
export function Facets({ usage, hits }) {
  const { t, cname } = useLang()
  const mark = (on) => (!hits ? '' : on ? ' hit' : ' miss')
  const tip = (on) => (!hits ? '' : on ? t('（和你的情境相符）', ' (matches your query)') : t('（你的查詢沒有提到）', ' (not in your query)'))
  return (
    <div className={`facets ${hits ? 'marked' : ''}`}>
      {FACETS.flatMap((f) =>
        (usage[f] || []).map((c) => (
          <button key={c.id} className={`facet ${f}${mark(hits?.has(c.id))}`} onClick={() => go({ mode: 'situation', id: c.id })}
            title={t(`看所有「${c.name}」的梗圖`, `All memes for “${cname(c)}”`) + tip(hits?.has(c.id))}>
            <span>{facetLabel(f, t)}</span>{cname(c)}
          </button>
        )),
      )}
      {usage.target && <span className={`facet plain${hits && (hits.has('target') || hits.has('target-miss')) ? mark(hits.has('target')) : ''}`}>
        <span>{t('對象', 'Target')}</span>{targetLabel(usage.target, t)}</span>}
      {usage.tone && <span className="facet plain"><span>{t('語氣', 'Tone')}</span>{usage.tone}</span>}
    </div>
  )
}

// Knowledge paths drawn as transit lines: each concept is a station, BROADER hops are thick rails,
// and all lines merge into one terminal (the usage of this meme).
function Line({ path }) {
  const { pname, t } = useLang()
  const stops = path.nodes.map((id, i) => ({ id, name: pname(path.names, path.names_en, i), kind: kindOf(id) }))
    .filter((s) => s.kind !== 'usage' && s.kind !== 'meme')
  return (
    <div className="line">
      {stops.map((s, i) => (
        <React.Fragment key={s.id + i}>
          <span className={`stop ${s.kind}`} title={s.name}><i />{s.name}</span>
          {i < stops.length - 1 && <span className="rail broader" title={t('上位概念（多跳推理）', 'broader concept (multi-hop)')} />}
        </React.Fragment>
      ))}
      <span className="rail" />
    </div>
  )
}

export function Routes({ paths }) {
  const { t, pname } = useLang()
  if (!paths || paths.length === 0) {
    return <p className="routenone">{t('沒有圖譜路徑，只因為文字意思相近而推薦', 'No graph path: recommended only for similar wording')}</p>
  }
  const ui = paths[0].nodes.findIndex((n) => kindOf(n) === 'usage')
  const usage = ui >= 0 ? paths[0].names[ui] : ''
  const hops = Math.max(...paths.map((p) => p.edges.filter((e) => e === 'BROADER').length))
  const label = paths.map((p) => p.nodes.map((n, i) => (['usage', 'meme'].includes(kindOf(n)) ? null : pname(p.names, p.names_en, i)))
    .filter(Boolean).join(' → ')).join('; ')
  return (
    <div className={`routes ${paths.length === 1 ? 'single' : ''}`} role="img"
      aria-label={t(`推薦路徑：${label}，連到這張圖的用法`, `Recommendation path: ${label}, to this meme's usage`)}>
      <div className="lines">{paths.map((p, i) => <Line key={i} path={p} />)}</div>
      <div className="terminal" title={usage.replace(/^用法：/, '')}>
        <span className="stop meme"><i />{t('這張圖的用法', "this meme's usage")}</span>
        {hops > 0 && <small>{t(`經過 ${hops} 次上位推理`, `${hops} broader hop${hops > 1 ? 's' : ''}`)}</small>}
        {paths.some((p) => p.flat) && <small>{t('扁平標籤，可能來自不同用法', 'flat tags, may mix different usages')}</small>}
      </div>
    </div>
  )
}

export function Sticker({ meme, big }) {
  const { t } = useLang()
  return (
    <button className={`sticker ${big ? 'big' : ''}`} onClick={() => go({ mode: 'meme', id: meme.id })}
      title={t(`看「${meme.title}」的所有用法`, `All usages of “${meme.title}”`)}>
      <img src={meme.image_url} alt={meme.title} loading="lazy" />
    </button>
  )
}

// How well the meme matched: full / partial / semantic only.
export function MatchBadge({ r, parsed }) {
  const { t, lang } = useLang()
  const m = r.match
  if (!m) return null
  // the query's concepts that this usage did not match, by name (needs the parse)
  const missed = (f) => {
    const v = r.breakdown?.facets?.[f]
    if (!parsed || !v) return ''
    const ids = parsed[`${f}_ids`] || []
    const names = (lang === 'en' && parsed.names_en ? parsed.names_en[f] : parsed.names[f]) || []
    const got = new Set((v.matched || []).map((x) => x.query_id))
    const out = ids.map((id, i) => (got.has(id) ? null : names[i] || id)).filter(Boolean)
    return out.length ? t(`「${out.join('、')}」`, ` “${out.join(', ')}”`) : ''
  }
  if (m.kind === 'semantic_only') return <span className="badge sem">{t('只靠文字意思相近', 'wording only')}</span>
  const counts = Object.entries(r.breakdown?.facets || {})
    .filter(([, v]) => v.weight > 0 && v.n_matched > 0 && v.n_matched < v.n_query)
    .map(([f, v]) => `${facetLabel(f, t)} ${v.n_matched}/${v.n_query}`)
  const reasons = m.reasons ?? m.queried.filter((f) => !m.matched.includes(f))
  const gaps = reasons.map((f) => f === 'target'
    ? t('對象不符', 'different target')
    : t(`${facetLabel(f, t)}${missed(f)}未對到`, `${facetLabel(f, t).toLowerCase()}${missed(f)} missing`))
  const label = m.kind === 'full' ? t('各面向都有對到', 'every facet matched')
    : t('部分相符：', 'partial match: ') + gaps.join(t('、', ', '))
  return <span className={`badge ${m.kind}`}>{[label, ...counts].join(' · ')}</span>
}

// "Where does the score come from?" -- formula with the real numbers.
export function Breakdown({ r, config }) {
  const { t, cname } = useLang()
  const b = r.breakdown
  if (!b) return null
  const alpha = b.graph_on ? (b.alpha ?? config?.alpha ?? 0.5) : 1
  const facets = Object.entries(b.facets || {})
  const wsum = facets.reduce((s, [, f]) => s + (f.weight || 0), 0) || 1
  const concept = (id) => cname(r._concepts?.[id]) || id
  return (
    <details className="breakdown">
      <summary>{t('分數怎麼來的？', 'Where does the score come from?')}</summary>
      <div className="formula">
        <p>
          <b>{t('總分', 'Total')} {r.score.toFixed(2)}</b> = {alpha} × {t('語意', 'semantic')} {b.semantic.toFixed(2)}
          {b.graph_on && <> + {Number((1 - alpha).toFixed(10))} × {t('圖譜', 'graph')} {b.graph.toFixed(2)}</>}
        </p>
        <div className="stack" aria-hidden="true">
          <b className="sem" style={{ flexGrow: alpha * b.semantic }} />
          {b.graph_on && <b className="graph" style={{ flexGrow: (1 - alpha) * b.graph }} />}
          <b className="rest" style={{ flexGrow: Math.max(0, 1 - r.score) }} />
        </div>
        {b.graph_on && (
          <>
            <p className="how">{t('圖譜分數 = 各面向分數依權重平均', 'Graph score = weighted mean of the facet scores')}
              {b.target_mismatch && t('，對象不符再 × ', '; target differs, × ')}{b.target_mismatch && b.target_penalty_applied}</p>
            <table>
              <thead><tr><th>{t('面向', 'Facet')}</th><th>{t('權重', 'Weight')}</th><th>{t('分數', 'Score')}</th><th>{t('怎麼對上的', 'How it matched')}</th></tr></thead>
              <tbody>
                {facets.map(([f, v]) => (
                  <tr key={f}>
                    <td><i className={`key ${f}`} />{facetLabel(f, t)}</td>
                    <td>{(v.weight / wsum).toFixed(2)}</td>
                    <td>{v.score.toFixed(2)}</td>
                    <td>
                      {(v.matched || []).length === 0 ? t('沒有對上', 'no match')
                        : v.matched.map((m) => (
                          <span key={m.query_id + m.usage_concept_id}>
                            {concept(m.query_id)}
                            {m.hops > 0 ? t(` → 往上 ${m.hops} 層到「${concept(m.usage_concept_id)}」（× ${(b.decay ** m.hops).toFixed(2)}）`,
                              ` → ${m.hops} hop${m.hops > 1 ? 's' : ''} up to “${concept(m.usage_concept_id)}” (× ${(b.decay ** m.hops).toFixed(2)})`)
                              : t('（直接相符）', ' (direct)')}
                          </span>))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </div>
    </details>
  )
}

// which tags of the matched usage fitted the query (for Facets)
function hitsOf(r, parsed) {
  const hits = new Set()
  for (const v of Object.values(r.breakdown?.facets || {})) for (const m of v.matched || []) hits.add(m.usage_concept_id)
  if (parsed?.target && r.best_usage?.target) hits.add(r.target_mismatch ? 'target-miss' : 'target')
  return hits
}

// Path drawn only when it adds something the tags do not show: broader hops (or flat tags).
const showRoutes = (r) => r.match?.hops > 0 || (r.knowledge_paths || []).some((p) => p.flat)

function Result({ r, rank, config, parsed }) {
  const { t } = useLang()
  return (
    <article className={`result ${r.match?.hops > 0 ? 'multihop' : ''}`}>
      <div className="rank" aria-label={t(`第 ${rank} 名`, `Rank ${rank}`)}>{rank}</div>
      <Sticker meme={r.meme} />
      <div className="body">
        <h3><Link to={{ mode: 'meme', id: r.meme.id }}>{r.meme.title}</Link></h3>
        <div className="verdict">
          <MatchBadge r={r} parsed={parsed} />
          <span className="score" title={t('總分 = 0.5 × 語意 + 0.5 × 圖譜', 'Total = 0.5 × semantic + 0.5 × graph')}>
            {t('分數', 'Score')} <b>{r.score.toFixed(2)}</b></span>
          {r.target_mismatch && <span className="mismatch">{t('對象和你的情境不同，已降低分數', 'Different target than yours: score lowered')}</span>}
        </div>
        {r.explanation && r.explanation_source === 'llm' && (
          <p className="reason llm">
            {r.explanation}
            <small>{t('LLM 依知識路徑寫的理由', 'Reason written by the LLM from the knowledge path')}</small>
          </p>
        )}
        <p className="usage">{t('這張圖常用在：', 'Typical use: ')}{r.best_usage.description}</p>
        <Facets usage={r.best_usage} hits={hitsOf(r, parsed)} />
        {showRoutes(r) && (
          <div className="hoproute">
            <p>{t('經由上位概念找到：', 'Found through broader concepts:')}</p>
            <Routes paths={r.knowledge_paths} />
          </div>
        )}
        <Breakdown r={r} config={config} />
      </div>
    </article>
  )
}

// concept id -> {name, name_en}, collected from the result facets so the breakdown can name them
export function withConcepts(results) {
  return results.map((r) => {
    const map = {}
    for (const f of FACETS) for (const c of r.best_usage?.[f] || []) map[c.id] = c
    for (const p of r.knowledge_paths || []) {
      p.nodes.forEach((n, i) => { if (!map[n]) map[n] = { name: p.names[i], name_en: p.names_en?.[i] } })
    }
    return { ...r, _concepts: map }
  })
}

function Understood({ data }) {
  const { t, lang } = useLang()
  const p = data.parsed
  const names = (f) => (lang === 'en' && p.names_en ? p.names_en[f] : p.names[f]) || []
  const linked = FACETS.some((f) => names(f).length)
  return (
    <div className="understood">
      <h2>{t('系統理解為', 'The system understood')}</h2>
      <div className="facets">
        {FACETS.flatMap((f) => names(f).map((n) => (
          <span key={f + n} className={`facet ${f}`}><span>{facetLabel(f, t)}</span>{n}</span>)))}
        {p.target && <span className="facet plain"><span>{t('對象', 'Target')}</span>{targetLabel(p.target, t)}</span>}
        {!linked && <span className="facet plain">{t('沒有對應到概念，只比對文字意思', 'No concept matched: wording only')}</span>}
      </div>
      <p className="how">
        {modeLabel(data.parse_mode, t)}
        {data.parse_mode === 'llm_parse' && data.llm_model && <>{t('，模型 ', ', model ')}{data.llm_model}</>}
        {data.method && <>{t('，方法 ', ', method ')}{data.method}</>}
        {data.llm_cached && t('（使用先前存下的 LLM 回覆）', ' (reused a stored LLM reply)')}
      </p>
      {data.llm_error && <p className="note">{t('LLM 暫時無法使用，已改用備援。', 'The LLM is unavailable; a fallback was used.')}（{data.llm_error}）</p>}
    </div>
  )
}

// Does this usage's intent match the query's? Shown for both columns, so the difference is visible at a glance.
function IntentCheck({ r, parsed }) {
  const { t, cname } = useLang()
  const want = new Set(parsed?.intent_ids || [])
  const has = r.best_usage?.intent || []
  if (!want.size || !has.length) return null
  const ok = has.some((c) => want.has(c.id))
  return (
    <div className="intentcheck">
      {has.map((c) => <span key={c.id} className={`facet intent ${ok ? 'hit' : 'miss'}`}><span>{t('意圖', 'Intent')}</span>{cname(c)}</span>)}
      <b className={ok ? 'ok' : 'no'}>{ok ? t('✓ 意圖相符', '✓ intent matches') : t('✗ 意圖不同', '✗ different intent')}</b>
    </div>
  )
}

// B0 (traditional RAG) and M (GraphRAG) side by side, same parse.
function CompareView({ data }) {
  const parsed = data.parsed
  const { t } = useLang()
  const cols = [['B0', t('傳統 RAG：只比對文字意思', 'Traditional RAG: wording only')],
    ['M', t('GraphRAG：知識圖譜＋文字意思', 'GraphRAG: knowledge graph + wording')]]
  return (
    <div className="compare">
      {cols.map(([m, title]) => {
        const rows = withConcepts(data.methods?.[m] || [])
        const only = new Set(data.only_in?.[m] || [])
        return (
          <section key={m} className={`col ${m}`}>
            <h3>{title}</h3>
            <ol>
              {rows.map((r, i) => (
                <li key={r.meme.id} className={only.has(r.meme.id) ? 'only' : ''}>
                  <span className="rank">{i + 1}</span>
                  <Sticker meme={r.meme} />
                  <div>
                    <b>{r.meme.title}</b>
                    <IntentCheck r={r} parsed={parsed} />
                    <p className="usage">{r.best_usage.description}</p>
                    {m === 'M' && showRoutes(r) && <Routes paths={r.knowledge_paths} />}
                    {m === 'M' && r.explanation_source === 'llm' && <p className="reason llm">{r.explanation}</p>}
                    {only.has(r.meme.id) && <span className="onlytag">{m === 'M' ? t('只有 GraphRAG 找到', 'only GraphRAG') : t('只有傳統 RAG 推薦', 'only RAG')}</span>}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        )
      })}
    </div>
  )
}

// ------------------------------------------------------------------ pages

function SearchView({ initial, view }) {
  const { t, lang } = useLang()
  const [q, setQ] = useState(initial)
  const [method, setMethod] = useState('M')
  const [explain, setExplain] = useState(true)
  const [compare, setCompare] = useState(view === 'compare')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [all, setAll] = useState(false)          // show all 8 results, not just the top 5

  async function run(text, cmp = compare) {
    if (!text.trim()) return
    setQ(text); setLoading(true); setError(''); setAll(false)
    // keep the compare view in the URL so a refresh or a shared link shows the same page
    replaceURL({ mode: 'search', q: text, ...(cmp ? { view: 'compare' } : {}) })
    const ex = explain && (cmp || method !== 'B0')
    try {
      setData(cmp
        ? { ...(await getJSON(`/api/compare?q=${encodeURIComponent(text)}&k=5&methods=B0,M&explain=${ex}&lang=${lang}`)), _compare: true }
        : await getJSON(`/api/search?q=${encodeURIComponent(text)}&method=${method}&k=8&explain=${ex}&lang=${lang}`))
    } catch (e) { setData(null); setError(e.demoMiss ? e : String(e)) } finally { setLoading(false) }
  }

  useEffect(() => { if (initial) run(initial) }, [lang]) // eslint-disable-line

  const shownCompare = data?._compare
  const results = data && !shownCompare ? withConcepts(data.results || []) : []
  return (
    <>
      <section className="hero">
        <h1>{t(<>想回一張梗圖？<br />說說發生了什麼事。</>, <>Need a meme to reply with?<br />Tell me what happened.</>)}</h1>
        <p className="lede">{t('描述聊天的情境和你想表達的意思，MemeGraph 會從知識圖譜找出適合的梗圖，並告訴你為什麼。',
          'Describe the chat situation and what you want to say. MemeGraph finds fitting memes in its knowledge graph and tells you why.')}</p>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); run(q) }}>
          <input value={q} onChange={(e) => setQ(e.target.value)} aria-label={t('描述你的聊天情境', 'Describe your chat situation')}
            placeholder={t('例如：期中考直接爆掉，想找一張圖嘲笑自己', 'e.g. I bombed my midterm and want to laugh at myself')} />
          <button disabled={loading || !q.trim()}>{loading ? t('找梗圖中…', 'Searching…') : t('找梗圖', 'Find memes')}</button>
        </form>
        <div className="examples">
          <span>{t('試試看', 'Try')}</span>
          {EXAMPLES.map(([zh, en]) => <button key={zh} type="button" onClick={() => run(zh)} title={en}>{t(zh, en)}</button>)}
        </div>
        <div className="options">
          <label className="switch">
            <input type="checkbox" checked={compare} onChange={(e) => {
              const on = e.target.checked
              setCompare(on)
              if (data) run(q, on)
              else replaceURL({ mode: 'search', ...(q ? { q } : {}), ...(on ? { view: 'compare' } : {}) })
            }} />
            <span />{t('和傳統 RAG 並排比較', 'Compare with traditional RAG')}
          </label>
          <details className="advanced">
            <summary>{t('進階選項', 'More options')}</summary>
            <label>
              {t('方法', 'Method')}
              <select value={method} onChange={(e) => setMethod(e.target.value)} disabled={compare}>
                {METHODS.map((m) => <option key={m} value={m}>{m}：{methodLabel(m, t)}</option>)}
              </select>
            </label>
            <label className="switch">
              <input type="checkbox" checked={explain} onChange={(e) => setExplain(e.target.checked)} />
              <span />{t('寫推薦理由（較慢）', 'Write reasons (slower)')}
            </label>
          </details>
        </div>
      </section>

      {error?.demoMiss ? <DemoMissNote kind={error.message} onPick={(s) => run(s)} />
        : error && <p className="error">{t('搜尋失敗：', 'Search failed: ')}{error}{t('。請確認 API 是否在執行。', '. Is the API running?')}</p>}
      {loading && <p className="thinking">{t('正在解析你的情境、沿著知識圖譜找梗圖…', 'Parsing your situation and walking the knowledge graph…')}</p>}

      {data && !loading && (
        <section className="answer">
          <Understood data={data} />
          {data.results?.length > 0 || data.methods ? (
            <Link className="graphlink" to={{ mode: 'graph', q: data.query || q }}>
              {t('在知識圖譜上看這些梗圖是怎麼找到的', 'See how these memes were found on the knowledge graph')}
            </Link>) : null}
          {shownCompare ? <CompareView data={data} />
            : results.length === 0
              ? <p className="note">{t('沒有找到梗圖。換個說法，或描述得更具體一點。', 'No memes found. Try other words or more detail.')}</p>
              : (
                <>
                  <div className="results">
                    {(all ? results : results.slice(0, 5)).map((r, i) => <Result key={r.meme.id} r={r} rank={i + 1} config={data.config} parsed={data.parsed} />)}
                  </div>
                  {!all && results.length > 5 && (
                    <button type="button" className="more" onClick={() => setAll(true)}>
                      {t(`顯示另外 ${results.length - 5} 張`, `Show ${results.length - 5} more`)}</button>)}
                </>)}
        </section>
      )}
    </>
  )
}

function MemeView({ id }) {
  const { t } = useLang()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { setData(null); getJSON(`/api/meme/${id}`).then(setData).catch((e) => setError(String(e))) }, [id])
  if (error) return <p className="error">{t('找不到這張梗圖', 'Meme not found')}（{error}）</p>
  if (!data) return <p className="thinking">{t('載入中…', 'Loading…')}</p>
  return (
    <section className="detail">
      <Sticker meme={data.meme} big />
      <div>
        <h1 className="title">{data.meme.title}</h1>
        {data.meme.meaning && <p className="lede">{data.meme.meaning}</p>}
        <h2>{t(`這張圖的 ${data.usages.length} 種用法`, `${data.usages.length} usage${data.usages.length > 1 ? 's' : ''} of this meme`)}</h2>
        {data.usages.map((u) => (
          <div key={u.id} className="usagecard">
            <p>{u.description}</p>
            <Facets usage={u} />
          </div>
        ))}
        {data.meme.source_url && <p className="source"><a href={data.meme.source_url} target="_blank" rel="noreferrer">{t('圖片來源', 'Image source')}</a></p>}
      </div>
      {data.related.length > 0 && (
        <div className="related">
          <h2>{t('共享概念的其他梗圖', 'Other memes sharing concepts')}</h2>
          <div className="stickers">
            {data.related.map((r) => (
              <figure key={r.meme.id}>
                <Sticker meme={r.meme} />
                <figcaption>{r.meme.title}<small>{t('圖譜分數', 'graph score')} {r.graph_score.toFixed(2)}</small></figcaption>
              </figure>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

function ConceptView({ id }) {
  const { t, cname } = useLang()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { setData(null); getJSON(`/api/concept/${id}`).then(setData).catch((e) => setError(String(e))) }, [id])
  if (error) return <p className="error">{t('找不到這個概念', 'Concept not found')}（{error}）</p>
  if (!data) return <p className="thinking">{t('載入中…', 'Loading…')}</p>
  const facet = TYPE_TO_FACET[data.concept.type]
  return (
    <section>
      <div className={`concepthead ${facet}`}>
        <span className="kind"><i className={`key ${facet}`} />{facetLabel(facet, t)}</span>
        <h1 className="title">{cname(data.concept)}</h1>
        {t(null, data.concept.name) && <p className="how">{data.concept.name}</p>}
        {data.concept.definition && <p className="lede">{data.concept.definition}</p>}
        {data.concept.aliases?.length > 0 && <p className="how">{t('也叫：', 'Also called: ')}{data.concept.aliases.join('、')}</p>}
        <p className="how">{t(`共 ${data.results.length} 張梗圖，包含用法標在更廣概念上、經推理找到的`,
          `${data.results.length} memes, including ones whose usage is tagged with a broader concept and found by reasoning`)}</p>
      </div>
      <div className="results">
        {data.results.map((r, i) => (
          <article key={r.meme.id} className="result">
            <div className="rank">{i + 1}</div>
            <Sticker meme={r.meme} />
            <div className="body">
              <h3><Link to={{ mode: 'meme', id: r.meme.id }}>{r.meme.title}</Link></h3>
              <p className="usage">{t('這張圖常用在：', 'Typical use: ')}{r.usage.description}</p>
              <Facets usage={r.usage} />
              <Routes paths={r.knowledge_paths} />
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}

const TABS = [
  ['search', '找梗圖', 'Find memes'],
  ['graph', '知識圖譜', 'Knowledge graph'],
  ['ontology', '本體與推理', 'Ontology & reasoning'],
  ['data', '資料', 'Dataset'],
  ['insights', '圖分析', 'Graph analysis'],
]

function Shell() {
  const { t, lang, setLang } = useLang()
  const [p, setP] = useState(params())
  useEffect(() => {
    const on = () => setP(params())
    window.addEventListener('popstate', on)
    return () => window.removeEventListener('popstate', on)
  }, [])
  useEffect(() => {   // one-screen pages size themselves from the header height
    const set = () => { const h = document.querySelector('header.top'); if (h) document.documentElement.style.setProperty('--toph', h.offsetHeight + 'px') }
    set(); window.addEventListener('resize', set)
    return () => window.removeEventListener('resize', set)
  }, [])
  const tab = TABS.some(([k]) => k === p.mode) ? p.mode : 'search'
  const wide = ['graph', 'insights', 'ontology'].includes(p.mode)
  const fit = ['insights', 'ontology'].includes(p.mode)   // one screen on a desktop, no page scroll
  return (
    <>
      <header className="top">
        <Link className="brand" to={{ mode: 'search' }}><img src="/logo.png" alt="MemeGraph" /><small>{t('梗圖知識圖譜', 'meme knowledge graph')}</small></Link>
        <nav aria-label={t('主要頁面', 'Main pages')}>
          {TABS.map(([k, zh, en]) => (
            <Link key={k} className={tab === k ? 'on' : ''} to={{ mode: k }}>{t(zh, en)}</Link>))}
        </nav>
        <div className="tools">
          <button type="button" className="langbtn" onClick={() => setLang(lang === 'en' ? 'zh' : 'en')}
            aria-label={t('切換成英文', 'Switch to Chinese')}>{lang === 'en' ? '中文' : 'EN'}</button>
          {p.demo ? <DemoTag /> : <Link className="presbtn" to={{ mode: 'ontology', demo: '1', step: '1' }}>{t('Demo 模式', 'Demo mode')}</Link>}
        </div>
      </header>
      <main className={`${wide ? 'wide' : ''}${fit ? ' fit' : ''}${p.demo ? ' indemo' : ''}`}>
        {p.mode === 'graph' ? <GraphView key={p.q + lang} initial={p.q} />
          : p.mode === 'ontology' ? <OntologyView tab={p.tab} />
          : p.mode === 'data' ? <DataView />
          : p.mode === 'insights' ? <InsightsView highlight={p.focus} />
          : p.mode === 'meme' && p.id ? <MemeView id={p.id} />
          : p.mode === 'situation' && p.id ? <ConceptView id={p.id} />
            : <SearchView key={p.q + p.view} initial={p.q} view={p.view} />}
      </main>
      {p.demo && <DemoBar step={p.step} />}
    </>
  )
}

export default function App() {
  return <LangProvider><Shell /></LangProvider>
}
