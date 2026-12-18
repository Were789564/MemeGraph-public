"""Run the retrieval comparison and score the blind ratings.

Files
  queries/queries.csv        query_id,split,category,text,gold_situation,gold_intent,gold_target,pair
                             gold_* are written before any system is run (used only for parse accuracy)
  queries/parsed_v1.json     {query_id: QueryConcepts}  cached LLM parses, shared by every method
  queries/parsed_linker.json the same queries parsed without an LLM (NOLLM variant)

Steps (one human rater, no AI judge; about 25 minutes for 40 queries)
  0. gold         -> results/<split>/gold_review.md: check the AI-drafted questions and answers first
  1. parse        -> queries/parsed_v1.json (LLM) and parsed_linker.json (no LLM); only adds, never wipes
  2. run          -> results/<split>/rankings.json, pool.csv, rate.html
                     pool = union of every method's top k, shuffled, no method names shown
  3. open rate.html, grade each meme 2 合適 / 1 普通 / 0 不合適, download ratings_rater1.csv into results/<split>/
  4. score        -> metrics.json, metrics.md, per_query.csv

    .venv/bin/python scripts/run_experiment.py parse --split test
    .venv/bin/python scripts/run_experiment.py run   --split test
    .venv/bin/python scripts/run_experiment.py score --split test
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.evaluate import paired_bootstrap  # noqa: E402
from memegraph.schema import QueryConcepts  # noqa: E402

QUERIES = ROOT / "queries" / "queries.csv"
PARSED = ROOT / "queries" / "parsed_v1.json"
LINKED = ROOT / "queries" / "parsed_linker.json"      # same queries parsed without an LLM

GOLD_PAGE = """<!doctype html><html lang=zh-Hant><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>標準答案核對</title>
<style>
body{font-family:system-ui,'Noto Sans TC',sans-serif;margin:0;background:#f5f6f8;color:#1c2433;line-height:1.5}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #d5dbe5;padding:10px 24px;display:flex;gap:14px;align-items:center;z-index:2;flex-wrap:wrap}
header h1{font-size:20px;margin:0;flex:1}
button{font:inherit;cursor:pointer;border-radius:8px;border:1px solid #c5ccd8;background:#fff;padding:6px 14px}
#dl{background:#ffcf33;border-color:#d9a900;font-weight:700}
.bar{height:6px;background:#e3e7ee;width:100%}.bar i{display:block;height:100%;background:#0f9c8a;width:0}
main{max-width:900px;margin:0 auto;padding:16px 24px 80px}
.intro{background:#fff;border:1px solid #d5dbe5;border-radius:12px;padding:14px 18px;margin-bottom:16px}
.intro p{margin:4px 0}
.card{background:#fff;border:2px solid #d5dbe5;border-radius:12px;padding:14px 18px;margin:12px 0}
.card.ok{border-color:#0f9c8a}.card.edit{border-color:#e0a000}.card.cur{box-shadow:0 0 0 3px #2f6fe0}
.top{display:flex;gap:10px;align-items:baseline}.id{color:#5e6877;font-size:14px}.cat{font-size:13px;padding:1px 8px;border-radius:99px;background:#eef1f5}
.text{font-size:22px;font-weight:700;margin:4px 0 10px}
.row{display:grid;grid-template-columns:52px 1fr;gap:10px;align-items:center;margin:6px 0}
.row b{color:#5e6877;font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.chip{background:#e8f1ff;border:1px solid #b8cff5;border-radius:99px;padding:2px 6px 2px 12px;display:inline-flex;gap:4px;align-items:center}
.chip small{color:#5e6877}
.chip button{border:0;background:none;padding:0 6px;color:#8a93a3;font-size:16px}
select{font:inherit;padding:3px 6px;border-radius:8px;border:1px solid #c5ccd8;max-width:280px}
.tg label{margin-right:14px}
textarea{width:100%;box-sizing:border-box;font:inherit;border:1px solid #c5ccd8;border-radius:8px;padding:6px;margin-top:6px;display:none}
.card.shownote textarea{display:block}
.acts{display:flex;gap:8px;margin-top:10px;align-items:center}
.acts .agree{background:#0f9c8a;color:#fff;border-color:#0f9c8a;font-weight:700}
.status{margin-left:auto;font-size:14px;color:#5e6877}
.hint{color:#5e6877;font-size:14px}
</style>
<header><h1>標準答案核對</h1><span id=prog></span><button id=nextbtn>跳到下一題未看</button><button id=dl>下載核對結果</button></header>
<div class=bar><i id=barfill></i></div>
<main>
<div class=intro>
<p><b>每題只看那句話</b>，問自己三件事：發生什麼事（情境）？想做什麼（意圖）？梗圖在講自己還是別人（對象）？</p>
<p>都說得通就按 <b>同意</b>（或按 Enter）。不對就按 × 移除、用下拉選單加上你覺得對的；同樣合理的答案可以有好幾個。</p>
<p class=hint>情境後面的數字是資料裡有幾筆用法標了它，只供參考。進度會自動存在這個瀏覽器。看完按右上角「下載核對結果」，把檔案交給負責跑實驗的人。</p>
</div>
<div id=list></div>
</main>
<script>
const D=__DATA__, KEY='memegraph-gold-v1';
const st=JSON.parse(localStorage.getItem(KEY)||'{}');
const name=id=>(D.concepts[id]||{n:id}).n;
function cur(q){return st[q.id]||{situation:[...q.situation],intent:[...q.intent],target:q.target,note:'',done:false}}
function changed(q,s){const eq=(a,b)=>a.slice().sort().join()==b.slice().sort().join();
 return !(eq(s.situation,q.situation)&&eq(s.intent,q.intent)&&s.target==q.target)}
function save(){localStorage.setItem(KEY,JSON.stringify(st));prog()}
function opts(facet,have){return '<option value="">＋ 加上…</option>'+D.options[facet].filter(o=>!have.includes(o.id)).map(o=>`<option value="${o.id}">${o.label}</option>`).join('')}
function chips(q,s,facet){return s[facet].map(id=>`<span class=chip>${name(id)}${facet=='situation'?` <small>(${D.concepts[id]?D.concepts[id].u:0})</small>`:''}<button title="移除" data-rm="${facet}|${id}">×</button></span>`).join('')+`<select data-add="${facet}">${opts(facet,s[facet])}</select>`}
function render(q){const s=cur(q),el=document.getElementById(q.id),ch=changed(q,s);
 el.className='card'+(s.done?(ch?' edit':' ok'):'')+(s.note||el.dataset.note?' shownote':'')+(el.classList.contains('cur')?' cur':'');
 el.innerHTML=`<div class=top><span class=id>${q.id}</span><span class=cat>${q.cat}</span></div><div class=text>${q.text}</div>
 <div class=row><b>情境</b><div class=chips>${chips(q,s,'situation')}</div></div>
 <div class=row><b>意圖</b><div class=chips>${chips(q,s,'intent')}</div></div>
 <div class=row><b>對象</b><div class=tg>${[['self','自己'],['other','別人']].map(([v,l])=>`<label><input type=radio name=t${q.id} value=${v} ${s.target==v?'checked':''}> ${l}</label>`).join('')}</div></div>
 <textarea rows=2 placeholder="想補充的話（例如：這句不像平常會講的話）">${s.note||''}</textarea>
 <div class=acts><button class=agree>${ch?'確認修改':'同意'}</button>${ch?'<button class=reset>還原</button>':''}<button class=notebtn>備註</button>
 <span class=status>${s.done?(ch?'已修改':'已同意'):'未看'}</span></div>`;
 el.querySelectorAll('[data-rm]').forEach(b=>b.onclick=()=>{const[f,id]=b.dataset.rm.split('|');const t=cur(q);t[f]=t[f].filter(x=>x!=id);t.done=false;st[q.id]=t;save();render(q)});
 el.querySelectorAll('[data-add]').forEach(se=>se.onchange=()=>{if(!se.value)return;const t=cur(q);t[se.dataset.add].push(se.value);t.done=false;st[q.id]=t;save();render(q)});
 el.querySelectorAll('input[type=radio]').forEach(r=>r.onchange=()=>{const t=cur(q);t.target=r.value;t.done=false;st[q.id]=t;save();render(q)});
 el.querySelector('textarea').oninput=e=>{const t=cur(q);t.note=e.target.value;st[q.id]=t;save()};
 el.querySelector('.notebtn').onclick=()=>{el.dataset.note=1;render(q);el.querySelector('textarea').focus()};
 el.querySelector('.agree').onclick=()=>{const t=cur(q);if(!t.situation.length||!t.intent.length){alert('情境和意圖至少各留一個');return}t.done=true;st[q.id]=t;save();render(q);goNext()};
 const rs=el.querySelector('.reset');if(rs)rs.onclick=()=>{const t=cur(q);st[q.id]={situation:[...q.situation],intent:[...q.intent],target:q.target,note:t.note,done:false};save();render(q)};
}
function prog(){const n=D.qs.filter(q=>(st[q.id]||{}).done).length,e=D.qs.filter(q=>(st[q.id]||{}).done&&changed(q,st[q.id])).length;
 document.getElementById('prog').textContent=`已看 ${n}/${D.qs.length}，修改 ${e} 題`;document.getElementById('barfill').style.width=(100*n/D.qs.length)+'%'}
function setCur(q){document.querySelectorAll('.card.cur').forEach(c=>c.classList.remove('cur'));const el=document.getElementById(q.id);el.classList.add('cur');el.scrollIntoView({block:'center',behavior:'smooth'})}
function goNext(){const q=D.qs.find(q=>!(st[q.id]||{}).done);if(q)setCur(q);else document.getElementById('dl').focus()}
const list=document.getElementById('list');
D.qs.forEach(q=>{const el=document.createElement('section');el.id=q.id;list.appendChild(el);el.addEventListener('click',e=>{if(!el.classList.contains('cur')){document.querySelectorAll('.card.cur').forEach(c=>c.classList.remove('cur'));el.classList.add('cur')}});render(q)});
document.addEventListener('keydown',e=>{if(e.key=='Enter'&&!['TEXTAREA','SELECT','BUTTON'].includes(e.target.tagName)){const c=document.querySelector('.card.cur');if(c){c.querySelector('.agree').click();e.preventDefault()}}});
document.getElementById('nextbtn').onclick=goNext;
document.getElementById('dl').onclick=()=>{const n=D.qs.filter(q=>(st[q.id]||{}).done).length;
 if(n<D.qs.length&&!confirm(`還有 ${D.qs.length-n} 題沒看，要先下載目前的進度嗎？`))return;
 const out={reviewed:n,total:D.qs.length,answers:{}};
 D.qs.forEach(q=>{const s=st[q.id];if(s)out.answers[q.id]={situation:s.situation,intent:s.intent,target:s.target,note:s.note,done:s.done,changed:changed(q,s)}});
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(out,null,1)],{type:'application/json'}));a.download='gold_edits.json';a.click()};
prog();goNext();
</script></html>
"""


RATE_PAGE = """<!doctype html><html lang=zh-Hant><meta charset=utf-8><title>MemeGraph 評分</title>
<style>
body{font-family:system-ui,'Noto Sans TC',sans-serif;margin:0;background:#f5f6f8;color:#1c2433}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #d5dbe5;padding:12px 24px;display:flex;gap:16px;align-items:center;z-index:2}
header h1{font-size:22px;margin:0;flex:1}
.q{font-size:28px;font-weight:700;margin:20px 24px 4px}
.hint{margin:0 24px 12px;color:#5e6877}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;padding:0 24px 24px}
.card{background:#fff;border:3px solid #d5dbe5;border-radius:12px;padding:8px;display:flex;flex-direction:column;gap:6px}
.card.focus{outline:3px solid #2f6fe0}
.card img{width:100%;height:200px;object-fit:contain;background:#eef1f5;border-radius:8px}
.card .t{font-size:14px;color:#5e6877;min-height:2.4em}
.btns{display:flex;gap:4px}.btns button{flex:1;padding:8px 0;border:1px solid #c5ccd8;background:#fff;border-radius:8px;font-size:15px;cursor:pointer}
.card.g2{border-color:#0f9c8a}.card.g1{border-color:#e0b000}.card.g0{border-color:#d9622b}
.btns button.on.b2{background:#0f9c8a;color:#fff}.btns button.on.b1{background:#ffcf33}.btns button.on.b0{background:#d9622b;color:#fff}
nav button,header button{padding:8px 16px;font-size:16px;border-radius:8px;border:1px solid #c5ccd8;background:#fff;cursor:pointer}
#dl{background:#ffcf33;border-color:#d9a900;font-weight:700}
</style>
<header><h1>__HEAD__</h1><span id=prog></span>
<nav><button id=prev>← 上一題</button> <button id=next>下一題 →</button></nav><button id=dl>下載評分 CSV</button></header>
<p class=q id=qt></p>
<p class=hint>這張圖適合拿來回這句話嗎？　2＝合適　1＝普通／勉強　0＝不合適。鍵盤：方向鍵選圖，按 2／1／0 評分，Enter 下一題。進度自動存在這個瀏覽器。</p>
<div class=grid id=grid></div>
<script>
const DATA=__DATA__;
const KEY='__KEY__';
const G=JSON.parse(localStorage.getItem(KEY)||'{}');
const QS=[...new Set(DATA.map(d=>d.q))];
let qi=0, fi=0;
function save(){localStorage.setItem(KEY,JSON.stringify(G));}
function render(){
  const items=DATA.filter(d=>d.q===QS[qi]);
  document.getElementById('qt').textContent=(qi+1)+'/'+QS.length+'　'+items[0].text;
  const done=DATA.filter(d=>G[d.id]!==undefined).length;
  document.getElementById('prog').textContent='已評 '+done+'/'+DATA.length;
  const grid=document.getElementById('grid'); grid.innerHTML='';
  items.forEach((d,i)=>{
    const c=document.createElement('div'); c.className='card'+(G[d.id]!==undefined?' g'+G[d.id]:'')+(i===fi?' focus':'');
    c.innerHTML='<img loading=lazy alt=""><div class=t></div><div class=btns></div>';
    c.querySelector('img').src=d.img; c.querySelector('.t').textContent=d.title;
    [['2','合適'],['1','普通'],['0','不合適']].forEach(([g,l])=>{
      const b=document.createElement('button'); b.textContent=g+' '+l; b.className='b'+g+(String(G[d.id])===g?' on':'');
      b.onclick=()=>{G[d.id]=+g; save(); fi=i; render();}; c.querySelector('.btns').appendChild(b);});
    grid.appendChild(c);});
}
function go(d){qi=Math.max(0,Math.min(QS.length-1,qi+d)); fi=0; render(); scrollTo(0,0);}
document.getElementById('prev').onclick=()=>go(-1);
document.getElementById('next').onclick=()=>go(1);
document.addEventListener('keydown',e=>{
  const items=DATA.filter(d=>d.q===QS[qi]);
  if(['0','1','2'].includes(e.key)){G[items[fi].id]=+e.key; save(); fi=Math.min(items.length-1,fi+1); render();}
  else if(e.key==='ArrowRight'){fi=Math.min(items.length-1,fi+1); render();}
  else if(e.key==='ArrowLeft'){fi=Math.max(0,fi-1); render();}
  else if(e.key==='Enter'){go(1);}
});
document.getElementById('dl').onclick=()=>{
  const lines=['pair_id,grade'].concat(DATA.map(d=>d.id+','+(G[d.id]??'')));
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([lines.join('\\n')],{type:'text/csv'}));
  a.download='__FILE__'; a.click();
};
render();
</script></html>"""


def load_queries(split: str) -> list[dict]:
    with open(QUERIES, encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["split"].strip() == split]


def make_engine():
    from memegraph.search import SearchEngine
    return SearchEngine()


def cmd_gold(args) -> int:
    """Write a one-page sheet of the test questions and their expected answers for a human to check."""
    from memegraph.dataio import Dataset, DATA
    ds = Dataset.load(DATA).approved()
    names = {c.id: c.name for c in ds.concepts}
    usage_count = {c.id: 0 for c in ds.concepts}
    for u in ds.approved().usages:
        for cid in u.situation_ids:
            usage_count[cid] = usage_count.get(cid, 0) + 1
    zh = lambda ids: "、".join(f"{names.get(x, x)}" for x in ids.split("|") if x)
    tgt = {"self": "自己", "other": "別人", "event": "事件"}
    lines = ["# 測試題標準答案核對表", "",
             "題目和標準答案由 AI 起草。評分前請逐題看：答案不同意就直接改 `queries/queries.csv` 的 gold 欄位，"
             "題目太刻意（例如每句都寫「想＋意圖」）也可以改寫成你平常會講的話。改完再跑 `parse`。"
             "隱含型題目沒有說要做什麼，標準意圖是判斷，不是事實。", "",
             "| 題號 | 類型 | 題目 | 情境（直接標註的用法數） | 意圖 | 對象 | 同意？ |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for q in load_queries(args.split):
        sits = "、".join(f"{names.get(x, x)}（{usage_count.get(x, 0)}）" for x in q["gold_situation"].split("|") if x)
        lines.append(f"| {q['query_id']} | {CAT_NAMES.get(q['category'], q['category'])} | {q['text']} | {sits} | "
                     f"{zh(q['gold_intent'])} | {tgt.get(q['gold_target'], q['gold_target'])} |  |")
    out = ROOT / "results" / args.split
    out.mkdir(parents=True, exist_ok=True)
    (out / "gold_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_gold_page(out / "gold_review.html", load_queries(args.split), ds, usage_count)
    print(f"wrote {(out / 'gold_review.md').relative_to(ROOT)} and gold_review.html")
    return 0


def write_gold_page(path: Path, queries: list[dict], ds, usage_count: dict) -> None:
    """Interactive checklist: agree, or swap concepts from the vocabulary; exports gold_edits.json."""
    parent = {}
    for r in ds.relations:
        parent.setdefault(r.source_id, []).append(r.target_id)
    names = {c.id: c.name for c in ds.concepts}
    concepts = {c.id: {"n": c.name, "u": usage_count.get(c.id, 0)} for c in ds.concepts}
    options = {"situation": [], "intent": []}
    for c in sorted(ds.concepts, key=lambda c: c.id):
        if c.type == "Situation":
            up = "、".join(names[p] for p in parent.get(c.id, []))
            options["situation"].append({"id": c.id, "label": f"{c.name}（{up} 之下）" if up else c.name})
        elif c.type == "Intent":
            options["intent"].append({"id": c.id, "label": c.name})
    options["situation"].sort(key=lambda o: o["label"])
    qs = [dict(id=q["query_id"], cat=CAT_NAMES.get(q["category"], q["category"]), text=q["text"],
               situation=[x for x in q["gold_situation"].split("|") if x],
               intent=[x for x in q["gold_intent"].split("|") if x], target=q["gold_target"]) for q in queries]
    data = json.dumps(dict(qs=qs, concepts=concepts, options=options), ensure_ascii=False).replace("</", "<\\/")
    path.write_text(GOLD_PAGE.replace("__DATA__", data), encoding="utf-8")


def apply_gold_edits(edits_path: Path) -> list[str]:
    """Write the reviewer's answers from gold_edits.json back into queries/queries.csv; returns changed ids."""
    edits = json.loads(edits_path.read_text(encoding="utf-8"))["answers"]
    path = ROOT / "queries" / "queries.csv"
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    changed = []
    for row in rows:
        e = edits.get(row["query_id"])
        if not e or not e.get("done") or not e.get("changed"):
            continue
        row["gold_situation"], row["gold_intent"] = "|".join(e["situation"]), "|".join(e["intent"])
        row["gold_target"] = e["target"]
        changed.append(row["query_id"])
    eol = "\r\n" if b"\r\n" in path.read_bytes() else "\n"   # keep the file's own line endings
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator=eol)
        w.writeheader()
        w.writerows(rows)
    return changed


def cmd_parse(args) -> int:
    """Parse every query once with the LLM (cached) and once with the embedding linker (no LLM)."""
    from memegraph import llm as L
    queries = load_queries(args.split)
    engine = make_engine()
    client = L.OpenRouterClient.from_env()
    if client is None:
        raise SystemExit("set OPENROUTER_API_KEY and OPENROUTER_MODEL to parse with the LLM")
    parsed = json.loads(PARSED.read_text(encoding="utf-8")) if PARSED.exists() else {}
    linked = json.loads(LINKED.read_text(encoding="utf-8")) if LINKED.exists() else {}
    failed = []
    for q in queries:
        qid = q["query_id"]
        if qid not in linked:
            vec = engine.encoder.encode_query(q["text"])
            linked[qid] = engine.linker.link(q["text"], vec).model_dump()
        if qid in parsed and not args.force:
            continue
        try:
            parsed[qid] = L.parse_query(client, q["text"], engine.ds.concepts).model_dump()
            print(f"{qid} parsed")
        except L.LLMError as exc:
            failed.append(qid)
            print(f"{qid} failed: {exc}")
            continue
        PARSED.write_text(json.dumps(parsed, ensure_ascii=False, indent=1), encoding="utf-8")  # only after a success
    LINKED.write_text(json.dumps(linked, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"LLM parses: {sum(q['query_id'] in parsed for q in queries)}/{len(queries)}; failed: {failed or 'none'}")
    return 1 if failed else 0


# Name -> (base method, RankConfig overrides, parse source). The extra rows are our own
# simplified variants: EMO = emotion-only matching, NODECAY = broader expansion without weighting, NOLLM = our method when no LLM is available.
VARIANTS = {
    "B0": ("B0", {}, "llm"), "B1": ("B1", {}, "llm"), "B2": ("B2", {}, "llm"),
    "B3": ("B3", {}, "llm"), "M": ("M", {}, "llm"),
    "EMO": ("M", {}, "emotion_only"),
    "NODECAY": ("M", {"decay": 1.0}, "llm"),
    "NOLLM": ("M", {}, "linker"),
}


def nearest_emotion(engine, text: str) -> list[str]:
    """The emotion concept closest to the query text (no threshold): a stand-in for an affect predictor."""
    lk = engine.linker
    idx = [i for i, c in enumerate(lk.concepts) if c.type == "Emotion"]
    if not idx:
        return []
    sims = lk.vecs @ engine.encoder.encode_query(text)
    return [lk.concepts[max(idx, key=lambda i: sims[i])].id]


def variant_query(kind: str, parsed: QueryConcepts, linked: QueryConcepts,
                  fallback_emotion: list[str] | None = None) -> tuple[QueryConcepts, bool]:
    """Returns the query concepts for a variant and whether the graph part should run.

    EMO matches on emotion alone, like choosing a reaction GIF by its affect. Requests rarely name a
    feeling, so when the parse has none the closest emotion concept is used; EMO therefore always
    ranks by emotion and never silently turns into B1."""
    if kind == "linker":
        return linked, True
    if kind == "emotion_only":
        emotions = parsed.emotion_ids or (fallback_emotion or [])
        q = QueryConcepts(emotion_ids=emotions, semantic_query=parsed.semantic_query)
        return q, bool(q.emotion_ids)
    return parsed, True


def write_rate_page(path: Path, page: list[dict], key: str, filename: str, heading: str) -> None:
    html_text = (RATE_PAGE.replace("__KEY__", key).replace("__FILE__", filename).replace("__HEAD__", heading)
                 .replace("__DATA__", json.dumps(page, ensure_ascii=False).replace("</", "<\\/")))
    path.write_text(html_text, encoding="utf-8")


def cmd_run(args) -> int:
    import dataclasses
    queries = load_queries(args.split)
    parsed_all = json.loads(PARSED.read_text(encoding="utf-8"))
    linked_all = json.loads(LINKED.read_text(encoding="utf-8")) if LINKED.exists() else {}
    engine = make_engine()
    for q in queries:                      # validate parses before running anything
        if q["query_id"] not in parsed_all:
            raise SystemExit(f"no cached parse for {q['query_id']} in {PARSED.name}")
        p = QueryConcepts(**parsed_all[q["query_id"]])
        for f in ("situation", "intent", "emotion"):
            bad = [c for c in p.concepts(f) if c not in engine.concepts]
            if bad:
                raise SystemExit(f"{q['query_id']}: unknown concept ids {bad}")

    methods = args.methods.split(",")
    base_cfg = engine.cfg
    rankings: dict[str, dict[str, list[str]]] = {m: {} for m in methods}
    details: dict[str, dict[str, list[dict]]] = {m: {} for m in methods}
    for q in queries:
        parsed = QueryConcepts(**parsed_all[q["query_id"]])
        linked = QueryConcepts(**linked_all.get(q["query_id"], {}))
        emo = nearest_emotion(engine, q["text"]) if "EMO" in methods and not parsed.emotion_ids else []
        for m in methods:
            base, overrides, kind = VARIANTS[m]
            qc, graph_ok = variant_query(kind, parsed, linked, emo)
            engine.cfg = dataclasses.replace(base_cfg, **overrides)
            res = engine.search(q["text"], method=base if graph_ok else "B1", parsed=qc, top_k=args.k)
            rankings[m][q["query_id"]] = [r["meme"]["id"] for r in res["results"]]
            details[m][q["query_id"]] = [
                dict(meme=r["meme"]["id"], usage=r["best_usage"]["id"], score=r["score"],
                     sem=r["semantic_score"], kg=r["graph_score"], match=r["match"]["kind"],
                     paths=[p["nodes"] for p in r["knowledge_paths"]])
                for r in res["results"]]
    engine.cfg = base_cfg

    out = ROOT / "results" / args.split
    out.mkdir(parents=True, exist_ok=True)
    # merged, de-duplicated pool per query; memes shuffled, pair ids carry no method information
    rng = random.Random(args.seed)
    rows = []
    for q in queries:
        memes = []
        for m in methods:
            for mid in rankings[m][q["query_id"]][: args.k]:
                if mid not in memes:
                    memes.append(mid)
        rng.shuffle(memes)
        rows += [dict(query_id=q["query_id"], query_text=q["text"], meme_id=mid,
                      image_path=engine.memes[mid].image_path) for mid in memes]
    for i, r in enumerate(rows, 1):
        r["pair_id"] = f"P{i:04d}"
    if (out / "pool.csv").exists() and any(out.glob("ratings_*.csv")):
        def mapping(records):
            return sorted((r["pair_id"], r["query_id"], r["meme_id"]) for r in records)

        with open(out / "pool.csv", encoding="utf-8", newline="") as f:
            if mapping(csv.DictReader(f)) != mapping(rows):
                raise SystemExit(f"Pool changed in {out}. Existing ratings would no longer map to the "
                                 "same pairs. Archive the split directory before rerunning.")

    (out / "rankings.json").write_text(json.dumps(dict(
        config=dict(k=args.k, alpha=engine.cfg.alpha, decay=engine.cfg.decay, max_hops=engine.cfg.max_hops, facet_weights=engine.cfg.facet_weights,
                    target_penalty=engine.cfg.target_penalty,
                    methods=methods, parsed_file=PARSED.name),
        rankings=rankings, details=details), ensure_ascii=False, indent=1), encoding="utf-8")

    with open(out / "pool.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["pair_id", "query_id", "query_text", "meme_id", "image_path"])
        w.writeheader()
        w.writerows(rows)
    page = [dict(id=r["pair_id"], q=r["query_id"], text=r["query_text"], img="../../" + r["image_path"],
                 title=engine.memes[r["meme_id"]].title) for r in rows]
    write_rate_page(out / "rate.html", page, "memegraph-rate-v1", "ratings_rater1.csv",
                    "梗圖評分（不顯示是哪個方法推薦的）")
    print(f"{len(queries)} queries x {len(methods)} methods -> {len(rows)} pairs in {out.relative_to(ROOT)}")
    return 0


NAMES = {   # plain-language names used in reports and slides
    "B0": "純文字搜尋（傳統 RAG）", "B1": "先讓 LLM 理解查詢", "B2": "標籤掛在梗圖上",
    "B3": "標籤掛在用法上", "M": "再往上找相近情境（完整 GraphRAG）",
    "EMO": "只比情緒", "NODECAY": "往上找但不打折", "NOLLM": "完整方法但不用 LLM",
}
CAT_NAMES = {"explicit": "明確型", "implicit": "隱含型", "pair": "成對反轉", "multihop": "多跳"}


def read_grades(path: Path) -> dict[str, int]:
    """pair_id -> grade (0 不合適, 1 普通, 2 合適). Blank rows are skipped."""
    with open(path, encoding="utf-8", newline="") as f:
        out = {}
        for r in csv.DictReader(f):
            g = (r.get("grade") or "").strip()
            if g:
                if g not in {"0", "1", "2"}:
                    raise SystemExit(f"{path.name} {r['pair_id']}: grade must be 0, 1 or 2, got {g!r}")
                out[r["pair_id"]] = int(g)
    return out


def query_metrics(ranked: list[str], grades: dict[str, int], k: int) -> dict:
    top = ranked[:k]
    g = [grades.get(m) for m in top]
    rated = [x for x in g if x is not None]
    first = next((i + 1 for i, x in enumerate(g) if x == 2), None)
    return dict(
        good=sum(x == 2 for x in rated),                 # 合適的張數
        usable=sum(x >= 1 for x in rated),               # 合適或普通
        bad=sum(x == 0 for x in rated),                  # 不合適
        shown=len(top), rated=len(rated),
        top1_good=bool(g and g[0] == 2),
        first_good=first,
    )


def summarise(rows: list[dict], k: int) -> dict:
    n = len(rows)
    shown = sum(r["shown"] for r in rows) or 1
    return dict(
        n=n,
        good_per_query=sum(r["good"] for r in rows) / n,
        usable_per_query=sum(r["usable"] for r in rows) / n,
        bad_share=sum(r["bad"] for r in rows) / shown,
        top1_good_share=sum(r["top1_good"] for r in rows) / n,
        mean_first_good=sum(r["first_good"] or (k + 1) for r in rows) / n,
        no_good_share=sum(r["first_good"] is None for r in rows) / n,
    )


def parse_accuracy(queries: list[dict], parses: dict) -> dict:
    """Did the parser find the gold intent / situation / target? (gold written before any run)."""
    from memegraph.dataio import Dataset, DATA
    ds = Dataset.load(DATA).approved()
    near = {}
    for r in ds.relations:
        near.setdefault(r.source_id, set()).add(r.target_id)
        near.setdefault(r.target_id, set()).add(r.source_id)
    hit = dict(intent=0, intent_within_gold=0, situation=0, situation_near=0, target=0)
    n = 0
    any_target = False
    for q in queries:
        if not q.get("gold_intent") or q["query_id"] not in parses:
            continue
        p = QueryConcepts(**parses[q["query_id"]])
        gi, gs = set(q["gold_intent"].split("|")), set(q["gold_situation"].split("|"))
        n += 1
        hit["intent"] += bool(gi & set(p.intent_ids))
        # stricter: every predicted intent is one of the acceptable gold intents (no extra intents)
        hit["intent_within_gold"] += bool(p.intent_ids) and set(p.intent_ids) <= gi
        hit["situation"] += bool(gs & set(p.situation_ids))
        hit["situation_near"] += bool((gs | set().union(*(near.get(x, set()) for x in gs))) & set(p.situation_ids))
        hit["target"] += (p.target or "") == q["gold_target"]
        any_target = any_target or bool(p.target)
    if not n:
        return {"n": 0}
    out = {k: v / n for k, v in hit.items()} | {"n": n}
    if not any_target:                       # this parser never decides the target (the linker): not 0%, just absent
        out["target"] = None
    return out


def cmd_score(args) -> int:
    out = ROOT / "results" / args.split
    data = json.loads((out / "rankings.json").read_text(encoding="utf-8"))
    rankings, k = data["rankings"], data["config"]["k"]
    with open(out / "pool.csv", encoding="utf-8", newline="") as f:
        pool = list(csv.DictReader(f))
    ratings = out / "ratings_rater1.csv"
    by_pair = read_grades(ratings) if ratings.exists() else {}
    missing = [p["pair_id"] for p in pool if p["pair_id"] not in by_pair]
    if missing:
        raise SystemExit(f"{len(missing)} of {len(pool)} pairs unrated in {ratings.name}, "
                         f"including {', '.join(missing[:5])}. Complete ratings before scoring.")
    grades: dict[str, dict[str, int]] = {}
    for p in pool:
        grades.setdefault(p["query_id"], {})[p["meme_id"]] = by_pair[p["pair_id"]]

    queries = load_queries(args.split)
    cats = {q["query_id"]: q["category"] for q in queries}
    qids = [q["query_id"] for q in queries if q["query_id"] in next(iter(rankings.values()))]
    per = {m: {q: query_metrics(rankings[m][q], grades.get(q, {}), k) for q in qids} for m in rankings}

    metrics = dict(
        k=k, rated_pairs=len(pool), total_pairs=len(pool), method_names=NAMES,
        overall={m: summarise(list(per[m].values()), k) for m in rankings},
        by_category={c: {m: summarise([per[m][q] for q in qids if cats[q] == c], k) for m in rankings}
                     for c in CAT_NAMES if any(cats[q] == c for q in qids)},
        comparisons={},
        parse_accuracy=dict(
            llm=parse_accuracy(queries, json.loads(PARSED.read_text(encoding="utf-8"))),
            no_llm=parse_accuracy(queries, json.loads(LINKED.read_text(encoding="utf-8")) if LINKED.exists() else {})),
    )
    pairs = [("M", "B0"), ("M", "B1"), ("M", "B2"), ("B1", "B0"), ("B2", "B1"), ("B3", "B2"), ("M", "B3"), ("M", "EMO"), ("M", "NODECAY"),
             ("M", "NOLLM")]
    for a, b in pairs:
        if a in rankings and b in rankings:
            mean, lo, hi = paired_bootstrap([per[a][q]["good"] for q in qids], [per[b][q]["good"] for q in qids])
            metrics["comparisons"][f"{a}-{b}"] = dict(good_diff=mean, ci95=[lo, hi], stable=lo > 0 or hi < 0)
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(out / "per_query.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["query_id", "category", "text"] + [f"{m}_good" for m in rankings] + [f"{m}_bad" for m in rankings])
        texts = {q["query_id"]: q["text"] for q in queries}
        for q in qids:
            w.writerow([q, cats[q], texts[q]] + [per[m][q]["good"] for m in rankings] + [per[m][q]["bad"] for m in rankings])
    (out / "metrics.md").write_text(metrics_markdown(metrics), encoding="utf-8")
    print(metrics_markdown(metrics))
    return 0


def metrics_markdown(m: dict) -> str:
    k = m["k"]
    L = [f"# 評估結果（{m['rated_pairs']}/{m['total_pairs']} 組已評分）", "",
         f"每題每個方法看前 {k} 名。評分由人工盲評（看不到是哪個方法推薦的）：2 合適、1 普通、0 不合適。"
         f"前 {k} 名都沒有合適圖時，「第一張合適圖的名次」記為 {k + 1}。", "",
         f"| 方法 | 前 {k} 名中合適幾張 | 第 1 名就合適 | 推了不合適的比例 | 第一張合適圖的平均名次 |",
         "| --- | ---: | ---: | ---: | ---: |"]
    for meth, s in m["overall"].items():
        L.append(f"| {NAMES.get(meth, meth)} | {s['good_per_query']:.2f} | {s['top1_good_share']:.0%} | "
                 f"{s['bad_share']:.0%} | {s['mean_first_good']:.2f} |")
    L += ["", "## 各類題目：前 5 名中合適幾張", "", "題數少於 10 的類別（多跳 5 題）只供參考，不下結論；看個別題目請用 per_query.csv。", "", "| 方法 | " + " | ".join(CAT_NAMES[c] + f"（{list(v.values())[0]['n']} 題）" for c, v in m["by_category"].items()) + " |",
          "| --- |" + " ---: |" * len(m["by_category"])]
    for meth in m["overall"]:
        L.append(f"| {NAMES.get(meth, meth)} | " + " | ".join(f"{v[meth]['good_per_query']:.2f}" for v in m["by_category"].values()) + " |")
    L += ["", "## 兩兩比較：前 5 名中合適張數的差距", "",
          "差距用重抽樣（bootstrap）估 95% 範圍；範圍不跨過 0 才算「差距穩定」。", "",
          "| 比較 | 平均多幾張 | 95% 範圍 | 結論 |", "| --- | ---: | --- | --- |"]
    for name, c in m["comparisons"].items():
        a, b = name.split("-")
        L.append(f"| {NAMES.get(a, a)} vs {NAMES.get(b, b)} | {c['good_diff']:+.2f} | "
                 f"{c['ci95'][0]:+.2f} ～ {c['ci95'][1]:+.2f} | {'沒有差距' if c['ci95'] == [0, 0] or c['ci95'] == [0.0, 0.0] else ('差距穩定' if c['stable'] else '差距不穩定')} |")
    pa = m["parse_accuracy"]
    if pa["llm"].get("n"):
        L += ["", "## 查詢理解（和事先寫好的標準答案比）", "",
              "「命中」＝預測的概念中至少一個在標準答案裡；標準答案可以列出多個可接受的意圖或情境。", "",
              "| 解析方式 | 意圖命中 | 預測意圖都在可接受答案內 | 情境命中 | 情境命中或差一層 | 對象正確 |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for key, label in (("llm", "LLM 解析"), ("no_llm", "不用 LLM（文字相似度）")):
            r = pa[key]
            if r.get("n"):
                L.append(f"| {label} | {r['intent']:.0%} | {r.get('intent_within_gold', 0):.0%} | {r['situation']:.0%} | {r['situation_near']:.0%} | {'不判斷' if r['target'] is None else format(r['target'], '.0%')} |")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("parse")
    pa.add_argument("--split", default="test")
    pa.add_argument("--force", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--split", default="test")
    r.add_argument("--methods", default="B0,B1,B2,B3,M,EMO,NODECAY,NOLLM")
    r.add_argument("--k", type=int, default=5)
    r.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("score")
    s.add_argument("--split", default="test")
    gd = sub.add_parser("gold")
    gd.add_argument("--split", default="test")
    gd.add_argument("--apply", type=Path, help="gold_edits.json downloaded from gold_review.html")
    args = ap.parse_args()
    if args.cmd == "gold" and args.apply:
        changed = apply_gold_edits(args.apply)
        print(f"updated {len(changed)} questions: {', '.join(changed) or 'none'}")
        args.apply = None
    return dict(parse=cmd_parse, run=cmd_run, score=cmd_score, gold=cmd_gold)[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
