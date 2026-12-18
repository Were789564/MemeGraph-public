import React, { useEffect, useRef, useState } from 'react'
import cytoscape from 'cytoscape'
import { go, getJSON, kindOf, replaceURL } from './nav.js'
import { useLang } from './i18n.jsx'
import HierarchyTree from './HierarchyTree.jsx'

// Knowledge-graph page, four views on one cytoscape canvas (except the tree):
//   concepts = the 92 concepts only, sized by how many memes use them; click one to unfold its memes
//   tree     = the situation hierarchy (BROADER) as an indented tree
//   all      = every meme, usage and concept
//   path     = the recommendation paths of one query, laid out left to right

const CONCEPT = ['Situation', 'Intent', 'Emotion']
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim()
const COLOR = {}
function readColors() {
  Object.assign(COLOR, { Situation: css('--sit'), Intent: css('--int'), Emotion: css('--emo'), Usage: css('--usage'),
    Meme: css('--sticker'), ink: css('--ink'), fog: css('--fog'), paper: css('--paper'), muted: css('--muted'), line: css('--line') })
}
readColors()

const edgeColor = (e) => {
  const t = [e.source().data('type'), e.target().data('type')].find((x) => CONCEPT.includes(x))
  return t ? COLOR[t] : COLOR.muted
}

