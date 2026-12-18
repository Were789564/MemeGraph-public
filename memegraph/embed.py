"""Usage text representation + multilingual-e5-small vectors.

    python -m memegraph.embed            # writes data/embeddings.npy + data/usage_ids.json

Only approved usages are embedded; every method shares these vectors.
"""
from __future__ import annotations

import sys

import numpy as np

from .dataio import DATA, Dataset, write_json

MODEL_NAME = "intfloat/multilingual-e5-small"
TARGET_ZH = {"self": "自己", "other": "他人", "event": "事件", "": ""}
_model = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def usage_text(ds: Dataset, usage) -> str:
    memes = {m.id: m for m in ds.memes}
    names = {c.id: c.name for c in ds.concepts}

    def join(ids):
        return "、".join(names[i] for i in ids)

    m = memes[usage.meme_id]
    parts = [
        f"梗圖語意：{m.meaning}" if m.meaning else "",
        f"使用方式：{usage.description}",
        "；".join(x for x in [
            f"情境：{join(usage.situation_ids)}" if usage.situation_ids else "",
            f"意圖：{join(usage.intent_ids)}" if usage.intent_ids else "",
            f"情緒：{join(usage.emotion_ids)}" if usage.emotion_ids else "",
            f"對象：{TARGET_ZH[usage.target]}" if usage.target else "",
        ] if x),
    ]
    return "\n".join(p for p in parts if p)


def encode_passages(texts: list[str]) -> np.ndarray:
    return get_model().encode(["passage: " + t for t in texts], normalize_embeddings=True,
                              batch_size=32, show_progress_bar=False)


def encode_query(text: str) -> np.ndarray:
    return get_model().encode("query: " + text, normalize_embeddings=True)


def build(folder=DATA) -> None:
    ds = Dataset.load(folder)
    usages = sorted(ds.approved().usages, key=lambda u: u.id)
    texts = [usage_text(ds, u) for u in usages]
    vecs = encode_passages(texts).astype(np.float32)
    np.save(folder / "embeddings.npy", vecs)
    write_json(folder / "usage_ids.json", [u.id for u in usages])
    write_json(folder / "usage_texts.json", dict(zip([u.id for u in usages], texts)))
    print(f"embedded {len(usages)} usages -> {vecs.shape}")


if __name__ == "__main__":
    build()
    sys.exit(0)
