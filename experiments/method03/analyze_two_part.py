"""Analysis of the two-part items (note 06, Section 2): kind of resource and object.

Research question: when each need and each asset is written as a kind of resource and,
separately, an object, do needs and assets of the same kind lie together regardless of the
research area, and do the resulting connections between papers of different fields make sense
to a researcher who reads them?

Mode `measures` (after stage 1 and again after stage 2)
  Computed on the kind parts, and for comparison on the single descriptions of version 1
  ("Needs" removed) for the same papers:
  (a) for each need, the share of assets among its 10 nearest items from other papers;
  (b) for each need of a random paper, the share of its 10 nearest assets (other random papers)
      that come from a paper of another broad research area of ORBilu;
  (c) only if several input files exist: the share of the 10 nearest items that were written in
      another model reading (checks an artifact of the run, not a property of the approach).
  Each share is reported with its chance value (the share among all eligible items).

  Criterion for stage 2, fixed before the run: (a) and (b) each lie within 10 percentage points
  of their chance value.

Mode `connections` (after stage 2)
  Clusters the kind parts of all papers (UMAP, then HDBSCAN with membership vectors; settings
  as in experiments/method02, not tuned). Paper profiles: mean membership of the needs (L) and
  of the assets (A). Cluster weight w = ln((1+N)/(1+df)) + 1, df = number of papers that hold an
  asset whose strongest cluster it is. C = L W A^T. D = cosine similarity of the mean object
  vectors of two papers. Writes REVIEW_SHEET.md: the strongest connections between random papers
  whose objects are far apart (D below the median), each with the items that carry it.

Usage: ../../.venv/bin/python analyze_two_part.py measures|connections
"""
import csv
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

HERE = Path(__file__).parent
V1 = HERE.parent / "method01"
MODEL = "BAAI/bge-base-en-v1.5"
SEED = 20261213
K = 10
N_SHOWN = 15


def load():
    """Items with two parts, joined with the version 1 profile of the paper."""
    two, source = {}, {}
    for f in sorted((HERE / "output").glob("stage*.json")):
        for paper, rows in json.loads(f.read_text()).items():
            two[paper] = {r["id"]: r for r in rows}
            source[paper] = f.stem
    items = []
    for ev in ("eval1", "eval2"):
        for f in sorted((V1 / ev / "profiles").glob("*.json")):
            if f.stem not in two:
                continue
            p = json.loads(f.read_text())
            for label, key in (("asset", "has"), ("need", "lacks")):
                for x in p[key]:
                    t = two[f.stem].get(x["id"])
                    if t is None:
                        raise SystemExit(f"missing item {f.stem}.{x['id']} in the two-part output")
                    text = x["neutral"]
                    if text.startswith("Needs "):
                        text = text[6].upper() + text[7:]
                    items.append({"paper": f.stem, "id": x["id"], "label": label, "set": ev,
                                  "kind": t["kind"], "object": t["object"], "single": text,
                                  "evidence": x.get("evidence", ""), "reading": source[f.stem],
                                  "title": p.get("title", "")})
    return items


def areas():
    key = json.loads((V1 / "eval2" / "key.json").read_text())
    rows = {r["id"]: r for r in csv.DictReader(open(HERE.parent.parent / "samples/random01/sample.csv"))}
    out = {}
    for p, v in key.items():
        classes = rows[v["id"]]["disciplines_sets"].replace(";", " ").replace(",", " ").split()
        out[p] = {c[len("class_")] for c in classes if c.startswith("class_")}
    return out


def embed(texts):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL).encode(texts, normalize_embeddings=True)


def share_among_neighbours(S, src, candidates_of, flag):
    """Mean over src items of: share of flagged items among the K nearest candidates; and chance."""
    obs, exp = [], []
    for i in src:
        cand = candidates_of(i)
        if len(cand) < K:
            continue
        f = np.array([flag(i, k) for k in cand])
        obs.append(f[np.argsort(-S[i, cand])[:K]].mean())
        exp.append(f.mean())
    return round(float(np.mean(obs)), 3), round(float(np.mean(exp)), 3)