const STYLE = (broaderLabel) => [
  { selector: 'node', style: {
    label: 'data(short)', 'font-size': 10, color: COLOR.muted, 'font-family': 'Noto Sans TC, sans-serif', 'text-valign': 'bottom', 'text-margin-y': 3,
    'background-color': (n) => COLOR[n.data('type')] || COLOR.muted, width: 18, height: 18,
    'text-wrap': 'ellipsis', 'text-max-width': 90 } },
  { selector: 'node[type="Meme"]', style: {
    shape: 'round-rectangle', width: 46, height: 46, 'background-image': 'data(image_url)',
    'background-fit': 'cover', 'border-width': 3, 'border-color': COLOR.Meme } },
  { selector: 'node[type="Usage"]', style: { width: 9, height: 9, label: '' } },
  { selector: 'node[type="Situation"]', style: { shape: 'ellipse', width: 22, height: 22, 'font-size': 11 } },
  { selector: 'node[type="Intent"]', style: { shape: 'diamond', width: 20, height: 20 } },
  { selector: 'node[type="Emotion"]', style: { shape: 'triangle', width: 16, height: 16 } },
  { selector: 'edge', style: {
    width: 1, 'line-color': COLOR.line, 'curve-style': 'bezier',
    'target-arrow-shape': 'triangle', 'target-arrow-color': COLOR.line, 'arrow-scale': 0.6 } },
  { selector: 'edge[type="BROADER"]', style: {
    width: 4, 'line-color': COLOR.Situation, 'target-arrow-color': COLOR.Situation, label: broaderLabel,
    'font-size': 9, color: COLOR.muted, 'text-rotation': 'autorotate' } },
  { selector: 'edge[status="pending"]', style: { 'line-style': 'dashed' } },
  { selector: '.faded', style: { opacity: 0.1 } },
  { selector: 'node.hit', style: { 'border-width': 4, 'border-color': COLOR.Meme, opacity: 1, 'z-index': 10, color: COLOR.ink, 'font-size': 12 } },
  { selector: 'node.hit[type="Usage"]', style: { width: 14, height: 14, 'background-color': COLOR.Meme } },
  { selector: 'node.query', style: { 'border-width': 6, 'border-color': COLOR.ink } },
  { selector: 'edge.hit', style: { width: 5, 'line-color': COLOR.Meme, 'target-arrow-color': COLOR.Meme, opacity: 1 } },
  { selector: 'node:selected', style: { 'border-width': 5, 'border-color': COLOR.ink } },
  { selector: '.hidden, .filtered', style: { display: 'none' } },
  // concept map: size = number of memes, ring in the surface colour so overlaps stay legible
  { selector: 'node.cmap', style: { width: 'data(size)', height: 'data(size)', 'border-width': 2, 'border-color': COLOR.paper,
    'font-size': 13, color: COLOR.ink, 'text-max-width': 120, label: 'data(clabel)', 'text-wrap': 'wrap' } },
  { selector: 'node.cmap.hovered, node.cmap.expanded', style: { label: 'data(short)', 'z-index': 30, 'font-weight': 700,
    'text-background-color': COLOR.paper, 'text-background-opacity': 0.9, 'text-background-padding': 2 } },
  { selector: 'edge.cooc', style: { width: 'data(w)', 'line-color': COLOR.line, 'target-arrow-shape': 'none', 'curve-style': 'haystack', opacity: 0.55 } },
  { selector: 'edge.cmap[type="BROADER"]', style: { width: 3, 'font-size': 0 } },
  { selector: 'node.expanded', style: { 'border-width': 4, 'border-color': COLOR.ink } },
  { selector: 'node.unfold', style: { width: 54, height: 54, label: 'data(short)', 'font-size': 11, color: COLOR.ink } },
  { selector: 'edge.unfold', style: { width: 2, 'line-color': COLOR.Meme, 'target-arrow-shape': 'none', opacity: 0.9 } },
  // hover: the node and its neighbours stay, the rest steps back
  { selector: '.hoverdim', style: { opacity: 0.12 } },
  { selector: 'node.hovered', style: { 'border-width': 4, 'border-color': COLOR.ink, 'z-index': 20 } },
  // path view
  { selector: 'node.focus', style: { 'font-size': 24, color: COLOR.ink, 'text-max-width': 180, 'text-margin-y': 8, 'text-wrap': 'wrap' } },
  { selector: 'node.focus[type="Meme"]', style: { width: 110, height: 110, 'border-width': 5,
    label: 'data(ranked)', 'text-valign': 'bottom', 'text-halign': 'center', 'text-margin-y': 8,
    'text-max-width': 200, 'text-wrap': 'wrap', 'font-size': 22, 'font-weight': 700 } },
  { selector: 'node.focus[type="Usage"]', style: { width: 22, height: 22, 'background-color': COLOR.Usage, 'border-width': 0, label: 'data(ulabel)', 'font-size': 19, color: COLOR.muted } },
  { selector: 'node.focus[type="Situation"]', style: { width: 40, height: 40 } },
  { selector: 'node.focus[type="Intent"]', style: { width: 42, height: 42 } },
  { selector: 'node.focus[type="Emotion"]', style: { width: 36, height: 36 } },
  { selector: 'node.focus.query', style: { 'border-width': 4, 'border-color': COLOR.ink } },
  { selector: 'node[type="You"]', style: { shape: 'round-rectangle', width: 180, height: 110, 'background-color': COLOR.ink,
    label: 'data(label)', color: COLOR.fog, 'text-valign': 'center', 'text-wrap': 'wrap', 'text-max-width': 160,
    'font-size': 21, 'text-margin-y': 0 } },
  { selector: 'node[type="Head"]', style: { shape: 'rectangle', width: 1, height: 1, 'background-opacity': 0,
    label: 'data(label)', 'font-size': 21, 'font-weight': 700, color: COLOR.muted, 'text-valign': 'center',
    'text-wrap': 'wrap', 'text-max-width': 190, events: 'no' } },
  { selector: 'edge.focus', style: { width: 4, 'line-color': edgeColor, 'target-arrow-color': edgeColor, opacity: 0.75,
    'curve-style': 'bezier', 'target-arrow-shape': 'none' } },
  { selector: 'edge.focus[type="BROADER"]', style: { width: 7, 'target-arrow-shape': 'triangle', 'arrow-scale': 1.3,
    label: broaderLabel, 'font-size': 18, color: COLOR.ink, 'text-background-color': COLOR.paper, 'text-background-opacity': 1,
    'text-background-padding': 2, 'line-color': COLOR.Situation, 'target-arrow-color': COLOR.Situation, opacity: 1 } },
  { selector: 'edge.you', style: { width: 2, 'line-color': COLOR.ink, 'target-arrow-color': COLOR.ink, 'line-style': 'solid', opacity: 0.6 } },
  { selector: 'edge.semantic', style: { 'line-style': 'dashed', label: 'data(label)', 'font-size': 11, color: COLOR.muted,
    'text-background-color': COLOR.paper, 'text-background-opacity': 0.8 } },
  { selector: '.dim', style: { opacity: 0.12 } },
]

