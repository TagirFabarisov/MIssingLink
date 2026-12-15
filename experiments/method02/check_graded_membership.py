"""Check of graded cluster membership (follow-up to check_existing_profiles.py, RESULTS.md).

Question: if every item receives a weight for every cluster, instead of belonging to exactly
one cluster or to none, does the cluster structure agree better with the links of version 1?

No language-model reading is involved. Data: the 55 profiles of version 1, the 3,220 judged
need-asset pairs, and the paper-level links of version 1 (neighbourhood.json).

Memberships compared (every row of M is one item, every column one cluster):
  hard, UMAP+HDBSCAN        one cluster or none
  graded, HDBSCAN           membership vectors of HDBSCAN (McInnes et al.), rows scaled to sum 1
  hard, K-means 60          exactly one cluster
  graded, centers, T=...    weight proportional to exp(cosine similarity to cluster center / T)
References without clusters:
  direct similarity         cosine similarity of the two item vectors

Item level:  score(need, asset) = M[need] . M[asset]
Paper level: L[i] = mean membership of the needs of paper i, A[j] = same for the assets of j,
             C[i, j] = L[i] . A[j]   (how far the assets of j lie where the needs of i lie)

Usage: ../../.venv/bin/python check_graded_membership.py
Writes output/results_graded.json
"""
import json
import warnings
from collections import defaultdict

import numpy as np

warnings.filterwarnings("ignore")

import check_existing_profiles as base

OUT = base.OUT
SEED = base.SEED
TEMPERATURES = (0.02, 0.05, 0.1)
REFERENCE_PAIRS = [("P08", "P11"), ("P08", "P12"), ("P08", "P13"), ("P11", "P13"), ("R18", "R40")]


def memberships(E):
    import hdbscan
    import umap
    from sklearn.cluster import KMeans
    out = {}
    low = umap.UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                    random_state=SEED).fit_transform(E)
    hd = hdbscan.HDBSCAN(min_cluster_size=5, prediction_data=True).fit(low)
    k = hd.labels_.max() + 1
    hard = np.zeros((len(E), k))
    hard[hd.labels_ >= 0, hd.labels_[hd.labels_ >= 0]] = 1
    out["hard, UMAP+HDBSCAN"] = hard
    soft = hdbscan.all_points_membership_vectors(hd)
    out["graded, HDBSCAN"] = soft / np.maximum(soft.sum(axis=1, keepdims=True), 1e-12)

    km = KMeans(n_clusters=60, n_init=10, random_state=SEED).fit(E)
    hard = np.zeros((len(E), 60))
    hard[np.arange(len(E)), km.labels_] = 1
    out["hard, K-means 60"] = hard
    centers = km.cluster_centers_ / np.linalg.norm(km.cluster_centers_, axis=1, keepdims=True)
    sim = E @ centers.T
    for t in TEMPERATURES:
        w = np.exp((sim - sim.max(axis=1, keepdims=True)) / t)
        out[f"graded, centers, T={t}"] = w / w.sum(axis=1, keepdims=True)
    return out


def item_level(score, items, judged):
    pos = {x["key"]: i for i, x in enumerate(items)}
    by = defaultdict(list)
    for j in judged:
        by[j["verdict"]].append(score(pos[j["need"]], pos[j["asset"]]))
    return round(base.auc(by["fills"] + by["partly"], by["no"]), 3)


def v1_links():
    """Directed links of version 1: (i, j) -> coverage of the needs of i by the assets of j."""
    links = {}
    for ev in ("eval1", "eval2"):
        n = json.loads((base.V1 / ev / "neighbourhood.json").read_text())
        for p in n["pairs"]:
            if p["a_lacks_covered_by_b"] > 0:
                links[(p["a"], p["b"])] = p["a_lacks_covered_by_b"]
            if p["b_lacks_covered_by_a"] > 0:
                links[(p["b"], p["a"])] = p["b_lacks_covered_by_a"]
    return links


