// Tiny URL router shared by the pages (URL modes are also used for deep links in the slides/video).
//   ?mode=search[&q=...][&view=compare]  ?mode=meme&id=M001  ?mode=situation&id=S003  ?mode=graph[&q=...]
//   ?mode=ontology[&tab=design|schema]  ?mode=data  ?mode=insights[&focus=...]
//   &demo=1[&step=1..7]  demo mode: the same pages, with search answers recorded beforehand (see demo.jsx)
//   &lang=en|zh          language (i18n.jsx)

export function params() {
  const p = new URLSearchParams(window.location.search)
  const get = (k) => p.get(k) || ''
  // view = compare | '' (search page), focus = insight to highlight (graph analysis page)
  return { mode: get('mode') || 'search', id: get('id'), q: get('q'), view: get('view'), focus: get('focus'), tab: get('tab'),
    demo: get('demo') === '1', step: get('step') }
}

export const isDemo = () => params().demo

// '?query', keeping demo mode and its step so every page, reload and shared link stays in demo mode
export function href(query) {
  const p = params()
  const keep = p.demo && !('demo' in query) ? { demo: '1', ...(p.step ? { step: p.step } : {}) } : {}
  return '?' + new URLSearchParams({ ...query, ...keep }).toString()
}

export function go(query) {
  window.history.pushState(null, '', href(query))
  window.dispatchEvent(new PopStateEvent('popstate'))
  window.scrollTo({ top: 0 })
}

export function replaceURL(query) {
  window.history.replaceState(null, '', href(query))
}

// ------------------------------------------------------------------ demo data
// In demo mode the two requests that call the LLM (/api/search, /api/compare) are answered from
// /demo/snapshot.json, recorded from the real system by scripts/build_demo_snapshot.py. Only the recorded
// sentences have answers; anything else throws DemoMiss. Every other request goes to the API as usual.

let demoFile = null
export function demoData() {
  demoFile ||= fetch('/demo/snapshot.json').then((r) => {
    if (!r.ok) throw new Error('demo data missing: run python scripts/build_demo_snapshot.py')
    return r.json()
  })
  demoFile.catch(() => { demoFile = null })
  return demoFile
}

export class DemoMiss extends Error {
  constructor(what) { super(what); this.demoMiss = true }
}

async function demoAnswer(url) {
  const u = new URL(url, window.location.origin)
  if (u.pathname !== '/api/search' && u.pathname !== '/api/compare') return null
  const snap = await demoData()
  const q = (u.searchParams.get('q') || '').trim()
  const lang = u.searchParams.get('lang') === 'en' ? 'en' : 'zh'
  const k = Number(u.searchParams.get('k')) || 8
  const entry = snap.queries.find((e) => e.q === q)
  if (!entry) throw new DemoMiss('sentence')
  const clone = (x) => JSON.parse(JSON.stringify(x))
  if (u.pathname === '/api/compare') {
    const c = clone(entry.compare[lang])
    for (const m of Object.keys(c.methods)) c.methods[m] = c.methods[m].slice(0, k)
    return c
  }
  if ((u.searchParams.get('method') || 'M') !== 'M') throw new DemoMiss('method')
  const s = clone(entry.search[lang])
  s.results = s.results.slice(0, k)
  return s
}

export async function getJSON(url) {
  if (isDemo()) {
    const recorded = await demoAnswer(url)
    if (recorded) return recorded
  }
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`)
  return r.json()
}

// node id -> kind, used for colours everywhere (S/I/E concepts, U usage, M meme)
export function kindOf(id) {
  return { S: 'situation', I: 'intent', E: 'emotion', U: 'usage', M: 'meme' }[String(id)[0]] || 'usage'
}

export const FACET_LABEL = { situation: '情境', intent: '意圖', emotion: '情緒' }
export const TYPE_TO_FACET = { Situation: 'situation', Intent: 'intent', Emotion: 'emotion' }
