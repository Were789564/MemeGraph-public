import React, { useEffect, useRef, useState } from 'react'
import DiscoveryDemo from './DiscoveryDemo.jsx'
import { getJSON, go, isDemo } from './nav.js'
import { useLang } from './i18n.jsx'
import { BarList } from './charts.jsx'
import { drawCommunities, focusGraph } from './communityGraph.js'

// Graph analysis: Louvain communities on the meme-concept graph. 12 communities are too many for colour,
// so this uses emphasis: pick an insight or a community and it lights up, the rest goes grey.

export default function InsightsView(props) {
  return isDemo() ? <DiscoveryDemo /> : <FullInsights {...props} />
}

function FullInsights({ highlight }) {
  const { t, lang, cname } = useLang()
  const box = useRef(null)
  const cy = useRef(null)
  const [d, setD] = useState(null)
  const [error, setError] = useState('')
  const [focus, setFocus] = useState(highlight || '')   // insight key or 'c<id>'

  useEffect(() => {
    let alive = true
    Promise.all([getJSON('/api/graphml'), getJSON('/api/graph')]).then(([ml, g]) => {
      if (!alive) return
      setD(ml)
      cy.current = drawCommunities(box.current, ml, g, lang)
      cy.current.on('tap', 'node', (ev) => setFocus('c' + ev.target.data('com')))
      cy.current.on('tap', (ev) => { if (ev.target === cy.current) setFocus('') })
    }).catch((e) => setError(String(e)))
    return () => { alive = false; cy.current && cy.current.destroy() }
  }, [lang])

  useEffect(() => {
    const g = cy.current
    if (!g || !d) return
    if (!focus) return focusGraph(g)
    if (focus.startsWith('c')) return focusGraph(g, { com: Number(focus.slice(1)) })
    const ins = d.insights.find((x) => x.key === focus)
    if (ins) focusGraph(g, { stars: ins.highlight })
  }, [focus, d])

  const name = (x) => cname(x) || x?.id
  const nodes = d ? Object.keys(d.node_community).length : 1  // degree centrality is normalised by n - 1
  const coms = d ? [...d.communities].sort((a, b) => b.size - a.size) : []
  return (
    <section className="insights fitpage">
      <h1 className="title">{t('圖分析', 'Graph analysis')}</h1>
      <p className="lede">{t('用 Louvain 社群偵測把梗圖和概念分群，再用中介中心性找出連接各群的概念。點左邊的發現或任一個群，圖上只亮相關的部分。',
        'Louvain community detection groups memes and concepts; betweenness centrality finds the concepts that connect the groups. Pick a finding or a community and only its part of the graph lights up.')}</p>
      {error && <p className="error">{error}</p>}
      <div className="insightwrap">
        <aside className="findings">
          {d?.insights.map((ins, i) => (
            <button key={ins.key} type="button" className={`finding ${focus === ins.key ? 'on' : ''}`}
              onClick={() => setFocus(focus === ins.key ? '' : ins.key)} aria-pressed={focus === ins.key}>
              <span className="n">{i + 1}</span>{lang === 'en' ? ins.en : ins.zh}
            </button>))}
          {d && (
            <>
              <h4>{t(`${d.communities.length} 個社群（依大小）`, `${d.communities.length} communities (by size)`)}</h4>
              <div className="chips">
                {coms.map((c) => (
                  <button key={c.id} type="button" className={`chip ${focus === 'c' + c.id ? 'on' : ''}`}
                    onClick={() => setFocus(focus === 'c' + c.id ? '' : 'c' + c.id)}
                    title={t(`${c.size} 個節點、${c.memes.length} 張梗圖`, `${c.size} nodes, ${c.memes.length} memes`)}>
                    {name(c.dominant_intent)} <small>{c.memes.length}</small>
                  </button>))}
              </div>
              <p className="hint">{t('名稱是群內最主要的意圖；數字是梗圖數。', 'Named by its main intent; number = memes.')}</p>
            </>
          )}
        </aside>
        <div ref={box} className="cy insightcy" role="img"
          aria-label={t('社群圖：梗圖與概念依社群聚在一起，意圖以菱形標示。', 'Community graph: memes and concepts grouped by community; intents are diamonds.')} />
      {d && (
        <aside className="ranks">
          <BarList title={t('中介中心性最高的概念（橋樑）', 'Highest betweenness (bridges)')} valueDigits={3}
            rows={d.centrality.slice(0, 8).map((x) => ({ label: name(x), value: x.betweenness,
              mark: `var(--${{ Situation: 'sit', Intent: 'int', Emotion: 'emo' }[x.type] || 'usage'})`,
              onClick: () => go({ mode: 'situation', id: x.id }) }))}
            head={[t('概念', 'Concept'), 'betweenness']} />
          <BarList title={t('連接數最多的概念（度數）', 'Most connected concepts (degree)')}
            rows={[...d.centrality].sort((a, b) => b.degree - a.degree).slice(0, 8).map((x) => ({ label: name(x), value: Math.round(x.degree * (nodes - 1)),
              mark: `var(--${{ Situation: 'sit', Intent: 'int', Emotion: 'emo' }[x.type] || 'usage'})`,
              onClick: () => go({ mode: 'situation', id: x.id }) }))}
            head={[t('概念', 'Concept'), t('連接數', 'connections')]} />
        </aside>
      )}
      </div>
    </section>
  )
}
