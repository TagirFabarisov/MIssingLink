"""Check: remove the subject of each paper from its item vectors.

Finding so far (RESULTS.md): the item vectors are placed mainly by the subject of the paper,
so the cluster structure measures how close two papers are in subject.

Step tested here: from every item vector, subtract the mean vector of all items of the same
paper, then scale the result to length 1. What all items of one paper share (its subject
vocabulary) is removed; what distinguishes the items of a paper from each other remains.

The same measures are computed before and after this step. No language-model reading.
Wording of the needs: leading "Needs" removed (see RESULTS.md).

Usage: ../../.venv/bin/python check_subject_removed.py
Writes output/results_subject_removed.json, output/clusters_subject_removed.md
"""
import csv
import json
import warnings
from collections import Counter

import numpy as np
from scipy.stats import spearmanr

warnings.filterwarnings("ignore")
import check_existing_profiles as base
import check_graded_membership as graded

K = 10
GRADED = ("graded, HDBSCAN", "graded, centers, T=0.05")
HARD = ("hard, UMAP+HDBSCAN", "hard, K-means 60")


def areas_of_random_papers():
    """Broad ORBilu research area(s) of each random paper: first letter of the discipline class."""
    key = json.loads((base.V1 / "eval2" / "key.json").read_text())
    rows = {r["id"]: r for r in csv.DictReader(open(base.HERE.parent.parent / "samples/random01/sample.csv"))}
    out = {}
    for p, v in key.items():
        classes = rows[v["id"]]["disciplines_sets"].replace(";", " ").replace(",", " ").split()
        out[p] = {c[len("class_")] for c in classes if c.startswith("class_")}
    return out


def remove_subject(E, items):
    papers = np.array([x["paper"] for x in items])
    out = E.copy()
    for p in np.unique(papers):
        m = papers == p
        out[m] -= E[m].mean(axis=0)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def field_mixing(E, items, area):
    """Random papers only. Share of the nearest items of other papers that come from another area."""
    S = E @ E.T
    r2 = [i for i, x in enumerate(items) if x["set"] == "eval2"]
    res = {}
    for name, src, dst in (("nearest_assets_of_a_need", "need", "asset"), ("nearest_needs_of_a_need", "need", "need"),
                           ("nearest_assets_of_an_asset", "asset", "asset")):
        obs, exp = [], []
        for i in (i for i in r2 if items[i]["label"] == src):
            cand = [k for k in r2 if items[k]["label"] == dst and items[k]["paper"] != items[i]["paper"]]
            other = np.array([not (area[items[k]["paper"]] & area[items[i]["paper"]]) for k in cand])
            obs.append(other[np.argsort(-S[i, cand])[:K]].mean())
            exp.append(other.mean())
        res[name] = {"from_another_area": round(float(np.mean(obs)), 3),
                     "expected_if_area_irrelevant": round(float(np.mean(exp)), 3)}
    return res


def cluster_description(M, items, area):
    """M: hard membership (one-hot rows, or zero rows for unassigned items)."""
    papers = np.array([x["paper"] for x in items])
    labels = np.array([x["label"] for x in items])
    n_papers, dominated, both, cross_area, with_random_both = [], 0, 0, 0, 0
    for c in range(M.shape[1]):
        idx = np.where(M[:, c] == 1)[0]
        if not len(idx):
            continue
        cnt = Counter(papers[idx])
        n_papers.append(len(cnt))
        dominated += max(cnt.values()) / len(idx) > 0.5
        both += len(set(labels[idx])) == 2
        n_idx = [i for i in idx if labels[i] == "need" and papers[i] in area]
        a_idx = [i for i in idx if labels[i] == "asset" and papers[i] in area]
        if n_idx and a_idx:
            with_random_both += 1
            cross_area += any(not (area[papers[i]] & area[papers[k]]) for i in n_idx for k in a_idx)
    n = len(n_papers)
    return {"clusters": n, "items_without_cluster": int((M.sum(axis=1) == 0).sum()),
            "median_papers_per_cluster": float(np.median(n_papers)),
            "clusters_where_one_paper_holds_more_than_half": round(dominated / n, 2),
            "clusters_with_both_kinds": round(both / n, 2),
            "clusters_with_need_and_asset_of_random_papers": with_random_both,
            "of_these_with_need_and_asset_from_different_areas": int(cross_area)}


def views(M, items):
    """Random papers: rank correlation between closeness measures of papers built from different profiles."""
    papers = sorted({x["paper"] for x in items if x["set"] == "eval2"})
    idx = {kind: {p: [i for i, x in enumerate(items) if x["paper"] == p and x["label"] == kind] for p in papers}
           for kind in ("need", "asset")}
    L = {p: M[idx["need"][p]].mean(axis=0) for p in papers}
    A = {p: M[idx["asset"][p]].mean(axis=0) for p in papers}
    T = {p: M[idx["need"][p] + idx["asset"][p]].mean(axis=0) for p in papers}
    pairs = [(a, b) for a in papers for b in papers if a < b]
    v = {"needs_x_assets": [L[a] @ A[b] + L[b] @ A[a] for a, b in pairs],
         "needs_x_needs": [L[a] @ L[b] for a, b in pairs],
         "assets_x_assets": [A[a] @ A[b] for a, b in pairs],
         "all_items": [T[a] @ T[b] for a, b in pairs]}
    names = list(v)
    return {f"{x} ~ {y}": round(float(spearmanr(v[x], v[y])[0]), 2) for n, x in enumerate(names) for y in names[n + 1:]}


def agreement(M, items, judged, links):
    papers = sorted({x["paper"] for x in items})
    sets = {x["paper"]: x["set"] for x in items}
    idx = {kind: {p: [i for i, x in enumerate(items) if x["paper"] == p and x["label"] == kind] for p in papers}
           for kind in ("need", "asset")}
    L = {p: M[idx["need"][p]].mean(axis=0) for p in papers}
    A = {p: M[idx["asset"][p]].mean(axis=0) for p in papers}
    r = graded.paper_level(graded.paper_scores(L, A, papers, sets), papers, sets, links)
    return {"item_level": graded.item_level(lambda a, b: float(M[a] @ M[b]), items, judged),
            "papers_random_sample": r["separation_eval2"], "papers_reference_set": r["separation_eval1"]}


def main():
    from sentence_transformers import SentenceTransformer
    items = base.load_items()
    judged = base.load_judged()
    links = graded.v1_links()
    area = areas_of_random_papers()
    texts = [x["text"] if x["label"] == "asset" else base.remove_needs(x["text"]) for x in items]
    E0 = SentenceTransformer(base.MODEL).encode(texts, normalize_embeddings=True)
    results = {}
    for name, E in (("before", E0), ("subject_removed", remove_subject(E0, items))):
        M = graded.memberships(E)
        results[name] = {
            "kind_mixing_among_neighbours": base.neighbour_mixing(E, items),
            "field_mixing_among_neighbours": field_mixing(E, items, area),
            "clusters": {c: cluster_description(M[c], items, area) for c in HARD},
            "views_of_a_paper": {c: views(M[c], items) for c in GRADED},
            "agreement_with_version1": {c: agreement(M[c], items, judged, links) for c in GRADED},
        }
        if name == "subject_removed":
            labels = np.where(M[HARD[0]].sum(axis=1) == 0, -1, M[HARD[0]].argmax(axis=1))
            base.write_clusters(base.OUT / "clusters_subject_removed.md", labels, items, texts)
    (base.OUT / "results_subject_removed.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
