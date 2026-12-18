# MemeGraph

English | [中文完整說明](README.zh-TW.md)

MemeGraph recommends Taiwanese reaction memes for a chat situation and shows the knowledge-graph paths behind each recommendation. You describe what happened and what you want to say ("朋友考試考砸了，想安慰他"); the system parses the situation, intent, emotion and target, walks an ontology-guided knowledge graph, and explains why each meme fits. Built for the course *Data Mining and Knowledge Discovery* (115-1).

> **Public version.** Meme images are not included (image rights are not cleared), so the website shows an “Image not included” placeholder; titles, meanings, usages, source links and all graph data are here. Raw LLM extraction files, review records and course-internal documents are also left out. Everything runs from the supplied `data/` snapshot.

## Where to find what

| Topic | Where |
| --- | --- |
| Problem and contributions | [Problem](#problem-and-questions), [Contributions](#contributions), [Related work](#related-work) |
| Dataset | [Dataset](#dataset), [results/stats/kg_stats.md](results/stats/kg_stats.md), [data/curation.csv](data/curation.csv) |
| Ontology design and diagram | [Ontology](#ontology), [docs/ontology_design.md](docs/ontology_design.md), [ontology/memegraph.ttl](ontology/memegraph.ttl), [docs/figures/ontology.png](docs/figures/ontology.png) |
| Architecture, extraction and concept mapping | [System](#system), [docs/figures/architecture.png](docs/figures/architecture.png), [prompts/](prompts/) |
| Graph storage and queries | [Storage and queries](#storage-and-queries), [results/neo4j/cypher_examples.md](results/neo4j/cypher_examples.md), [results/owl/sparql_examples.md](results/owl/sparql_examples.md) |
| GraphRAG search and multi-hop paths | [GraphRAG](#graphrag), [Run the demo](#run-the-demo) |
| Vector search vs GraphRAG: 40 rated queries, 5 worked questions | [Comparison](#traditional-rag-vs-graphrag), [results/compare/compare5.md](results/compare/compare5.md) |
| Graph analysis and findings | [Graph ML](#graph-ml-and-discovered-knowledge), [results/graph_ml/](results/graph_ml/) |
| OWL reasoning | [results/owl/reasoning.md](results/owl/reasoning.md) |
| Reproducing the results | [docs/reproduce.md](docs/reproduce.md), [Reproduce](#reproduce-analysis-and-checks) |
| Website: visual and explained results | [Run the demo](#run-the-demo): concept map, situation hierarchy, recommendation paths, score breakdown, side-by-side RAG comparison, step-through OWL reasoning, community view; Chinese / English interface |

## Problem and questions

People in Taiwan often reply in chat (LINE, Instagram, Discord) with a reaction meme. When they look for one, they think of a *situation* ("my friend failed an exam and I want to comfort him"), not the caption. Keyword search only matches caption text, and vector search cannot tell "same situation, different intent": the same exam meme can mock yourself or comfort a friend.

Questions the KG should answer or reveal:

1. Given a chat situation, which memes fit what happened, what the user wants to do, how they feel, and who the meme is aimed at?
2. Can a situation with no directly labelled meme (for example *poor performance at work*) still find usable memes through the concept hierarchy?
3. In which other situations can a given meme be used?
4. How are Taiwanese reaction memes organised by use: which communicative intents are central, and which are missing?

## Contributions

1. **Ontology:** an OWL 2 RL ontology for Taiwanese reaction memes in which a `Usage` node (n-ary relation) ties a meme to a situation, intent, emotion and target. It has 6 core classes, 9 defined classes (7 by intent or situation, 2 by target), 11 object and 5 data properties, and 5 kinds of rules, aligned with SKOS, schema.org and Wikidata ([design and mapping](docs/ontology_design.md), [diagram](docs/figures/ontology.png)).
2. **Knowledge graph:** an ontology-guided pipeline (vision-LLM extraction, concept mapping and entity resolution, human review) that turns 178 collected memes into a KG of 109 memes, 124 usages and 92 concepts: 325 nodes and 518 edges. In review, 124 of 126 usages and 33 of 36 proposed hierarchy relations were accepted; a second check rejected 3 relations that were not true broader links (an acceptance rate by our own team, not an accuracy). There is no second, independent annotator.
3. **GraphRAG:** a recommender that combines LLM query parsing, usage-level concept matching, multi-hop reasoning over the concept hierarchy, semantic similarity and path-grounded LLM explanations. On 40 test queries rated blind, 2.58 of its top 5 memes are suitable against 1.85 for text search (difference +0.72, 95% range +0.28 to +1.15); it has no measurable gain over tags attached to the meme. A 5-question walk-through shows where it helps and fails ([comparison](results/compare/compare5.md)).
4. **Knowledge discovery:** centrality and Louvain communities show that usages in the same community share an intent more often than in shuffled graphs (situations also play a part), many paths between communities pass through self-mockery and roasting, and positive uses such as comfort and thanks are a gap; similar memes predict new usages for review ([graph ML results](results/graph_ml/)).
5. **Openness:** a web demo with path visualisation, Neo4j/Cypher and RDF/SPARQL examples, and an export script that releases the ontology, code and text data without images ([scripts/export_public.py](scripts/export_public.py)).

## Related work

We extend the line of two papers.

**SimMeme** (Milo et al., 2019) is the closest earlier system and our main point of reference. It also asks how to find the right meme for a situation when similar pictures or captions can carry different intents, and it answers with a graph: memes, tags, visual and textual similarity, and a semantic ontology (WordNet) in one network. We keep the idea of a graph plus an ontology and change what the graph records:

| SimMeme | MemeGraph |
| --- | --- |
| Tags (English nouns such as *Baby*, *Spoon*) are linked to the meme | Each way of using a meme is its own `Usage` node with a situation, intent, emotion and target |
| General taxonomy from WordNet (*Baby* is a *Person*) | A reviewed hierarchy of chat situations for Taiwanese memes (剛分手 → 感情不順) |
| Query by keywords, an image, or both | Query by one sentence; an LLM parses situation, intent, emotion and target |
| SimRank-style similarity with a decay factor of 0.6 per step | Direct facet matching; each broader step counts ×0.8, at most 2 steps |
| Explanation shows tags, similarity scores and tag relations; a natural-language version is left as future work | One-sentence explanation written from the knowledge path, with a full / partial match label |

**MemeMatch** (Le et al., 2026) shows that searching memes *by use* is a current direction: about 301K English memes with automatic labels from 28 usage types, and an LLM that parses topic and usage from the request. It retrieves with embeddings and has no knowledge graph; its usage labels are zero-shot predictions. Ours is small (109 memes) but in Taiwanese Mandarin, graph-based, and reviewed by people.

So the gap we address is between the two: a graph that records *when and why to use a meme*, not only what it shows. We have not run either system, and the collections and questions differ, so we do not claim to outperform them.

**RAG and GraphRAG.** Traditional RAG finds text that is similar to the question; it is our baseline B0. Document-style GraphRAG builds a graph from text to answer or summarise; our graph is constrained by an ontology, reviewed by people, and used to recommend.

**Comparison systems.** All run on the same 40 test questions. They are our own simple variants, each with one idea removed or changed, not re-implementations of published systems:

| System | What it does | What the comparison tests |
| --- | --- | --- |
| B0 | text search only | the graph and the LLM together |
| B1 | text search on the LLM-rewritten request | matching concepts on the graph |
| B2 | concept tags on the meme, no `Usage` node, no broader steps | `Usage` node and broader steps |
| B3 | tags on each usage, no broader steps | broader steps |
| EMO | emotion only (the query's emotion, or the closest emotion concept when none is stated) | situation and intent |
| NODECAY | broader steps without the ×0.8 weight | weighting the steps |

NOLLM (the full method with the embedding linker instead of the LLM parser) shows what remains without an LLM; it loses the LLM rewrite and the target decision as well, so it is not a single-factor ablation. B0 is vector search over usage text, which already contains the situation, intent and emotion words; what it lacks is explicit concept matching on the graph. The evaluation compares retrieval rankings, not generated answers.

What is new: a usage-centred meme ontology. It keeps different uses of the same image apart for reasoning and explanation, and the situation hierarchy reaches memes that nobody tagged for the exact case. Neither has shown a measurable ranking gain on our 40 questions ([results](#traditional-rag-vs-graphrag)).

## Dataset

| Item | Value |
| --- | --- |
| Sources | memes.tw (allowed API only, per robots.txt) 87, TWmeme 63, 台灣迷因圖鑑 28: 178 memes |
| Cleaning | 109 kept (78 / 23 / 8); 69 dropped with a reason each in [data/curation.csv](data/curation.csv): needs anime/game background, video still without subtitles, multi-panel comic, unclear meaning, too specific, or unsuitable for class |
| Extraction | A vision LLM extracts 1–2 usages per meme (Claude 20, Codex 89; model and prompt version stored per file); people reviewed every usage |
| Usages | 124 (94 memes with one usage, 15 with two); target: self 57, other 49, event 18 |
| Concepts | 92 (situation 56, intent 21, emotion 15) and 33 BROADER edges; share of concepts used by ≥2 memes: situation 62%, intent 81%, emotion 80% |
| Graph | 325 nodes, 518 edges |

More EDA (degree, tone and source distributions) is in [results/stats/kg_stats.md](results/stats/kg_stats.md).

Known limitations: the dataset is small and skewed towards popular memes; positive uses are rare (comfort 7 usages, thanks 4); usages reflect the team's reading despite review, with no inter-annotator agreement; image rights are unresolved, so images are not released.

## Ontology

Full design, rationale and mapping: [docs/ontology_design.md](docs/ontology_design.md). Diagram:

![Ontology](docs/figures/ontology.png)

- **Classes and hierarchy:** `Meme ⊑ schema:ImageObject`; `Usage` (one use of a meme, an n-ary relation); `Concept ⊑ skos:Concept` with disjoint subclasses `Situation`, `Intent`, `Emotion`; 9 defined classes such as `SetbackMeme ⊑ Meme`. Situations also form a concept hierarchy through `broader` (考試表現不佳 → 學業表現不佳 → 表現不佳 → 遭遇挫折).
- **Properties (domain → range):** `hasUsage` Meme → Usage; `inSituation` Usage → Situation; `hasIntent` Usage → Intent; `expressesEmotion` Usage → Emotion; `broader` Concept → Concept; data properties `target` (self / other / event), `tone`, `description`, `title`, `sourceUrl`.
- **Rules:** C1 disjoint classes; R1 `broader` is transitive; R2 `inSituation ∘ broader ⊑ inBroaderSituation`; R3 `hasUsage ∘ relevantSituation ⊑ fitsSituation`; D1 defined classes such as `SetbackMeme ≡ ∃fitsSituation.SetbackSituation`.
- **Inferred fact:** M123 「讀了書，成績還是一樣爛」 is a `SetbackMeme`. Nothing in the data says so. Its usage is labelled 考試表現不佳, three broader steps below 遭遇挫折: R1 (transitivity) gives 考試表現不佳 broader 遭遇挫折, so the defined class makes it a `SetbackSituation`; R3 gives M123 fitsSituation 考試表現不佳, and the defined class `SetbackMeme` follows. R1 is required here because a property chain climbs only one step; R2 is not needed for this classification ([step-by-step table](results/owl/reasoning.md)). The owlrl reasoner adds 1,223 facts to 1,997 asserted triples and reports no inconsistency; a deliberately wrong fact is detected. The build also cross-checks the two hierarchy implementations: using the same Python function that retrieval uses to climb the hierarchy, all 65 (usage, broader situation) pairs within two steps of a usage's situation are also entailed by the reasoner (this checks that both agree on the hierarchy; retrieval climbs from the query's situation, so it does not verify each recommendation); the 24 the reasoner adds beyond those are the root 遭遇挫折, which retrieval deliberately does not expand (graded hops need hop counts, which a transitive closure does not keep) ([reasoning output](results/owl/reasoning.md)).
- **Reuse:** SKOS (concepts, labels, hierarchy), schema.org (`ImageObject`, `name`, `url`), Wikidata (meme, reaction image, emotion, speech act and 8 emotions, in [ontology/alignment.csv](ontology/alignment.csv)), the W3C n-ary relation pattern. Added by us: `Usage`, the Taiwanese situation and intent vocabularies, the situation hierarchy, property chains and defined classes.
- **Ontology → KG mapping:** `metadata.csv` rows become `Meme` instances; each extracted usage becomes a `Usage`; free-text labels are mapped to concept instances; `relations.csv` gives `broader`. The full field-by-field table is in [docs/ontology_design.md §5](docs/ontology_design.md).

## System

![Architecture](docs/figures/architecture.png)

**Ontology-guided construction.** The extraction prompt ([prompts/extract_v2.md](prompts/extract_v2.md)) asks a vision LLM for usages shaped by the ontology: description, situation, intent, emotion, target, tone and evidence. Free-text labels are mapped onto the concept vocabulary ([prompts/map_v1.md](prompts/map_v1.md)), and new BROADER links are proposed ([prompts/relations_v1.md](prompts/relations_v1.md)). People review every usage and relation before it enters the graph.

**Entity resolution.** New labels are matched to existing concepts by name and alias; synonyms are merged (for example three wordings of "suspicious claim" become one situation plus the intent 質疑), and the rest become new concepts with aliases and definitions. Mapping is facet-aware, so a label can only resolve to a concept of the same kind (situation, intent or emotion).

### Storage and queries

The same model is stored in two forms with identical counts (325 nodes, 518 edges):

- **Neo4j AuraDB** (labels = classes, relationship types = object properties), loaded by `memegraph/load_neo4j.py`. Five Cypher examples with real outputs, including a BROADER walk up to 遭遇挫折: [results/neo4j/cypher_examples.md](results/neo4j/cypher_examples.md). Retrieval on Neo4j and on the in-memory graph gives identical results (`scripts/check_backend_parity.py`).
- **RDF/OWL**, built and reasoned by `scripts/build_owl.py`. Four SPARQL examples (inferred class, hierarchy query, one meme with two intents, SKOS alias lookup) return 0 rows on asserted facts and 23 / 14 / 2 / 3 rows after reasoning: [results/owl/sparql_examples.md](results/owl/sparql_examples.md).

### GraphRAG

1. **Parse:** an LLM maps the query to concept IDs (at most 2 per facet) and a target; if no LLM is available, E5 similarity links the query to concepts.
2. **Graph match:** usages are scored by the concepts they share with the query. Situation matches may climb at most 2 BROADER hops (×0.8 per hop). Facet weights: intent 0.6, situation 0.4, emotion 0.2; a different target (self / other) multiplies by 0.7.
3. **Rank:** final score = 0.5 × semantic (multilingual E5, Wang et al., 2024, over usage text) + 0.5 × graph; each meme keeps its best usage.
4. **Explain:** the LLM writes a one-sentence reason for the top 5 from their knowledge paths; otherwise a template reason is used. The prompt states which facets matched, so a meme that fits only partly (for example the intent but not the situation) is described as a partial fit instead of being rationalised. Each result also carries its score breakdown (semantic, graph, per-facet matches and hops) and a match kind: full, partial or wording only.

Multi-hop example: 「作業寫到半夜還是寫不出來，想自嘲」 (test query T32) ranks 「讀書道理我都懂，我就是寫不出來」 first through 學業表現不佳 → 表現不佳 → usage → meme; without the broader step it is not in the top 5, and it was rated suitable. Climbing two steps: 「我考試考砸了，想自嘲」 (T19) moves the same meme from 5th to 3rd through 考試表現不佳 → 學業表現不佳 → 表現不佳 (rated suitable). Over-generalisation: 「我打遊戲一直輸，想自嘲」 (T27) puts the same study meme first through 遊戲表現不佳 → 表現不佳, and it was rated unsuitable.

## Traditional RAG vs GraphRAG

**Main evaluation (40 queries, 423 blind ratings).** Test queries T01–T40 in [queries/queries.csv](queries/queries.csv): 13 explicit, 10 implicit, 12 paired (same event, different target or intent) and 5 multi-hop, each with a gold situation, intent and target. Questions and gold labels were drafted with an AI assistant before any run and are checked by a team member with `run_experiment.py gold`; 30 of 40 questions name the intent ("想自嘲"), which favours methods that parse the request, so the 10 implicit questions are the fairest comparison with text search. Eight variants (B0, B1, B2, B3, M, EMO, NODECAY, NOLLM) share one LLM parse; their top 5 are pooled, de-duplicated, shuffled and rated blind by one team member (2 suitable, 1 so-so, 0 unsuitable). No AI judge. Reported: suitable memes in the top 5, top-1 suitable, share of unsuitable picks, rank of the first suitable meme, per query type (the 5 multi-hop questions only as cases), paired bootstrap 95% intervals and how often the parse hits the gold labels. `scripts/run_experiment.py score` writes the results to [results/test/metrics.md](results/test/metrics.md). The `match` labels stored in `results/test/rankings.json` predate the later match-label fix (a different target now gives a partial match); the rater never saw them, and the rankings and scores are unchanged.

| System | Suitable in top 5 | Top-1 suitable | Unsuitable share | Full method minus this system (95% range) |
| --- | ---: | ---: | ---: | --- |
| B0 text search | 1.85 | 57% | 53% | **+0.72** (+0.28 to +1.15) |
| B1 + LLM rewrite | 2.00 | 55% | 51% | **+0.57** (+0.15 to +0.97) |
| B2 + concept tags on the meme | 2.55 | 65% | 42% | +0.03 (−0.05 to +0.10) |
| B3 + tags on each usage | 2.50 | 65% | 42% | +0.07 (−0.03 to +0.17) |
| **M full method (+ broader situations)** | **2.58** | **68%** | **40%** | |
| EMO emotion only | 2.30 | 62% | 46% | +0.28 (−0.03 to +0.57) |
| NODECAY unweighted broader steps | 2.55 | 68% | 41% | +0.03 (0.00 to +0.07) |
| NOLLM full method without the LLM | 1.98 | 60% | 50% | **+0.60** (+0.28 to +0.95) |

Bold differences have a 95% range above 0.

**Why weight the broader steps (×0.8)?** A broader match is a less exact match, so it should score lower; SimMeme likewise discounts each step in its graph (decay factor 0.6). The value 0.8 is set by hand, not tuned. It changed the top 5 in 1 of 40 questions, so we treat it as a sensible default and not as a contribution.

- **Supported:** the full method beats text search, also on the 10 implicit questions (2.30 vs 1.10). The gain comes from matching concepts on the graph (B1 to B2: +0.55, +0.12 to +0.95) and from LLM parsing (the parsed intents include a gold intent in 100% of queries vs 68% without it; all parsed intents are acceptable in 92%).
- **Not supported on this data:** that usage-level tags, broader situations or the hop decay improve ranking, or that the full method clearly beats emotion-only matching. Broader steps cut both ways: in the 15 cases (13 queries) where the full method ranks a meme higher than B3 or brings it into the top 5, always through a broader step, the meme was rated suitable 7 times, so-so 2 times and unsuitable 6 times (memes pushed out are not counted; the net effect is M vs B3, +0.07, not stable). B2 and B3 can differ only for memes with two usages, and only 15 of 109 have two. The `Usage` node is justified here by modelling, reasoning and explanation, not by a measured ranking gain. On the 12 paired questions the full method and text search are close (2.92 vs 2.75).
- **Limits:** one rater, who is also an author; questions drafted with an AI assistant and checked by the team; paired questions share their event, so they are not independent; the bootstrap resamples whole questions; one small collection; we did not run SimMeme or MemeMatch.

**Earlier qualitative comparison (5 questions).** Same 5 questions to B0 (vector search over usage text) and M (full GraphRAG); 3 need multi-hop reasoning. Full tables, answers, paths and explanations: [results/compare/compare5.md](results/compare/compare5.md).

| Question | Multi-hop | Better | Why |
| --- | --- | --- | --- |
| Q1 期中考直接爆掉，想找一張圖嘲笑自己 | yes | GraphRAG | RAG's 2nd result (being called on in class) is only lexically close to "exam"; all GraphRAG top 3 are exam self-mockery, one found two BROADER hops up (考試表現不佳 → 學業表現不佳 → 表現不佳) |
| Q2 報告被老闆退件，想自嘲一下 | yes | Mixed | No meme is labelled 工作表現不佳; GraphRAG reaches one through the broader 表現不佳, which vector search cannot. Its 3rd result matches only the intent, and the LLM explanation still rationalises it |
| Q3 朋友考試考砸了，想安慰他 | no | GraphRAG | Same situation as Q1, opposite intent. RAG's 2nd and 3rd results are self-mockery memes that would mock the sad friend; intent 安慰 and target *other* make all GraphRAG top 3 comfort memes |
| Q4 朋友講了一個超扯的藉口，想吐槽他 | no | GraphRAG | RAG's 2nd and 3rd results only share sentence patterns; situation 遇到離譜言行 + intent 吐槽 finds three memes for talking back |
| Q5 「讀了書，成績還是一樣爛」 還能用在哪些情境？ (a relation query that starts from a meme) | yes | GraphRAG adds a view | RAG returns memes with similar text (mostly exams); GraphRAG walks meme → usage → concept → other memes and, through the meme's second use (teasing a friend), reaches roasting memes |

Traditional RAG fails mostly on lexical overlap with the wrong use. GraphRAG's weakness is sparse situations, where an intent-only match can be ranked and the LLM explanation may rationalise it.

## Graph ML and discovered knowledge

Method: the KG as an undirected graph (325 nodes, 518 edges; node and edge types are treated alike); degree and betweenness centrality of concepts; Louvain communities (Blondel et al., 2008; seed 42) give 12 communities ([results/graph_ml/](results/graph_ml/)).

1. **Usages in a community often share an intent, and that is not chance.** The 自嘲 community holds workplace unfairness, overload, wanting to give up and overspending together; the 抱怨 community spans going to work, exhaustion, missing the past and being criticised. Louvain depends on its random seed, so we group the real graph with 30 seeds: on average 57% of usages share their group's main intent (50–60%). Re-dealing the usage–concept links at random 100 times gives 41% (95% range 35–47%). Broader situations are above chance by the same factor (50% vs 35%), so intent and situation both shape the groups; we do not claim that one intent decides each community.
2. **吐槽 and 自嘲 are bridges** (betweenness 0.239 and 0.229): many shortest paths between groups pass through them. Ten memes have two uses with different intents, most often *self-mockery for yourself, roasting for others* (SPARQL example 3); the `Usage` node keeps which intent goes with which target, which a flat tag graph would blur.
3. **Positive uses are a gap.** 77 of 124 usages carry negative emotion; top intents are 自嘲 22, 抱怨 19, 吐槽 16, versus 安慰 7, 感謝 4, 祝賀 1. Positive communities sit at the edge of the network.
4. **New usages can be predicted from similar memes.** Memes used with the same intents and emotions probably fit each other's situations. Hiding one known situation of a meme, it comes back in the top 10 suggestions 63% of the time (Hits@10 on known links, not the accuracy of new suggestions) (most popular situations 39%, random 18%; 94 trials, the root situation excluded). Of the 12 top suggestions, a first check from titles and known usages finds 6 sensible, 4 doubtful and 2 wrong; none enter the KG without review ([results/graph_ml/insights.md](results/graph_ml/insights.md)).

Limitations and future work: 1 of the 12 communities has fewer than 5 memes; centrality on the tripartite graph depends on usage counts (a concept co-occurrence graph is an alternative); learned link prediction could be compared with the simple similar-meme method; more positive-use memes and the remaining emotion alignments are needed.

## Setup

Use Python 3.10+, Node.js 20+ with npm, and git. On macOS, Linux or WSL:

```bash
git clone https://github.com/Were789564/MemeGraph-public.git
cd MemeGraph-public
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
# Embedding stack for live search (Linux/WSL CPU build; on macOS drop the --index-url part).
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install sentence-transformers
npm --prefix web ci
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

Live search uses multilingual E5 and downloads model weights on its first use unless they are already cached. The published embedding matrix can be reused with the supplied dataset. The tests use fixtures and do not require an embedding model.

Check the installation (no keys needed):

```bash
python -m memegraph.validate      # expect 0 errors
python -m pytest -q tests         # expect all tests to pass
```

### API keys (optional)

| | No keys | OpenRouter key | Neo4j credentials |
| --- | --- | --- | --- |
| Web demo and search | yes | yes | yes |
| Query parsing | embedding similarity (intent hit 68%) | LLM (intent hit 100%) | – |
| Explanations | template | LLM | – |
| Analyses, OWL, SPARQL, tests | yes | yes | yes |
| AuraDB import and Cypher examples | no | no | yes |

Start with `cp .env.example .env`, then fill in what you need.

**OpenRouter.** Create a key at <https://openrouter.ai/keys> and set `OPENROUTER_API_KEY`. Run `python scripts/try_llm.py models` to list the current free models and set one as `OPENROUTER_MODEL`; our results use `nvidia/nemotron-3.5-super-vl:free`. Test with `python scripts/try_llm.py "朋友考試考砸了，想安慰他"`, which should print `parse mode: llm_parse`. Free accounts have a daily request limit (50 when we used it); one search takes about two requests.

**Neo4j AuraDB.** Optional: without it the site uses the in-memory graph and gives the same results. To use the graph database:

1. **Create it.** Sign in at <https://console.neo4j.io>, click **New instance** → **AuraDB Free**. Download the credentials `.txt` when it appears; **the password is shown only once**. Wait until the status is **Running** (1–3 minutes).
2. **Fill in `.env`.** Copy the values from the `.txt` and remove the leading `# ` from these four lines:
   ```
   NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
   NEO4J_USERNAME=neo4j
   NEO4J_PASSWORD=(the password from the credentials file)
   NEO4J_DATABASE=neo4j
   ```
3. **Import.** `python -m memegraph.load_neo4j` prints the node and relationship counts (Meme 109, Usage 124); no line starting with `ERROR` means success. It can be re-run without creating duplicates; `--wipe` deletes existing Meme/Usage/Concept nodes first and `--check-only` only runs the checks. **Use a database dedicated to this project.**
4. **Check parity.** `python scripts/check_backend_parity.py` (read-only) compares Neo4j with the in-memory graph.
5. **Use it in the site.** Start the API without `MEMEGRAPH_BACKEND=memory` (see [Run the demo](#run-the-demo)). <http://127.0.0.1:8000/api/health> shows `"backend":"Neo4jBackend"` when Neo4j is in use and `MemoryBackend` when it fell back.
6. **Browse the graph.** In the Aura console open the instance's **Query** tool, log in with the same credentials and run, for example:
   ```cypher
   // M123's two usages and the concepts they link to (switch to the graph view)
   MATCH p = (:Meme {id: 'M123'})-[:HAS_USAGE]->(:Usage)-->(:Concept) RETURN p
   // situations above 考試表現不佳: 學業表現不佳 → 表現不佳 → 遭遇挫折
   MATCH (:Situation {name: '考試表現不佳'})-[:BROADER*1..3]->(up) RETURN up.name
   ```
   Labels: `Meme`, `Usage`, `Situation`, `Intent`, `Emotion` (the last three are also `Concept`). Relationships: `HAS_USAGE`, `IN_SITUATION`, `HAS_INTENT`, `EXPRESSES_EMOTION`, `BROADER`.
7. **Cypher examples.** `python scripts/cypher_examples.py` reruns the five examples and updates [results/neo4j/cypher_examples.md](results/neo4j/cypher_examples.md).

A free instance pauses after a period without use; if it stops connecting, click **Resume** in the console and wait for Running.

| Other variable | Use |
| --- | --- |
| `MEMEGRAPH_BACKEND` | `memory` uses the in-memory graph. The default `neo4j` falls back to it when the database is not configured or unreachable. |
| `OPENROUTER_REASONING` | `none` (default, no reasoning tokens), `low`, `medium` or `high`. |
| `MEMEGRAPH_LLM_CACHE` | Off by default, so every search calls the LLM. Set to `1` to reuse identical replies from `.cache/llm/` while testing. |

Keep `.env` private. Use `MEMEGRAPH_BACKEND=memory` for local search without AuraDB.

## Run the demo

Start the API and frontend in separate terminals:

```bash
# Terminal 1, from the repo root with the Python environment active (in-memory graph, no Neo4j needed)
MEMEGRAPH_BACKEND=memory uvicorn api.main:app --port 8000
#   with Neo4j configured, use instead:  uvicorn api.main:app --port 8000

# Terminal 2, from the repo root
npm --prefix web run dev
```

When terminal 1 prints `Application startup complete` and terminal 2 prints `Local: http://localhost:5173/`, open <http://localhost:5173>. Stop both with Ctrl+C. To present without waiting for the LLM, use the **Demo mode** button (below). Try **期中考考砸了，想找一張圖自嘲** to search by situation and intent. The API also accepts the query directly:

```bash
curl -G http://127.0.0.1:8000/api/search \
  --data-urlencode 'q=期中考考砸了，想找一張圖自嘲' \
  --data-urlencode 'method=M' \
  --data-urlencode 'k=3'
```

The interface has five tabs, a 中文 / EN switch and a Demo mode button in the header:

- **找梗圖 (search):** describe a situation; the top five results show (eight on request) the LLM explanation, a match badge (every facet matched; partial match naming the query concept that did not match or a different target; or wording only), the total score, and the usage's tags, with the tags that matched the query ticked and the others dimmed. When a match goes through broader situations, the path is drawn as a line (thick blue segments are BROADER hops). "Where does the score come from?" fills in the formula with the semantic and graph scores. "Compare with traditional RAG" runs B0 and M on the same parse side by side, marks each meme's intent as matching or not, and marks memes only one of them found; "More options" switches the method between the full system (M) and the baselines (B0–B3) and turns the LLM reasons off.
- **知識圖譜 (graph):** four views. *Concept map* (default) draws only the 92 concepts, sized by how many memes use them and linked when they share a usage; click a concept to unfold its memes, hover to light up its neighbours, and filter by type. *Situation hierarchy* shows the BROADER tree with direct and reachable meme counts. *Whole graph* shows every node. *Recommendation paths* (after a query) reads left to right: your situation → matched concepts → broader concepts → usage → recommended meme; click a meme or a rank to isolate its paths.
- **本體與推理 (ontology):** one screen with three tabs. *Reasoning* steps through the M123 inference chain one fact at a time (asserted vs inferred) while the rule used lights up beside it, with the triple counts and the consistency check; *Ontology design* shows the diagram and why Usage is a node, why intent and emotion are separate and why only situations are layered; *Classes & properties* lists the schema and the Wikidata alignment.
- **資料 (dataset):** collected vs kept per source, why memes were dropped, the most used concepts, target and tone distributions, and review acceptance rates.
- **圖分析 (graph analysis):** one screen: the four findings and the 12 communities on the left (click one to highlight it), the communities drawn as islands named by their main intent in the middle, and the top concepts by betweenness and degree on the right.

**Demo mode** (button in the header, or add `&demo=1` to any link) is the same website for the talk and the video. Search and the side-by-side comparison answer from `web/public/demo/snapshot.json`, real output recorded beforehand by `scripts/build_demo_snapshot.py`, so nothing waits on the LLM; only the four example sentences are recorded, and other sentences show the recorded ones to pick from. Ontology, graph, graph analysis and meme pages still read the running API. The header says “Demo data · recorded <date>” and opens the recording time, model and code version. A small control at the bottom walks through seven steps (OWL reasoning on M123 → one meme with two usages → the comfort query → vector-only vs GraphRAG → a two-hop match → paths on the graph → graph analysis); ← / → or PageUp / PageDown move, H hides the control for recording.

Browser links support `?mode=search&q=...` (add `&view=compare` for the side-by-side view), `?mode=graph&q=...`, `?mode=meme&id=M123`, `?mode=situation&id=S004`, `?mode=ontology` (add `&tab=design` or `&tab=schema`), `?mode=data`, and `?mode=insights` (add `&focus=bridges` to open a finding); add `&lang=en` or `&lang=zh` to any link to fix the language. Read-only endpoints behind the pages: `/api/compare`, `/api/overview`, `/api/ontology`, `/api/hierarchy`, `/api/graphml`; `/api/search` and `/api/compare` take `lang=zh|en` for the explanation language. To use an API on another port, start the frontend with `MEMEGRAPH_API=http://127.0.0.1:8001 npm --prefix web run dev`. The API documentation is at <http://127.0.0.1:8000/docs>.

## Reproduce analysis and checks

Run these from the project root with the Python environment active.

| Command | Output or purpose |
| --- | --- |
| `python scripts/compare_rag.py` | Five retrieval comparisons in [results/compare](results/compare/). Uses cached parses where available. |
| `python scripts/kg_stats.py` | Dataset and graph statistics in [results/stats](results/stats/). |
| `python scripts/graph_ml.py` | Centrality, seeded Louvain communities, and a network figure in [results/graph_ml](results/graph_ml/). |
| `python scripts/graph_insights.py` | Shuffle test for the communities and similar-meme usage suggestions with a hide-one test. |
| `python scripts/run_experiment.py gold\|parse\|run\|score --split test` | The 40-query evaluation: list the expected answers for checking, parse once, build the blind rating page, score one rater's grades. |
| `python scripts/build_demo_snapshot.py` | Record the demo-mode data for the four example sentences (20 LLM requests, cached replies are reused; `--offline` uses e5 linking and template reasons). Checks the parse, the multi-hop result, every path edge, the images and the LLM reasons, and keeps the old file if a check fails. |
| `MEMEGRAPH_LLM_CACHE=1 python scripts/demo_check.py` | Warm the reply cache for the two demo queries (about 8 requests) and check the explanations (no IDs; partial matches say what does not match; grounded in matched concepts). `--offline` uses no LLM requests. |
| `python scripts/build_owl.py` | OWL instance graph and reasoning outputs in [results/owl](results/owl/). |
| `python scripts/sparql_examples.py` | SPARQL queries over the reasoned graph in [results/owl/sparql_examples.md](results/owl/sparql_examples.md). |
| `python scripts/make_figures.py` | Ontology and architecture diagrams in [docs/figures](docs/figures/). |
| `python -m memegraph.load_neo4j` | Import the reviewed graph into a dedicated AuraDB database you control. Use `--check-only` for a read-only check. |
| `python scripts/check_backend_parity.py` | Compare in-memory and Neo4j graph retrieval after import. |
| `python scripts/cypher_examples.py` | Run five read-only queries and write [results/neo4j/cypher_examples.md](results/neo4j/cypher_examples.md). |
| `python -m pytest -q tests` | Run the test suite. |

[Reproduction guide](docs/reproduce.md) covers the path from source records through extraction, review, and evaluation.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| The page says it cannot reach the server | Check that the API in terminal 1 is still running on port 8000 |
| The first search is slow | The E5 model is being downloaded and loaded; later searches are faster |
| Reasons look like a fixed template | No LLM key, the daily quota is used up, or the model was retired; check with `python scripts/try_llm.py` |
| The API takes about a minute to answer after starting | The Neo4j address in `.env` cannot be reached and it retries; set `MEMEGRAPH_BACKEND=memory` to skip it |
| `Neo4j unavailable` warning | Harmless: the API fell back to the in-memory graph |
| Neo4j worked before but no longer connects | Free instances pause when unused; click Resume at <https://console.neo4j.io> |
| `load_neo4j` reports an authentication error | The `.env` values differ from the credentials file, or the leading `# ` is still there |
| `npm` is missing or too old | Install Node.js 20+ from <https://nodejs.org> and check with `node -v` |
| `pip install torch` fails on macOS | Use `python -m pip install torch` without `--index-url` |

## Documents

| Document | Content |
| --- | --- |
| [README.zh-TW.md](README.zh-TW.md) | Full Chinese README: project, results, setup, API keys, running and troubleshooting |
| [docs/ontology_design.md](docs/ontology_design.md) | Classes, properties, rules, reuse and the raw-field-to-graph mapping (Chinese) |
| [docs/cypher_examples.md](docs/cypher_examples.md) | How the Cypher examples use the class hierarchy and relations |
| [docs/reproduce.md](docs/reproduce.md) | Step-by-step reproduction |

## Limitations and rights

Coverage is limited to the reviewed memes and vocabulary. LLM parses and explanations can vary, and a partial graph match can still yield a weak recommendation. The dialogue examples and graph statistics describe this dataset.

**Future work.** Collect more memes with several uses, to test whether the `Usage` node also improves ranking; add more positive-use memes (comfort, thanks, congratulations), the gap found by the community analysis; add a second annotator and a second rater; compare learned graph embeddings with the simple similar-meme method.

Meme images are excluded from the public export. Source attribution is recorded in the metadata. Attribution alone does not grant redistribution permission. No project software license has been selected as of this draft. Third-party software remains subject to its own licenses.

## References

**Starting points**

Le, D. T. A., Köller, D. Á., Deng, Q., & Molontay, R. (2026). MemeMatch: A large-scale dual-context multimodal dataset and retrieval system for internet memes. *Proceedings of the International AAAI Conference on Web and Social Media, 20*(1), 2828–2838. https://doi.org/10.1609/icwsm.v20i1.42785

Milo, T., Somech, A., & Youngmann, B. (2019). SimMeme: A search engine for internet memes. In *2019 IEEE 35th International Conference on Data Engineering (ICDE)* (pp. 974–985). IEEE. https://doi.org/10.1109/ICDE.2019.00091

**Standards and tools used directly**

Blondel, V. D., Guillaume, J.-L., Lambiotte, R., & Lefebvre, E. (2008). Fast unfolding of communities in large networks. *Journal of Statistical Mechanics: Theory and Experiment, 2008*(10), Article P10008. https://doi.org/10.1088/1742-5468/2008/10/P10008

Miles, A., & Bechhofer, S. (Eds.). (2009). *SKOS simple knowledge organization system reference* (W3C Recommendation). World Wide Web Consortium. https://www.w3.org/TR/2009/REC-skos-reference-20090818/

Noy, N., & Rector, A. (Eds.). (2006). *Defining n-ary relations on the Semantic Web* (W3C Working Group Note). World Wide Web Consortium. https://www.w3.org/TR/2006/NOTE-swbp-n-aryRelations-20060412/

Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R., & Wei, F. (2024). *Multilingual E5 text embeddings: A technical report* (arXiv:2402.05672). arXiv. https://doi.org/10.48550/arXiv.2402.05672
