import cytoscape from 'cytoscape'

// The Louvain community graph, shared by the graph-analysis page and presentation mode.
// Each community is its own island (largest first, in rows), nodes on a sunflower spiral inside it,
// so the clusters are visible at a glance and the edges between islands are the bridges.

const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim()

// ml = { communities, node_community }, g = { nodes, edges } (the meme-usage-concept graph Louvain ran on)
export function drawCommunities(container, ml, g, lang, { cols = 4, headSize = 18 } = {}) {
  const keep = new Set(Object.keys(ml.node_community))
  const C = { Situation: css('--sit'), Intent: css('--int'), Emotion: css('--emo'), Meme: css('--sticker') }
  const edges = g.edges.filter((e) => keep.has(e.source) && keep.has(e.target))
    .map((e, i) => ({ data: { id: 'e' + i, source: e.source, target: e.target, type: e.type } }))
  const members = {}
  Object.entries(ml.node_community).forEach(([id, c]) => { (members[c] = members[c] || []).push(id) })
  const order = [...ml.communities].sort((a, b) => b.size - a.size)
  const centre = {}
  const GAP = 70
  let x = 0, y = 0, rowH = 0
  order.forEach((c, i) => {
    const r = 14 * Math.sqrt(c.size) + 10
    if (i % cols === 0 && i) { x = 0; y += rowH + GAP + 40; rowH = 0 }
    centre[c.id] = { x: x + r, y: y + r, r }
    x += 2 * r + GAP; rowH = Math.max(rowH, 2 * r)
  })
  const rank = {}
  Object.values(members).forEach((ids) => {
    // concepts in the middle, then memes, then usages
    const w = (id) => ({ I: 0, S: 1, E: 1, M: 2, U: 3 }[id[0]] ?? 4)
    ids.sort((a, b) => w(a) - w(b) || a.localeCompare(b)).forEach((id, k) => { rank[id] = k })
  })
  const place = (id) => {
    const c = centre[ml.node_community[id]], k = rank[id], n = members[ml.node_community[id]].length
    const rr = c.r * Math.sqrt((k + 0.5) / n), a = k * 2.39996
    return { x: c.x + rr * Math.cos(a), y: c.y + rr * Math.sin(a) }
  }
  return cytoscape({
    container, wheelSensitivity: 0.3,
    elements: [
      ...g.nodes.filter((n) => keep.has(n.id)).map((n) => ({ data: { ...n, com: ml.node_community[n.id],
        short: lang === 'en' && n.label_en ? n.label_en : n.label }, position: place(n.id) })),
      ...edges,
      ...ml.communities.map((c) => ({ data: { id: '__com' + c.id, type: 'Head', com: c.id,
        short: lang === 'en' && c.dominant_intent?.name_en ? c.dominant_intent.name_en : c.dominant_intent?.name || '' },
        position: { x: centre[c.id].x, y: centre[c.id].y - centre[c.id].r - 26 } })),
    ],
    style: [
      { selector: 'node', style: { width: 14, height: 14, 'background-color': (n) => C[n.data('type')] || css('--usage'),
        'border-width': 2, 'border-color': css('--paper'), label: '', 'font-size': 12, color: css('--ink'),
        'font-family': 'Noto Sans TC, sans-serif', 'text-valign': 'bottom', 'text-margin-y': 3 } },
      { selector: 'node[type="Meme"]', style: { shape: 'round-rectangle', width: 12, height: 12 } },
      { selector: 'node[type="Usage"]', style: { width: 6, height: 6, 'border-width': 0 } },
      { selector: 'node[type="Intent"]', style: { shape: 'diamond', width: 20, height: 20 } },
      { selector: 'node[type="Emotion"]', style: { shape: 'triangle' } },
      { selector: 'edge', style: { width: 1, 'line-color': css('--line'), 'curve-style': 'straight', opacity: 0.6 } },
      { selector: 'edge[type="BROADER"]', style: { width: 2, 'line-color': css('--sit') } },
      { selector: 'node[type="Head"]', style: { width: 1, height: 1, 'background-opacity': 0, 'border-width': 0, label: 'data(short)',
        'font-size': headSize, 'font-weight': 700, color: css('--ink'), 'text-valign': 'center', events: 'no' } },
      { selector: '.grey', style: { opacity: 0.08 } },
      { selector: 'node.lit[type="Intent"], node.lit[type="Situation"], node.lit[type="Emotion"]', style: { label: 'data(short)', 'z-index': 10 } },
      { selector: 'node.star', style: { width: 34, height: 34, 'border-width': 3, 'border-color': css('--ink'), 'font-size': 16, 'font-weight': 700, label: 'data(short)' } },
    ],
    layout: { name: 'preset' },
  })
}

// Light up one community (com = id) or a set of star nodes with their usages and memes; null = show all.
export function focusGraph(g, { com = null, stars = null, zoom = true } = {}, padding = 50) {
  g.elements().removeClass('grey lit star')
  if (com === null && !stars) { g.fit(undefined, 20); return }
  let lit
  if (com !== null) {
    lit = g.nodes().filter((n) => n.data('com') === com && n.data('type') !== 'Head')
  } else {
    const ids = new Set(stars)
    const s = g.nodes().filter((n) => ids.has(n.id()))
    s.addClass('star')
    // star -> its usages -> their memes, so the reach across islands is visible
    const usages = s.neighborhood('node[type="Usage"]')
    lit = s.union(s.neighborhood('node')).union(usages.neighborhood('node[type="Meme"]'))
      .filter((n) => n.data('type') !== 'Head')
  }
  const keep = lit.union(lit.edgesWith(lit))
  g.elements().not(keep).not('[type="Head"]').addClass('grey')
  lit.addClass('lit')
  if (zoom) g.animate({ fit: { eles: lit, padding } }, { duration: 400 })
  else g.animate({ fit: { padding: 20 } }, { duration: 400 })
}