def measures(items):
    area = areas()
    n = len(items)
    needs = [i for i in range(n) if items[i]["label"] == "need"]
    other = lambda i: [k for k in range(n) if items[k]["paper"] != items[i]["paper"]]
    rnd_assets = lambda i: [k for k in range(n) if items[k]["paper"] != items[i]["paper"]
                            and items[k]["label"] == "asset" and items[k]["paper"] in area]
    res = {"papers": len({x["paper"] for x in items}), "items": n, "needs": len(needs)}
    for name, field in (("kind_parts", "kind"), ("single_descriptions_v1", "single")):
        E = embed([x[field] for x in items])
        S = E @ E.T
        a = share_among_neighbours(S, needs, other, lambda i, k: items[k]["label"] == "asset")
        b = share_among_neighbours(S, [i for i in needs if items[i]["paper"] in area], rnd_assets,
                                   lambda i, k: not (area[items[i]["paper"]] & area[items[k]["paper"]]))
        res[name] = {"a_assets_among_neighbours_of_a_need": {"observed": a[0], "chance": a[1]},
                     "b_nearest_assets_from_another_area": {"observed": b[0], "chance": b[1]}}
        if len({x["reading"] for x in items}) > 1 and field == "kind":
            c = share_among_neighbours(S, list(range(n)), other,
                                       lambda i, k: items[k]["reading"] != items[i]["reading"])
            res[name]["c_neighbours_from_another_model_reading"] = {"observed": c[0], "chance": c[1]}
    k = res["kind_parts"]
    res["criterion_met"] = bool(all(abs(k[m]["observed"] - k[m]["chance"]) <= 0.10 for m in
                                    ("a_assets_among_neighbours_of_a_need", "b_nearest_assets_from_another_area")))
    return res