// cytoscape only wraps at spaces, so Chinese labels get explicit line breaks
const breakCJK = (t, n) => (/[㐀-鿿]/.test(t) ? (t.match(new RegExp(`.{1,${n}}`, 'gu')) || []).join('\n') : t)

export default function GraphView({ initial = '' }) {
  const { t, lang, cname } = useLang()
  const box = useRef(null)
  const cy = useRef(null)
  const [ready, setReady] = useState(false)
  const [info, setInfo] = useState(null)
  const [q, setQ] = useState(initial)
  const [res, setRes] = useState(null)
  const [error, setError] = useState('')
  const [stats, setStats] = useState(null)
  const [view, setView] = useState(initial ? 'path' : 'concepts')
  const [sel, setSel] = useState(null)               // meme whose paths are emphasised (path view)
  const [expanded, setExpanded] = useState([])       // concepts unfolded to their memes (concept map)
  const [hide, setHide] = useState({})               // type -> hidden by the filter
  const full = useRef({})                            // node positions, whole-graph layout
  const cpos = useRef(null)                          // node positions, concept-map layout
  const derived = useRef({ memesOf: {}, cooc: [] })

  const label = (n) => (lang === 'en' && n.label_en ? n.label_en : n.label)

  useEffect(() => {
    let alive = true
    getJSON('/api/graph').then((g) => {
      if (!alive) return
      const count = {}
      g.nodes.forEach((n) => { count[n.type] = (count[n.type] || 0) + 1 })
      setStats({ count, edges: g.edges.length })
      // concept -> memes (through usages), and concept pairs that share a usage
      const memeOfUsage = {}, conceptsOfUsage = {}
      g.edges.forEach((e) => {
        if (e.type === 'HAS_USAGE') memeOfUsage[e.target] = e.source
        else if (e.type !== 'BROADER') (conceptsOfUsage[e.source] = conceptsOfUsage[e.source] || []).push(e.target)
      })
      const memesOf = {}, pair = {}
      Object.entries(conceptsOfUsage).forEach(([u, cs]) => {
        cs.forEach((c) => { (memesOf[c] = memesOf[c] || new Set()).add(memeOfUsage[u]) })
        cs.forEach((a, i) => cs.slice(i + 1).forEach((b) => { const k = [a, b].sort().join('|'); pair[k] = (pair[k] || 0) + 1 }))
      })
      derived.current = { memesOf, cooc: Object.entries(pair).map(([k, w]) => ({ a: k.split('|')[0], b: k.split('|')[1], w })) }
      cy.current = cytoscape({
        container: box.current, style: (readColors(), STYLE(lang === 'en' ? 'broader' : '上位')), wheelSensitivity: 0.3,
        elements: [
          ...g.nodes.map((n) => ({ data: { ...n, short: label(n), memes: memesOf[n.id]?.size || 0,
            size: 16 + 7 * Math.sqrt(memesOf[n.id]?.size || 0) } })),
          ...g.edges.map((e, i) => ({ data: { id: 'e' + i, ...e } })),
        ],
        layout: { name: 'cose', animate: false, nodeRepulsion: 9000, idealEdgeLength: 60, randomize: true },
      })
      cy.current.nodes().forEach((n) => { full.current[n.id()] = { ...n.position() } })
      cy.current.on('tap', 'node', (ev) => {
        const n = ev.target, ty = n.data('type')
        if (ty === 'Head' || ty === 'You') return
        setInfo(n.data())
        if (ty === 'Meme' && n.hasClass('focus')) setSel((s) => (s === n.id() ? null : n.id()))
        if (n.hasClass('cmap')) setExpanded((xs) => (xs.includes(n.id()) ? xs.filter((x) => x !== n.id()) : [...xs, n.id()]))
      })
      cy.current.on('tap', (ev) => { if (ev.target === cy.current) setInfo(null) })
      cy.current.on('mouseover', 'node', (ev) => {
        const n = ev.target
        if (['Head', 'You'].includes(n.data('type'))) return
        const keep = n.closedNeighborhood()
        cy.current.elements(':visible').not(keep).addClass('hoverdim')
        n.addClass('hovered')
      })
      cy.current.on('mouseout', 'node', () => cy.current.elements().removeClass('hoverdim hovered'))
      setReady(true)
      if (initial) search(initial)
    }).catch((e) => setError(String(e)))
    return () => { alive = false; cy.current && cy.current.destroy() }
  }, []) // eslint-disable-line

  useEffect(() => { if (ready && view !== 'tree') draw() }, [ready, res, view, sel, expanded, hide]) // eslint-disable-line

  function restoreFull() {
    const g = cy.current
    g.remove('[type="You"], [type="Head"], edge.synthetic')
    g.elements().removeClass('faded hit query hidden focus dim cmap expanded unfold hoverdim hovered filtered')
    g.nodes().forEach((n) => { const p = full.current[n.id()]; if (p) n.position(p); n.data('short', label(n.data())) })
  }

  function clear() {
    if (!cy.current) return
    setRes(null); setSel(null); setInfo(null); setExpanded([]); setQ('')
    setView('concepts')
    replaceURL({ mode: 'graph' })
  }

  async function search(text) {
    setError(''); setSel(null)
    try {
      const d = await getJSON(`/api/search?q=${encodeURIComponent(text)}&method=M&k=5&lang=${lang}`)
      setRes({ ...d, query: text }); setView('path')
      replaceURL({ mode: 'graph', q: text })
    } catch (err) { setError(String(err)) }
  }

  function run(e) {
    e.preventDefault()
    if (q.trim() && cy.current) search(q)
  }

  function draw() {
    const g = cy.current
    g.resize()
    restoreFull()
    if (view === 'concepts') conceptMap(g)
    else if (res) {
      markHits(g, res)
      if (view === 'all') g.animate({ fit: { eles: g.elements('.hit'), padding: 60 } }, { duration: 400 })
      else layoutPaths(g, res)
    } else g.fit(undefined, 30)
    Object.entries(hide).forEach(([ty, off]) => { if (off) g.nodes(`[type="${ty}"]`).addClass('filtered') })
  }

  function queryIdsOf(d) {
    return [...(d.parsed.situation_ids || []), ...(d.parsed.intent_ids || []), ...(d.parsed.emotion_ids || [])]
  }

  function markHits(g, d) {
    const ids = new Set(queryIdsOf(d))
    d.results.forEach((x) => {
      ids.add(x.meme.id); ids.add(x.best_usage.id)
      x.knowledge_paths.forEach((p) => p.nodes.forEach((n) => ids.add(n)))
    })
    g.elements().addClass('faded')
    ids.forEach((id) => g.getElementById(id).removeClass('faded').addClass('hit'))
    queryIdsOf(d).forEach((c) => g.getElementById(c).addClass('query'))
    d.results.forEach((x) => x.knowledge_paths.forEach((p) => {
      for (let i = 0; i + 1 < p.nodes.length; i++) {
        const [a, b] = [p.nodes[i], p.nodes[i + 1]]
        g.edges().filter((ed) => (ed.data('source') === a && ed.data('target') === b) ||
          (ed.data('source') === b && ed.data('target') === a)).removeClass('faded').addClass('hit')
      }
    }))
  }

  // Concept map: concepts only; edges = shared usages (grey, width = how often) and BROADER (blue).
  function conceptMap(g) {
    g.elements().addClass('hidden')
    const concepts = g.nodes().filter((n) => CONCEPT.includes(n.data('type')))
    concepts.removeClass('hidden').addClass('cmap')
    // only concepts used by 3+ memes are labelled up front; the rest show on hover
    concepts.forEach((n) => {
      const l = breakCJK(label(n.data()), 6)
      n.data('short', l).data('clabel', n.data('memes') >= 3 ? l : '')
    })
    g.edges('[type="BROADER"]').removeClass('hidden').addClass('cmap')
    g.add(derived.current.cooc.map(({ a, b, w }) => ({ group: 'edges', classes: 'synthetic cooc',
      data: { id: `__c${a}${b}`, source: a, target: b, w: Math.min(1 + w, 6) } })))
    const eles = concepts.union(g.edges('.cmap, .cooc'))
    if (!cpos.current) {
      eles.layout({ name: 'cose', animate: false, randomize: true, nodeRepulsion: 60000, idealEdgeLength: 140, gravity: 0.25, numIter: 2500,
        edgeElasticity: (e) => (e.hasClass('cooc') ? 60 : 120), nodeDimensionsIncludeLabels: true }).run()
      cpos.current = {}
      concepts.forEach((n) => { cpos.current[n.id()] = { ...n.position() } })
    } else concepts.forEach((n) => n.position(cpos.current[n.id()]))
    // unfold memes around each expanded concept
    expanded.forEach((cid) => {
      const c = g.getElementById(cid)
      if (!c.length) return
      c.addClass('expanded')
      const memes = [...(derived.current.memesOf[cid] || [])]
      const r = 70 + memes.length * 6
      memes.forEach((mid, i) => {
        const m = g.getElementById(mid)
        if (m.hasClass('unfold')) return
        const a = (2 * Math.PI * i) / memes.length
        m.removeClass('hidden').addClass('unfold').data('short', breakCJK(m.data('label'), 6))
          .position({ x: c.position('x') + r * Math.cos(a), y: c.position('y') + r * Math.sin(a) })
      })
      g.add(memes.map((mid) => ({ group: 'edges', classes: 'synthetic unfold', data: { id: `__u${cid}${mid}`, source: cid, target: mid } })))
    })
    if (expanded.length) g.animate({ fit: { eles: g.nodes('.expanded, .unfold'), padding: 80 } }, { duration: 300 })
    else g.fit(eles, 30)
  }

  // Path view: hide everything else and place the used nodes in columns.
  function layoutPaths(g, d) {
    const queryIds = queryIdsOf(d)
    g.elements().not('.hit').addClass('hidden')
    g.elements('.hit').removeClass('faded').addClass('focus')
    g.nodes('.focus').forEach((nd) => { if (CONCEPT.includes(nd.data('type'))) nd.data('short', breakCJK(label(nd.data()), 7)) })
    g.nodes('[type="Usage"]').data('ulabel', t('用法', 'usage'))
    const depth = {}
    queryIds.forEach((c) => { depth[c] = 0 })
    d.results.forEach((x) => x.knowledge_paths.forEach((p) => p.nodes.forEach((n, i) => {
      if (['situation', 'intent', 'emotion'].includes(kindOf(n))) depth[n] = Math.min(depth[n] ?? 9, i)
    })))
    const maxD = Math.max(0, ...Object.values(depth))
    const usageCol = 2 + maxD, memeCol = 3 + maxD
    const X = (c) => c * 215
    const ROW = 175
    const n = d.results.length
    d.results.forEach((x, i) => {
      g.getElementById(x.meme.id).position({ x: X(memeCol), y: i * ROW }).data('ranked', breakCJK(`${i + 1}. ${[...x.meme.title].length > 15 ? [...x.meme.title].slice(0, 14).join("") + "…" : x.meme.title}`, 10))
      g.getElementById(x.best_usage.id).position({ x: X(usageCol), y: i * ROW })
      x.knowledge_paths.forEach((p) => p.nodes.forEach((id) => {
        if (kindOf(id) === 'usage') g.getElementById(id).position({ x: X(usageCol), y: i * ROW })
      }))
    })
    const avgRow = {}
    d.results.forEach((x, i) => x.knowledge_paths.forEach((p) => p.nodes.forEach((id) => {
      if (id in depth) (avgRow[id] = avgRow[id] || []).push(i)
    })))
    const byCol = {}
    Object.keys(depth).forEach((id) => { (byCol[depth[id]] = byCol[depth[id]] || []).push(id) })
    Object.entries(byCol).forEach(([c, list]) => {
      const mean = (id) => (avgRow[id] ? avgRow[id].reduce((a, b) => a + b, 0) / avgRow[id].length : 99)
      list.sort((a, b) => mean(a) - mean(b))
      const span = Math.max(n - 1, 0) * ROW
      list.forEach((id, j) => g.getElementById(id).position({
        x: X(Number(c) + 1), y: list.length === 1 ? span / 2 : (j * span) / (list.length - 1) }))
    })
    const mid = (Math.max(n - 1, 0) * ROW) / 2
    const heads = [0, 1, ...Array.from({ length: maxD }, (_, k) => k + 2), usageCol, memeCol]
    const headLabel = (c) => c === 0 ? t('你的情境', 'Your situation') : c === 1 ? t('系統對應的概念', 'Matched concepts')
      : c === usageCol ? t('梗圖的用法', 'Meme usages') : c === memeCol ? t('推薦的梗圖', 'Recommended memes')
        : c === 2 ? t('上位概念（推理）', 'Broader (reasoning)') : t('更上位', 'Even broader')
    g.add([
      { group: 'nodes', data: { id: '__you', type: 'You', label: breakCJK(`「${d.query}」`, 7) }, position: { x: X(0), y: mid } },
      ...heads.map((c) => ({ group: 'nodes', data: { id: '__h' + c, type: 'Head', label: headLabel(c) },
        position: { x: X(c), y: -ROW * 0.8 } })),
      ...queryIds.map((c) => ({ group: 'edges', classes: 'synthetic you', data: { id: '__y' + c, source: '__you', target: c } })),
      ...d.results.filter((x) => x.knowledge_paths.length === 0).map((x) => ({ group: 'edges', classes: 'synthetic semantic',
        data: { id: '__s' + x.meme.id, source: '__you', target: x.best_usage.id, label: t('只靠文字意思相近', 'wording only') } })),
    ])
    g.edges('.hit').addClass('focus')
    if (sel) {
      const x = d.results.find((r) => r.meme.id === sel)
      if (x) {
        const keep = new Set(['__you', x.meme.id, x.best_usage.id, ...x.knowledge_paths.flatMap((p) => p.nodes)])
        g.nodes('.focus, [type="You"]').forEach((nd) => { if (!keep.has(nd.id())) nd.addClass('dim') })
        g.edges('.focus, .synthetic').forEach((ed) => {
          if (!(keep.has(ed.source().id()) && keep.has(ed.target().id()))) ed.addClass('dim')
        })
      }
    }
    g.fit(g.elements(':visible'), 40)
  }

  const VIEWS = [
    ['concepts', t('概念地圖', 'Concept map')],
    ['tree', t('情境階層', 'Situation hierarchy')],
    ['all', t('完整圖', 'Whole graph')],
    ['path', t('推薦路徑', 'Recommendation paths')],
  ]
  const HINT = {
    concepts: t('只畫 92 個概念：越大代表越多梗圖用到它（3 張以上才顯示名稱）；灰線粗細＝兩個概念一起出現在同一種用法的次數，藍線＝上位關係。點一個概念，展開用到它的梗圖；滑過節點會只亮它的鄰居。',
      'Only the 92 concepts: bigger = used by more memes (named when 3+); grey line width = how often two concepts share a usage; blue = broader. Click a concept to unfold its memes; hover to light up its neighbours.'),
    tree: t('情境之間的上位關係（具體 → 廣義）。數字是直接標這個情境的梗圖數，括號是連同下位情境的總數，也就是多跳推理能找到的範圍。',
      'Broader relations between situations (specific → general). The number is memes tagged directly; in brackets, the total including narrower situations — what multi-hop reasoning can reach.'),
    all: res ? t('黃色是這次推薦用到的節點和關係，其餘變淡。', 'Yellow = nodes and links used by this recommendation; the rest fades.')
      : t('全部梗圖、用法和概念。拖曳可移動，滾輪可縮放。', 'Every meme, usage and concept. Drag to move, scroll to zoom.'),
    path: t('由左往右看：你的情境先對應到概念，必要時往上推到更廣的概念（藍色粗線），再連到梗圖的用法，最後推薦這張圖。點一張梗圖或右邊的名次，可以只看那一張的路徑。',
      'Read left to right: your situation maps to concepts, climbs to broader concepts when needed (thick blue), reaches a usage, then the meme. Click a meme or a rank on the right to see only its paths.'),
  }
  const TYPES = [['Situation', t('情境', 'Situation')], ['Intent', t('意圖', 'Intent')], ['Emotion', t('情緒', 'Emotion')],
    ['Usage', t('用法', 'Usage')], ['Meme', t('梗圖', 'Meme')]]
  const shownTypes = view === 'concepts' ? TYPES.filter(([ty]) => ty !== 'Usage') : TYPES
  const parsedNames = res && ['situation', 'intent', 'emotion']
    .map((f) => ((lang === 'en' && res.parsed.names_en ? res.parsed.names_en[f] : res.parsed.names[f]) || []).join(', ')).filter(Boolean).join(' + ')

  return (
    <div className="graphpage">
      <form className="composer" onSubmit={run}>
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label={t('輸入情境，在圖上標出推薦路徑', 'Type a situation to trace its recommendation paths')}
          placeholder={t('輸入情境，在圖上標出推薦路徑，例如：期中考爆掉想自嘲', 'Type a situation to trace its paths, e.g. I bombed my midterm')} />
        <button>{t('找出推薦路徑', 'Trace paths')}</button>
        <button type="button" className="ghost" onClick={clear}>{t('重設', 'Reset')}</button>
      </form>
      <div className="viewtabs" role="tablist" aria-label={t('顯示方式', 'View')}>
        {VIEWS.map(([k, l]) => (
          <button key={k} role="tab" aria-selected={view === k} className={view === k ? 'on' : ''}
            disabled={k === 'path' && !res} title={k === 'path' && !res ? t('先輸入一個情境', 'Type a situation first') : undefined}
            onClick={() => setView(k)}>{l}</button>))}
        <span className="hint">{HINT[view]}</span>
      </div>
      {error && <p className="error">{error}</p>}
      {view !== 'tree' && (
        <div className="legend">
          {shownTypes.map(([ty, l]) => (
            <label key={ty} className={`filter ${hide[ty] ? 'off' : ''}`}>
              <input type="checkbox" checked={!hide[ty]} onChange={() => setHide((h) => ({ ...h, [ty]: !h[ty] }))} />
              <i className={`shape ${ty}`} />{l}{stats ? ` ${stats.count[ty] || 0}` : ''}
            </label>))}
          <span><i className="line" />{t('上位關係（具體 → 廣義）', 'Broader (specific → general)')}</span>
          {view === 'concepts' && <span><i className="line grey" />{t('一起出現在同一種用法', 'share a usage')}</span>}
          {view === 'all' && <span>{t('虛線：尚未審核', 'Dashed: not yet reviewed')}</span>}
          {stats && view === 'all' && <span>{t(`關係 ${stats.edges} 條`, `${stats.edges} edges`)}</span>}
        </div>
      )}
      <div className="graphwrap">
        <div ref={box} className={`cy ${view === 'tree' ? 'off' : ''}`} />
        {view === 'tree' && <div className="treebox"><HierarchyTree /></div>}
        <aside className="side">
          {res && view !== 'concepts' && view !== 'tree' && (
            <div>
              <h4>{t('系統理解為', 'Understood as')}</h4>
              <p>{parsedNames || t('未連結到概念', 'no concept linked')}</p>
              <h4>{t('前 5 名（點一下只看它的路徑）', 'Top 5 (click to isolate its paths)')}</h4>
              <ol className="picks">
                {res.results.map((x) => (
                  <li key={x.meme.id} className={sel === x.meme.id ? 'on' : ''}>
                    <button type="button" onClick={() => { setView('path'); setSel(sel === x.meme.id ? null : x.meme.id) }}>
                      <b>{x.meme.title}</b> <small>{t('總分', 'score')} {x.score.toFixed(2)}</small></button>
                    {x.knowledge_paths.map((p, i) => (
                      <div key={i} className="path">{p.nodes.map((nid, k) => (['usage', 'meme'].includes(kindOf(nid)) ? null
                        : (lang === 'en' && p.names_en?.[k]) || p.names[k])).filter(Boolean).join(' → ')}</div>))}
                    {x.knowledge_paths.length === 0 && <div className="path">{t('只因文字意思相近（沒有圖譜路徑）', 'wording only (no graph path)')}</div>}
                    <a className="open" href={`?mode=meme&id=${x.meme.id}`}
                      onClick={(e) => { e.preventDefault(); go({ mode: 'meme', id: x.meme.id }) }}>{t('看這張梗圖', 'Open this meme')}</a>
                  </li>))}
              </ol>
            </div>
          )}
          {info && view !== 'tree' && (
            <div className="nodeinfo">
              <h4>{({ Meme: t('梗圖', 'Meme'), Usage: t('用法', 'Usage'), Situation: t('情境', 'Situation'), Intent: t('意圖', 'Intent'), Emotion: t('情緒', 'Emotion') })[info.type]}：{cname({ name: info.label, name_en: info.label_en })}</h4>
              {lang === 'en' && info.label_en && <p className="hint">{info.label}</p>}
              {info.image_url && <div className="sticker"><img src={info.image_url} alt={info.label} /></div>}
              {info.definition && <p>{info.definition}</p>}
              {CONCEPT.includes(info.type) && <p className="hint">{t(`${info.memes} 張梗圖直接用到`, `${info.memes} memes use it directly`)}</p>}
              {info.status && <p className="hint">{t('審核狀態：', 'Review status: ')}{info.status}</p>}
              <p className="hint">{info.id}</p>
              {info.type === 'Meme' && <a className="open" href={`?mode=meme&id=${info.id}`}
                onClick={(e) => { e.preventDefault(); go({ mode: 'meme', id: info.id }) }}>{t('看這張圖的所有用法', 'All usages of this meme')}</a>}
              {CONCEPT.includes(info.type) && <a className="open" href={`?mode=situation&id=${info.id}`}
                onClick={(e) => { e.preventDefault(); go({ mode: 'situation', id: info.id }) }}>{t('看這個概念的所有梗圖', 'All memes for this concept')}</a>}
            </div>
          )}
          {view === 'concepts' && expanded.length > 0 && (
            <button type="button" className="chip" onClick={() => setExpanded([])}>{t('收起所有展開的梗圖', 'Fold all memes back')}</button>)}
          {!res && !info && view !== 'tree' && <p className="hint">{t('點一個概念展開它的梗圖，或在上面輸入一個情境，只看這次推薦用到的路徑。',
            'Click a concept to unfold its memes, or type a situation above to see only the paths of that recommendation.')}</p>}
          {view === 'tree' && <p className="hint">{t('點概念名稱可以看它的所有梗圖，包含經推理找到的。', 'Click a concept for all its memes, including those found by reasoning.')}</p>}
        </aside>
      </div>
    </div>
  )
}
