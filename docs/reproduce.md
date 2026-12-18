# Reproducing MemeGraph

Start from the supplied `data/` snapshot to reproduce the analyses and demo. To reconstruct the dataset itself, work in a separate working copy and keep local source images and review decisions private. The published snapshot includes the compiled decisions in `data/usages.json`; the original review sheets are excluded.

## Rebuild the dataset

| Step | Procedure | Inputs beyond the public snapshot |
| --- | --- | --- |
| 1. Collect and screen | Use `data/metadata.csv` for provenance, `data/curation.csv` for keep and drop decisions, and the `data/selection*.txt` lists for source IDs. The collection scripts under `scripts/` regenerate source metadata when the source sites are available. | Network access for fresh collection. Only obtain image files you have permission to use. |
| 2. Prepare images | Place authorized files at their recorded `image_path` locations, then run `python scripts/prep_images.py` to generate `images_llm/`. | Local images. |
| 3. Extract knowledge | Review each image with its metadata and apply [extract_v2](../prompts/extract_v2.md). Save one schema-compatible `extractions/raw/M###.json` per meme with model and prompt version. Some original pilot records used extract_v1. | Local images. A model key only if extracting with a hosted model. Human extraction is possible. |
| 4. Canonicalize and map | Review labels against [canonicalize_v1](../prompts/canonicalize_v1.md), apply [map_v1](../prompts/map_v1.md) to produce `extractions/mapped/M###.json`, and review BROADER proposals using [relations_v1](../prompts/relations_v1.md). The supplied vocabulary is the final reviewed snapshot. `scripts/canonicalize_full.py` is a dataset-specific migration, which writes concepts and mappings when run. | Human judgment. A model key only if using a hosted model for proposals. |
| 5. Review usages | Run `python scripts/review.py export`, inspect the usages and mappings, and fill `decision` with `accept`, `edit`, or `reject`. Fill edits in the corresponding columns. Run `python scripts/review.py stats` to inspect decisions. Review BROADER relations separately in `data/relations.csv`. | Images for visual verification. Use your own review decisions or an authorized copy to reproduce the original rebuild exactly. |
| 6. Compile and validate | Run `python scripts/build_dataset.py` and `python -m memegraph.validate`. The default validation expects image files. For text-only validation use the command below. | Review decisions for approved usages. Without them the build can replace the supplied approved snapshot with pending records. |
| 7. Embed | Run `python -m memegraph.embed` after changing approved usages or their text inputs. This writes `embeddings.npy`, `usage_ids.json`, and `usage_texts.json`. | CPU torch, sentence-transformers, and cached or downloadable E5 weights. |
| 8. Analyze and serve | Run the analysis scripts below or start the API and frontend as documented in the [README](../README.md). | The published reviewed text snapshot is enough for the graph and ontology analyses. |

Text-only validation from the project root:

```bash
python - <<'PY'
from memegraph.dataio import Dataset
from memegraph.validate import validate

errors, warnings = validate(Dataset.load(), check_images=False)
for message in errors + warnings:
    print(message)
raise SystemExit(bool(errors))
PY
```

## Produce results from the published snapshot

```bash
python scripts/kg_stats.py
python scripts/graph_ml.py
python scripts/build_owl.py
python scripts/compare_rag.py
python -m pytest -q tests
```

The comparison uses E5 and cached LLM outputs. A configured OpenRouter key and model are needed when a required parse is missing. Live API search can use local linking without an OpenRouter key.

**40-query evaluation (one blind rater, no AI judge).**

0. `python scripts/run_experiment.py gold --split test` writes `results/test/gold_review.md` and an interactive `gold_review.html`. The questions and expected answers were drafted with an AI assistant; a team member checks them in the page before parsing, downloads `gold_edits.json`, and `python scripts/run_experiment.py gold --apply gold_edits.json` writes the changed answers back into `queries/queries.csv`.
1. `python scripts/run_experiment.py parse --split test` parses each test query once with the LLM (`queries/parsed_v1.json`) and once without it (`queries/parsed_linker.json`). It only adds parses and writes after each success, so a failed run never removes earlier ones. The free OpenRouter tier allows 50 requests a day; 40 queries fit, but the demo shares the same quota.
2. `python scripts/run_experiment.py run --split test` runs B0, B1, B2, B3, M, EMO, NODECAY and NOLLM, pools their top 5, and writes `results/test/rate.html`.
3. Open `rate.html` in a browser, grade each meme 2 / 1 / 0 (keys 2, 1, 0; progress is kept in the browser), then download `ratings_rater1.csv` into `results/test/`.
4. `python scripts/run_experiment.py score --split test` writes `metrics.json`, `metrics.md` and `per_query.csv`.

Reproducing the reported numbers needs the original parses and ratings, because the free LLM's replies vary between runs.

To verify the optional graph database on a dedicated AuraDB instance, set the variables described in the README and run:

```bash
python -m memegraph.load_neo4j
python -m memegraph.load_neo4j --check-only
python scripts/check_backend_parity.py
python scripts/cypher_examples.py
```

The first command writes to the configured database. The remaining three are read-only.
