"""Two further zero-cost checks on the 40 random papers ("Needs" removed).

A. Field mixing. Does a need lie close to assets of papers from OTHER disciplines, or only to
   assets of its own discipline? Discipline = ORBilu discipline class of the paper
   (samples/random01/sample.csv, column disciplines_sets). Two papers are of different
   disciplines if they share no class.
B. Views of a paper. Paper profiles over the clusters are built from its needs (L), from its
   assets (A) and from all its items (T). The check reports how similar the resulting
   closeness measures between papers are (rank correlation over all 780 pairs of papers).

Usage: ../../.venv/bin/python check_fields_and_views.py   -> output/results_fields_views.json
"""
import csv
import json
import warnings

import numpy as np
from scipy.stats import spearmanr

warnings.filterwarnings("ignore")
import check_existing_profiles as base
import check_graded_membership as graded

K = 10


def main():
    from sentence_transformers import SentenceTransformer
    items = base.load_items()
    key = json.loads((base.V1 / "eval2" / "key.json").read_text())
    rows = {r["id"]: r for r in csv.DictReader(open(base.HERE.parent.parent / "samples/random01/sample.csv"))}
    field = {p: set(rows[v["id"]]["disciplines_sets"].replace(";", " ").replace(",", " ").split()) for p, v in key.items()}
    area = {p: {c[:7] for c in f} for p, f in field.items()}           # class_c05 -> class_c
    texts = [x["text"] if x["label"] == "asset" else base.remove_needs(x["text"]) for x in items]
    E = SentenceTransformer(base.MODEL).encode(texts, normalize_embeddings=True)
    S = E @ E.T
    r2 = [i for i, x in enumerate(items) if x["set"] == "eval2"]
    needs = [i for i in r2 if items[i]["label"] == "need"]
    assets = [i for i in r2 if items[i]["label"] == "asset"]
    res = {"papers": len(key), "discipline_classes": sorted({c for f in field.values() for c in f})}

    for name, lab in (("discipline", field), ("broad_area", area)):
        obs, exp = [], []
        for i in needs:
            cand = [k for k in assets if items[k]["paper"] != items[i]["paper"]]
            diff = np.array([not (lab[items[k]["paper"]] & lab[items[i]["paper"]]) for k in cand])
            top = np.argsort(-S[i, cand])[:K]
            obs.append(diff[top].mean()); exp.append(diff.mean())
        res[f"A_nearest_assets_from_other_{name}"] = {"observed": round(float(np.mean(obs)), 3),
                                                      "expected_if_field_irrelevant": round(float(np.mean(exp)), 3)}

    M_all = graded.memberships(E)
    for cname in ("hard, UMAP+HDBSCAN", "hard, K-means 60"):
        M = M_all[cname]
        n_cl = n_cross = 0
        for c in range(M.shape[1]):
            n_idx = [i for i in needs if M[i, c] == 1]; a_idx = [i for i in assets if M[i, c] == 1]
            if not n_idx or not a_idx:
                continue
            n_cl += 1
            n_cross += any(not (field[items[i]["paper"]] & field[items[k]["paper"]]) for i in n_idx for k in a_idx)
        res[f"A_clusters_{cname}"] = {"clusters_with_need_and_asset": n_cl,
                                      "of_these_with_need_and_asset_of_different_disciplines": n_cross}

    papers = sorted(key)
    idx = {kind: {p: [i for i in r2 if items[i]["paper"] == p and items[i]["label"] == kind] for p in papers}
           for kind in ("need", "asset")}
    pairs = [(a, b) for a in papers for b in papers if a < b]
    for cname in ("graded, HDBSCAN", "graded, centers, T=0.05"):
        M = M_all[cname]
        L = {p: M[idx["need"][p]].mean(axis=0) for p in papers}
        A = {p: M[idx["asset"][p]].mean(axis=0) for p in papers}
        T = {p: M[idx["need"][p] + idx["asset"][p]].mean(axis=0) for p in papers}
        v = {"needs_x_assets": [L[a] @ A[b] + L[b] @ A[a] for a, b in pairs],
             "needs_x_needs": [L[a] @ L[b] for a, b in pairs],
             "assets_x_assets": [A[a] @ A[b] for a, b in pairs],
             "all_items": [T[a] @ T[b] for a, b in pairs]}
        names = list(v)
        res[f"B_rank_correlation_{cname}"] = {f"{x} ~ {y}": round(float(spearmanr(v[x], v[y])[0]), 2)
                                              for n, x in enumerate(names) for y in names[n + 1:]}
    (base.OUT / "results_fields_views.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