def paper_level(C, papers, sets, links):
    """C: dict (i, j) -> score for ordered pairs of different papers of the same set."""
    res = {}
    for ev in ("eval1", "eval2"):
        ps = [p for p in papers if sets[p] == ev]
        pos = [C[(i, j)] for i in ps for j in ps if i != j and (i, j) in links]
        neg = [C[(i, j)] for i in ps for j in ps if i != j and (i, j) not in links]
        res[f"separation_{ev}"] = round(base.auc(pos, neg), 3)
        und = {(i, j): C[(i, j)] + C[(j, i)] for i in ps for j in ps if i < j}
        order = sorted(und, key=lambda k: -und[k])
        for a, b in REFERENCE_PAIRS:
            if (a, b) in und:
                res[f"rank_{a}-{b}"] = f"{order.index((a, b)) + 1} of {len(order)}"
    return res


def paper_scores(L, A, papers, sets):
    return {(i, j): float(L[i] @ A[j]) for i in papers for j in papers if i != j and sets[i] == sets[j]}


def main():
    from sentence_transformers import SentenceTransformer
    items = base.load_items()
    judged = base.load_judged()
    links = v1_links()
    papers = sorted({x["paper"] for x in items})
    sets = {x["paper"]: x["set"] for x in items}
    idx = {kind: {p: [i for i, x in enumerate(items) if x["paper"] == p and x["label"] == kind]
                  for p in papers} for kind in ("need", "asset")}
    model = SentenceTransformer(base.MODEL)
    results = {"directed_links_v1": {ev: sum(sets[i] == ev for i, _ in links) for ev in ("eval1", "eval2")},
               "wordings": {}}
    for wording in ("needs_removed", "as_written"):
        texts = [x["text"] if wording == "as_written" or x["label"] == "asset"
                 else base.remove_needs(x["text"]) for x in items]
        E = model.encode(texts, normalize_embeddings=True)
        rows = {}
        for name, M in memberships(E).items():
            L = {p: M[idx["need"][p]].mean(axis=0) for p in papers}
            A = {p: M[idx["asset"][p]].mean(axis=0) for p in papers}
            T = {p: M[idx["need"][p] + idx["asset"][p]].mean(axis=0) for p in papers}
            rows[name] = {
                "clusters": int(M.shape[1]),
                "items_without_any_weight": int((M.sum(axis=1) == 0).sum()),
                "item_level_separation": item_level(lambda a, b: float(M[a] @ M[b]), items, judged),
                "needs_against_assets": paper_level(paper_scores(L, A, papers, sets), papers, sets, links),
                "all_items_of_a_paper": paper_level(paper_scores(T, T, papers, sets), papers, sets, links),
            }
        # references without clusters
        S = E @ E.T
        direct = {(i, j): float(np.mean(S[np.ix_(idx["need"][i], idx["asset"][j])].max(axis=1)))
                  for i in papers for j in papers if i != j and sets[i] == sets[j]}
        cen = {p: E[idx["need"][p] + idx["asset"][p]].mean(axis=0) for p in papers}
        cen = {p: v / np.linalg.norm(v) for p, v in cen.items()}
        rows["direct similarity, no clusters"] = {
            "item_level_separation": item_level(lambda a, b: float(S[a, b]), items, judged),
            "needs_against_assets": paper_level(direct, papers, sets, links),
            "all_items_of_a_paper": paper_level(paper_scores(cen, cen, papers, sets), papers, sets, links),
        }
        results["wordings"][wording] = rows
    (OUT / "results_graded.json").write_text(json.dumps(results, indent=1))
    for wording, rows in results["wordings"].items():
        print("\n=====", wording, results["directed_links_v1"])
        for name, r in rows.items():
            print(f"{name}: clusters={r.get('clusters')} zero-weight items={r.get('items_without_any_weight')} "
                  f"item-level={r['item_level_separation']}")
            print("    needs x assets:", r["needs_against_assets"])
            print("    all items     :", r["all_items_of_a_paper"])


if __name__ == "__main__":
    main()
