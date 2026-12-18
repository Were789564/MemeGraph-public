import React, { useEffect, useState } from 'react'
import { useLang } from './i18n.jsx'
import { predict } from './discovery.mjs'
import './discovery.css'


function Meme({id,images}) {
  return <figure><img src={images[id]} alt={id} onError={e => {e.target.alt = id + ' ⚠'}}/><figcaption>{id}</figcaption></figure>
}

function Cluster({group}) {
  return <svg viewBox="-1.15 -1.15 2.3 2.3" aria-hidden="true">
    {group.edges.map(([i,j]) => <line key={i+'-'+j} x1={group.points[i][0]} y1={group.points[i][1]}
      x2={group.points[j][0]} y2={group.points[j][1]} stroke="currentColor" strokeWidth=".024" opacity=".4"/>)}
    {group.points.map(([x,y],i) => <circle key={i} cx={x} cy={y} r=".073" fill="currentColor"/>)}
  </svg>
}

function Explore({data:d}) {
  const {lang,t}=useLang()
  const name = id => d.names[id][lang==='en'?1:0]
  const [tab,setTab]=useState(0)
  const [group,select]=useState(null)
  const [bridge,setBridge]=useState(d.bridges[0])
  const [trial,choose]=useState(d.trials.find(x=>x.meme==='M146' && x.hidden==='S009'))
  const [stage,setStage]=useState(0)
  const [result,setResult]=useState(null)
  const [proposal,setProposal]=useState(null)
  const cat=d.example.meme
  const metric=d.metrics
  const pct=x=>Math.round(x*100)+'%'
  const tabs=[t('社群','Communities'),t('橋接概念','Bridges'),t('找回已知關係','Hide & recover'),t('候選用法','New usage')]
  const titles=[t('哪些梗圖有相近的用法？','Which memes belong together?'),t('哪些概念連起不同用法？','Which concepts connect usages?'),
    t('能找回被隱藏的情境嗎？','Can we recover a hidden situation?'),t('這張圖還能怎麼用？','How else could we use this meme?')]
  const reset=()=>{setResult(null);setStage(0)}
  const run=()=>{setResult(predict(d,trial.meme,trial.hidden));setStage(2)}
  const rank=result?.findIndex(x=>x.id===trial.hidden)+1
  const roles=id=><div className="gd-role">{d.profiles[id].role.slice().reverse().map(c=><span key={c} className={c[0]==='I'?'intent':'emotion'}>{name(c)}</span>)}</div>
  return <section className="gd">
    <div className="gd-top"><strong>{t('圖分析','Graph analysis')}</strong>
      <div>{tabs.map((x,i)=><button key={i} data-tab={i} aria-pressed={tab===i} onClick={()=>setTab(i)}>{x}</button>)}</div>
    </div>
    <h1>{titles[tab]}</h1>
    {tab===0 && <>
      <p>{t('Louvain 分群 · 名稱為群內主要意圖，數字為梗圖數。','Louvain communities · Each group shows its dominant intent and meme count.')}</p>
      <div className={'gd-layout '+(group?'split':'')}>
        <div className="gd-groups">{d.groups.map(c=><button key={c.id} data-group={c.intent}
          aria-pressed={group===c} onClick={()=>select(group===c?null:c)}>
          <Cluster group={c}/><span>{name(c.intent)} <small>{c.memes.length}</small></span></button>)}</div>
        {group && <div className="gd-gallery"><h2>{name(group.intent)} · {group.memes.length} {t('張梗圖','memes')}</h2>
          <div>{group.memes.map(m=><img key={m} src={d.images[m]} alt={m} title={m}/>)}</div></div>}
      </div>
    </>}
    {tab===1 && <>
      <p>{t('中介中心性衡量節點位於最短路徑上的程度。','Betweenness measures how often a node lies on shortest paths.')}</p>
      <div className="gd-panel">
        <div className="gd-choices">{d.bridges.map(b=><button key={b.id} aria-pressed={bridge===b} onClick={()=>setBridge(b)}>{name(b.id)} · {b.value}</button>)}</div>
        <div className="gd-bridge"><Meme images={d.images} id={bridge.memes[0]}/><span>{bridge.usages[0]}</span><b>{name(bridge.id)}</b><span>{bridge.usages[1]}</span><Meme images={d.images} id={bridge.memes[1]}/></div>
        <p>{t('兩筆用法之間的一條最短路徑 · 無向圖','One shortest path between two usages · Undirected graph')}</p>
      </div>
    </>}
    {tab===2 && <>
      <div className="gd-trial"><label>{t('留出測試','Held-out trial')} <select value={d.trials.indexOf(trial)}
        onChange={e=>{choose(d.trials[+e.target.value]);reset()}}>
        {d.trials.map((x,i)=><option key={i} value={i}>{i+1} / {d.trials.length} · {x.meme}</option>)}</select></label>
        <span>{t('只隱藏情境，保留意圖與情緒。','Only the situation is hidden. Intent and emotion stay visible.')}</span>
        <button onClick={reset}>{t('重設','Reset')}</button></div>
      <div className="gd-panel gd-experiment">
        <div><Meme images={d.images} id={trial.meme}/>{roles(trial.meme)}
        <small>{t('原始情境','Recorded situation')}</small>
        <h2>{stage===0 || stage===3?name(trial.hidden):t('已隱藏','Hidden · ?')}</h2></div>
        <div aria-live="polite">
         {stage<2?<><h2>{stage===0?t('從已知關係開始','Start with a known link'):t('用相似梗圖排序情境','Rank situations using similar memes')}</h2>
           <p>{stage===0?t('暫時遮住這筆情境，再看看系統能否找回它。','Set this situation aside and test whether the graph can recover it.'):t('比較意圖和情緒集合，為每個候選情境加總 Jaccard 相似度。','Sum Jaccard similarities for each situation using shared intents and emotions.')}</p>
           <button className="gd-action" data-action={stage?'rank':'hide'} onClick={stage?run:()=>setStage(1)}>{stage?t('排序情境','Rank situations'):t('隱藏已知情境','Hide situation')} →</button></>:
           stage===2?<><h2>{t('候選情境','Predicted situations')}</h2>
           <ol>{result.slice(0,3).map((r,i)=><li key={r.id}><b>#{i+1}</b> {name(r.id)}</li>)}</ol>
           <button className="gd-action" data-action="reveal" onClick={()=>setStage(3)}>{t('揭曉答案','Reveal answer')} →</button></>:
           <><h2 data-rank={rank}>{rank<=metric.k?t('找回情境','Recovered'):t('未進前十','Outside top ten')} · #{rank}</h2>
           <p>{t('留出測試','Held-out trials')} · {metric.trials} &nbsp; / &nbsp; Hits@{metric.k}</p>
           {[[t('相似度','Similarity'),metric.hit_rate],[t('熱門度','Popularity'),metric.popular_baseline]].map(([label,val])=>
             <div className="gd-rate" key={label}><span>{label}</span><div><i style={{width:pct(val)}}/></div><b>{pct(val)}</b></div>)}
           <p>{t('前十名找回已知情境的比例。','Share of hidden situations recovered in the top ten.')}</p></>}
        </div>
      </div>
    </>}
    {tab===3 && <>
      <p>{t('比較具有相同意圖與情緒的用法。','Compare memes that share an intent and emotion.')}</p>
      <div className="gd-panel gd-candidate">
        <div><Meme images={d.images} id={cat}/>{roles(cat)}
          <small>{t('已知','Known')} · {name(d.profiles[cat].known[0])}</small>
          {!proposal?<button className="gd-action" data-action="suggest" onClick={()=>setProposal(predict(d,cat)[0])}>{t('尋找相似梗圖','Find similar memes')} →</button>:
            <div className="gd-proposed"><b>{name(proposal.id)}</b><strong>{t('候選關係 · 待人工審查','Proposed · Pending human review')}</strong></div>}
        </div>
        <div>{!proposal?<><h2>{t('可以拿來誇獎好表現嗎？','Could this cat celebrate good performance?')}</h2><p>{t('檢查相似梗圖的已知情境。','Look at the situations already recorded for similar memes.')}</p></>:
         <><div className="gd-peers">{proposal.peers.slice(0,2).map(p=><div key={p.id}><Meme images={d.images} id={p.id}/>{roles(p.id)}</div>)}</div>
           <div className="gd-known"><b>{name(proposal.id)}</b><strong>{t('已知情境 · 兩個相似案例','Known situation · Two supporting examples')}</strong></div></>}</div>
      </div>
    </>}
  </section>
}

export default function DiscoveryDemo(){
  const [data,setData]=useState(null)
  const [error,setError]=useState(false)
  const {t}=useLang()
  useEffect(()=>{
    const abort=new AbortController()
    fetch('/demo/discovery.json',{signal:abort.signal}).then(r=>r.json()).then(d=>{
      if (!d.groups?.length || !d.trials?.length || !d.example) throw Error('Incomplete snapshot')
      setData(d)
      for(const id of new Set(['M146','M138','M115',...d.groups.find(c=>c.intent==='I002').memes,...d.bridges.flatMap(b=>b.memes)]))new Image().src=d.images[id]
    }).catch(()=>{if(!abort.signal.aborted)setError(true)})
    return ()=>abort.abort()
  },[])
  if(error)return <p role="alert">{t('無法讀取圖分析資料。','Graph analysis data unavailable.')}</p>
  return data?<Explore data={data}/>:<p>{t('讀取圖分析…','Loading graph analysis…')}</p>
}
