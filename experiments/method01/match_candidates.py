"""Step 3a of the proposed method (notes/03): cheap candidate search, lacks against assets.

For every lack of every paper, rank the assets ("has" items) of all OTHER papers by text
similarity of their field-neutral descriptions, and keep the top k. Lacks are compared only
with assets: never lacks with lacks, or assets with assets.

Similarity (--method):
  tfidf  TF-IDF cosine on `neutral` + `own_words` (first stand-in; writes candidates.json)
  embed  text-embedding cosine (default model BAAI/bge-base-en-v1.5) on `neutral` only; each lack
         is encoded as a search query (with the model's query prefix), each asset as a passage
         (writes candidates_embed.json). Settings fixed by design, not tuned on known links.

Usage: python3 match_candidates.py eval1 [--method embed] [--k 5]
(embed needs the project environment: ../../.venv/bin/python)
"""
import argparse
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


QUERY_PREFIX = {"BAAI/bge-base-en-v1.5": "Represent this sentence for searching relevant passages: "}


def similarity(lacks, assets, method, model_name):
    """Matrix of similarities, rows = lacks, columns = assets."""
    if method == "tfidf":
        text = lambda x: f'{x.get("neutral", "")} {x.get("own_words", "")}'
        vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2), min_df=1)
        vec.fit([text(x) for x in lacks + assets])
        return cosine_similarity(vec.transform([text(x) for x in lacks]), vec.transform([text(x) for x in assets]))
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(model_name)
    prefix = QUERY_PREFIX.get(model_name, "")
    Q = model.encode([prefix + x.get("neutral", "") for x in lacks], normalize_embeddings=True)
    P = model.encode([x.get("neutral", "") for x in assets], normalize_embeddings=True)
    return Q @ P.T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("eval_dir")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--method", choices=["tfidf", "embed"], default="tfidf")
    ap.add_argument("--model", default="BAAI/bge-base-en-v1.5")
    args = ap.parse_args()
    d = Path(args.eval_dir)

    profiles = {}
    for f in sorted((d / "profiles").glob("*.json")):
        profiles[f.stem] = json.loads(f.read_text())

    lacks, assets = [], []
    for pid, p in profiles.items():
        for x in p.get("lacks", []):
            lacks.append({"paper": pid, **x})
        for x in p.get("has", []):
            assets.append({"paper": pid, **x})

    S = similarity(lacks, assets, args.method, args.model)

    cands = []
    for i, L in enumerate(lacks):
        order = [j for j in S[i].argsort()[::-1] if assets[j]["paper"] != L["paper"]][: args.k]
        for rank, j in enumerate(order, 1):
            A = assets[j]
            cands.append({
                "cid": f'{L["paper"]}.{L["id"]}->{A["paper"]}.{A["id"]}',
                "rank_for_lack": rank,
                "similarity": round(float(S[i, j]), 3),
                "lack": {k: L.get(k) for k in ("paper", "id", "kind", "neutral", "own_words", "evidence", "confidence")},
                "asset": {k: A.get(k) for k in ("paper", "id", "type", "neutral", "own_words", "evidence", "confidence")},
            })
    out = d / ("candidates.json" if args.method == "tfidf" else "candidates_embed.json")
    out.write_text(json.dumps(cands, indent=1, ensure_ascii=False))
    print(f"{len(profiles)} profiles, {len(lacks)} lacks, {len(assets)} assets, {len(cands)} candidates (top {args.k} per lack)")


if __name__ == "__main__":
    main()
