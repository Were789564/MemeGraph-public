"""Generate the read-only Guided Demo evidence using the published experiments."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.graph_insights import Dataset, DATA, build_graph, holdout_test, meme_profiles, suggest
from scripts.graph_ml import centrality_rows


def build():
    ds = Dataset.load(DATA).approved()
    results = ROOT / 'results/graph_ml'
    report = json.loads((results / 'insights.json').read_text())
    communities = json.loads((results / 'communities.json').read_text())
    graph = build_graph(ds)
    with (DATA / 'concepts_en.csv').open() as f:
        en = {r['id']: r['name_en'] for r in csv.DictReader(f)}
    names = {c.id: [c.name, en[c.id]] for c in ds.concepts}
    groups = []
    for c in communities['communities']:
        ids = c['member_ids']
        sub = graph.subgraph(ids)
        pos = nx.spring_layout(sub, seed=communities['seed'], iterations=90)
        groups.append(dict(id=c['id'], intent=c['top_intents'][0]['id'], memes=c['meme_ids'],
                           points=[[round(float(x), 3) for x in pos[n]] for n in ids],
                           edges=[[ids.index(a), ids.index(b)] for a,b in sub.edges]))
    assert set().union(*(set(c['member_ids']) for c in communities['communities'])) == set(graph)
    bridges = []
    for row in centrality_rows(graph):
        if row['metric'] != 'betweenness':
            continue
        node = row['id']
        # Show a real shortest path in the same undirected projection as betweenness.
        endpoints = sorted(n for n in graph[node] if n.startswith('U'))
        pairs = [(a,b) for a in endpoints for b in endpoints if a < b and a[:4]!=b[:4]
                 and nx.shortest_path_length(graph,a,b)==2]
        if pairs:
            a,b = pairs[0]
            by_id = {u.id:u.meme_id for u in ds.usages}
            bridges.append(dict(id=node,value=round(row['value'],3),usages=[a,b],
                                memes=[by_id[a],by_id[b]]))
        if len(bridges)==2:
            break
    roles, sits = meme_profiles(ds)
    ids = sorted(c.id for c in ds.concepts if c.type=='Situation' and c.expandable)
    pool = {m:s.intersection(ids) for m,s in sits.items()}
    freq = Counter(s for ss in pool.values() for s in ss)
    trials=[]
    for m in sorted(pool):
        for hidden in sorted(pool[m]):
            if freq[hidden] < 2:
                continue
            ranked,_,_ = suggest(m,roles,pool,ids,hide=hidden)
            trials.append(dict(meme=m,hidden=hidden,rank=ranked.index(hidden)+1,top=ranked[:10]))
    metrics=holdout_test(ds)
    assert metrics==report['holdout'] and len(trials)==metrics['trials']
    assert sum(x['rank']<=10 for x in trials)/len(trials)==metrics['hit_rate']
    candidate=next(x for x in report['suggestions'] if x['meme']=='M115')
    ranked,_,why=suggest('M115',roles,pool,ids)
    assert ranked[0]==candidate['situation']=='S009' and 'S009' not in pool['M115']
    assert [p['meme'] for p in candidate['because']]==[m for _,m in sorted(why['S009'],reverse=True)[:2]]
    assert next(t['rank'] for t in trials if t['meme']=='M146' and t['hidden']=='S009')==1
    return dict(images={m.id:'/'+m.image_path for m in ds.memes},names=names,groups=groups,bridges=bridges,trials=trials,metrics=metrics,
                situations=ids,profiles={m:dict(role=sorted(roles[m]),known=sorted(pool[m])) for m in sorted(pool)},
                example=candidate)


if __name__=='__main__':
    out=ROOT/'web/public/demo/discovery.json'
    data=build()
    out.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    print(len(data['trials']),data['bridges'],data['example'])