def connections(items):
    import hdbscan
    import umap
    area = areas()
    n = len(items)
    Ek, Eo = embed([x["kind"] for x in items]), embed([x["object"] for x in items])
    low = umap.UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                    random_state=SEED).fit_transform(Ek)
    hd = hdbscan.HDBSCAN(min_cluster_size=5, prediction_data=True).fit(low)
    M = hdbscan.all_points_membership_vectors(hd)
    M = M / np.maximum(M.sum(axis=1, keepdims=True), 1e-12)
    strongest = M.argmax(axis=1)
    n_cl = M.shape[1]
    papers = sorted({x["paper"] for x in items})
    idx = {kind: {p: [i for i in range(n) if items[i]["paper"] == p and items[i]["label"] == kind]
                  for p in papers} for kind in ("need", "asset")}
    L = np.array([M[idx["need"][p]].mean(axis=0) for p in papers])
    A = np.array([M[idx["asset"][p]].mean(axis=0) for p in papers])
    df = np.array([len({items[i]["paper"] for i in range(n) if items[i]["label"] == "asset" and strongest[i] == c})
                   for c in range(n_cl)])
    w = np.log((1 + len(papers)) / (1 + df)) + 1
    C = (L * w) @ A.T
    obj = np.array([Eo[idx["need"][p] + idx["asset"][p]].mean(axis=0) for p in papers])
    obj /= np.linalg.norm(obj, axis=1, keepdims=True)
    D = obj @ obj.T

    names_file = HERE / "output" / "cluster_names.json"
    names = json.loads(names_file.read_text()) if names_file.exists() else {}
    name = lambda c: names.get(str(c), f"cluster {c}")

    # description of every cluster, for naming and for the shared needs
    clusters = []
    for c in range(n_cl):
        members = [i for i in range(n) if strongest[i] == c]
        kinds = Counter(items[i]["label"] for i in members)
        central = sorted(members, key=lambda i: -M[i, c])[:6]
        clusters.append({"cluster": c, "name": name(c), "items": len(members), "needs": kinds["need"],
                         "assets": kinds["asset"], "papers": len({items[i]["paper"] for i in members}),
                         "papers_with_need": len({items[i]["paper"] for i in members if items[i]["label"] == "need"}),
                         "weight": round(float(w[c]), 2),
                         "central_items": [f'{items[i]["label"]}: {items[i]["kind"]}' for i in central]})
    (HERE / "output" / "clusters.json").write_text(json.dumps(clusters, indent=1))

    rnd = [k for k, p in enumerate(papers) if p in area]
    pairs = [(a, b) for a in rnd for b in rnd if a != b]
    median_D = float(np.median([D[a, b] for a, b in pairs]))
    far = sorted([(a, b) for a, b in pairs if D[a, b] < median_D], key=lambda ab: -C[ab])
    near = sorted([(a, b) for a, b in pairs if D[a, b] >= median_D], key=lambda ab: -C[ab])
    all_sorted = sorted(pairs, key=lambda ab: -C[ab])

    def carried_by(a, b):
        contrib = L[a] * w * A[b]
        out = []
        for c in np.argsort(-contrib)[:2]:
            ni = max(idx["need"][papers[a]], key=lambda i: M[i, c])
            ai = max(idx["asset"][papers[b]], key=lambda i: M[i, c])
            out.append((int(c), float(contrib[c] / contrib.sum()), ni, ai))
        return out

    title = {x["paper"]: x["title"] for x in items}
    lines = ["# Connections across fields proposed for the 40 random papers",
             "",
             "Each entry proposes that paper B holds a kind of resource that paper A lacks, while the two papers "
             "concern distant objects. The entry shows the need of A and the asset of B that contribute most. "
             "Please mark each entry: plausible / not plausible / unclear.",
             ""]
    for rank, (a, b) in enumerate(far[:N_SHOWN], 1):
        lines += [f"## {rank}. A lacks, B has", "",
                  f"- **A:** {title[papers[a]]} ({papers[a]}, research area {', '.join(sorted(area[papers[a]]))})",
                  f"- **B:** {title[papers[b]]} ({papers[b]}, research area {', '.join(sorted(area[papers[b]]))})",
                  f"- Complementarity {C[a, b]:.3f} (rank {all_sorted.index((a, b)) + 1} of {len(pairs)} ordered pairs); "
                  f"closeness of objects {D[a, b]:.2f} (median {median_D:.2f})", ""]
        for c, part, ni, ai in carried_by(a, b):
            lines += [f"Kind of resource: **{name(c)}** ({part:.0%} of the complementarity)", "",
                      f"- Need of A — kind: {items[ni]['kind']}. Object: {items[ni]['object']}.",
                      f"  - Evidence: \"{items[ni]['evidence'][:300]}\"",
                      f"- Asset of B — kind: {items[ai]['kind']}. Object: {items[ai]['object']}.",
                      f"  - Evidence: \"{items[ai]['evidence'][:300]}\"", ""]
        lines += ["Judgement: ", ""]
    (HERE / "REVIEW_SHEET.md").write_text("\n".join(lines))

    ref = [k for k, p in enumerate(papers) if p not in area]
    und = sorted([(a, b) for a in ref for b in ref if a < b], key=lambda ab: -(C[ab] + C[ab[1], ab[0]]))
    pos = {p: k for k, p in enumerate(papers)}
    ref_ranks = {f"{x}-{y}": f"{und.index(tuple(sorted((pos[x], pos[y])))) + 1} of {len(und)}"
                 for x, y in (("P08", "P11"), ("P08", "P12")) if x in pos and y in pos}
    res = {"papers": len(papers), "items": n, "clusters": n_cl,
           "clusters_with_needs_and_assets": int(sum(c["needs"] > 0 and c["assets"] > 0 for c in clusters)),
           "median_object_closeness_random_pairs": round(median_D, 3),
           "ordered_pairs_random": len(pairs),
           "share_of_top50_connections_with_distant_objects": round(float(np.mean([D[ab] < median_D for ab in all_sorted[:50]])), 2),
           "share_of_top50_connections_between_different_areas": round(float(np.mean(
               [not (area[papers[a]] & area[papers[b]]) for a, b in all_sorted[:50]])), 2),
           "chance_share_between_different_areas": round(float(np.mean(
               [not (area[papers[a]] & area[papers[b]]) for a, b in pairs])), 2),
           "reference_pairs_rank": ref_ranks,
           "top_far": [[papers[a], papers[b], round(float(C[a, b]), 3), round(float(D[a, b]), 2)] for a, b in far[:N_SHOWN]],
           "top_near": [[papers[a], papers[b], round(float(C[a, b]), 3), round(float(D[a, b]), 2)] for a, b in near[:5]]}
    return res


def main():
    mode = sys.argv[1]
    items = load()
    res = measures(items) if mode == "measures" else connections(items)
    (HERE / "output" / f"results_{mode}_{len({x['paper'] for x in items})}papers.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
