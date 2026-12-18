import React, { useEffect, useState } from 'react'
import { getJSON, go } from './nav.js'
import { useLang } from './i18n.jsx'
import { BarList, Dumbbell, Kpis, Meter, SegBar } from './charts.jsx'

// Dataset page: where the memes came from, why most were dropped, and what the graph contains.

export default function DataView() {
  const { t, cname } = useLang()
  const [d, setD] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { getJSON('/api/overview').then(setD).catch((e) => setError(String(e))) }, [])
  if (error) return <p className="error">{error}</p>
  if (!d) return <p className="thinking">{t('載入中…', 'Loading…')}</p>
  const c = d.counts
  const facetColor = { situation: 'var(--sit)', intent: 'var(--int)', emotion: 'var(--emo)' }
  return (
    <section className="dataview">
      <h1 className="title">{t('資料集', 'Dataset')}</h1>
      <p className="lede">{t(`從 ${d.total_collected} 張候選梗圖中，人工挑出 ${d.total_kept} 張能當聊天回覆的反應圖，再為每張寫下用法。`,
        `From ${d.total_collected} candidate memes, ${d.total_kept} usable as chat reactions were kept by hand, then each got its usages.`)}</p>

      <Kpis items={[
        { value: c.memes, label: t('梗圖', 'memes') },
        { value: c.usages, label: t('用法', 'usages'), note: t('一張圖可有多種', 'a meme can have several') },
        { value: c.concepts.situation + c.concepts.intent + c.concepts.emotion, label: t('概念', 'concepts'),
          note: t(`情境 ${c.concepts.situation}・意圖 ${c.concepts.intent}・情緒 ${c.concepts.emotion}`,
            `${c.concepts.situation} situations, ${c.concepts.intent} intents, ${c.concepts.emotion} emotions`) },
        { value: c.nodes, label: t('節點', 'nodes'), note: t(`${c.edges} 條關係`, `${c.edges} edges`) },
      ]} />

      <div className="grid2">
        <Dumbbell title={t('各來源：收集 → 保留', 'By source: collected → kept')}
          fromLabel={t('收集', 'collected')} toLabel={t('保留', 'kept')}
          rows={d.sources.map((s) => ({ label: s.name, from: s.collected, to: s.kept }))} />
        <BarList title={t(`沒有收錄的原因（${d.total_collected - d.total_kept} 張）`, `Why memes were dropped (${d.total_collected - d.total_kept})`)}
          rows={d.drop_categories.filter((x) => x.count > 0).map((x) => ({ label: t(x.label_zh, x.label_en), value: x.count,
            tip: `${t(x.label_zh, x.label_en)}：${x.count}${x.examples?.length ? ` — ${x.examples.slice(0, 2).join('; ')}` : ''}` }))}
          head={[t('原因', 'Reason'), t('張數', 'Memes')]} />
      </div>

      <h2>{t('圖譜裡最常用的概念', 'Most used concepts in the graph')}</h2>
      <p className="how">{t('點長條可以看那個概念的所有梗圖。', 'Click a bar to see all memes for that concept.')}</p>
      <div className="grid3">
        {['situation', 'intent', 'emotion'].map((f) => (
          <BarList key={f} title={{ situation: t('情境', 'Situations'), intent: t('意圖', 'Intents'), emotion: t('情緒', 'Emotions') }[f]}
            color={facetColor[f]}
            rows={(d.top_concepts[f] || []).map((x) => ({ label: cname(x), value: x.memes, onClick: () => go({ mode: 'situation', id: x.id }) }))}
            head={[t('概念', 'Concept'), t('梗圖數', 'Memes')]} />
        ))}
      </div>

      <h2>{t('用法的組成', 'What the usages look like')}</h2>
      <div className="grid2">
        <SegBar title={t('對象：這種用法是在說誰', 'Target: who the usage is about')} parts={[
          { label: t('自己', 'self'), value: d.target.self || 0, color: 'var(--sit)' },
          { label: t('他人', 'others'), value: d.target.other || 0, color: 'var(--int)' },
          { label: t('事件', 'an event'), value: d.target.event || 0, color: 'var(--emo)' },
        ]} />
        <SegBar title={t('每張梗圖有幾種用法', 'Usages per meme')} parts={Object.entries(d.usages_per_meme).map(([k, v], i) => ({
          label: t(`${k} 種`, `${k}`), value: v, color: ['var(--sit)', 'var(--int)', 'var(--emo)'][i] || 'var(--usage)' }))} />
      </div>
      <BarList title={t('語氣', 'Tone')} rows={d.tone.slice(0, 8).map((x) => ({ label: x.tone, value: x.count }))}
        head={[t('語氣', 'Tone'), t('用法數', 'Usages')]} />

      <h2>{t('審核', 'Review')}</h2>
      <p className="how">{t('用法和上位關係先由 LLM 提出草稿，再由組員逐筆審核；下面是被接受的比例。',
        'Usages and broader links were drafted with an LLM, then reviewed one by one by the team; the share accepted:')}</p>
      <div className="meters2">
        <Meter label={t('用法被接受', 'usages accepted')} value={d.review.usage_accept_rate} />
        <Meter label={t('上位關係被接受', 'broader links accepted')} value={d.review.relation_accept_rate} />
      </div>
    </section>
  )
}
