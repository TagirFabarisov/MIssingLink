"""Two checks of the clustering idea (notes/06) on the profiles that already exist.

No language-model reading is involved: the 55 profiles of version 1 (15 reference papers,
40 random papers) are embedded with the local embedding model and clustered.

Check 1  Do needs and assets mix in the clusters, or do they separate by wording?
Check 2  Do the need-asset pairs that version 1 judged "fills" or "partly" lie in the same
         cluster more often than the pairs it judged "no"?

Two wordings of the needs are compared:
  as_written      the text from the version 1 profile (every need starts with "Needs ...")
  needs_removed   the same text with the leading word "Needs" removed, so that the text
                  describes the resource. This is a mechanical stand-in for the writing
                  rule of note 06, Section 2.1; the rest of the sentence is unchanged.

Usage: ../../.venv/bin/python check_existing_profiles.py
Writes output/results.json, output/clusters_<wording>.md
"""
import json
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

HERE = Path(__file__).parent
V1 = HERE.parent / "method01"
OUT = HERE / "output"
OUT.mkdir(exist_ok=True)
MODEL = "BAAI/bge-base-en-v1.5"
SEED = 20261213
N_SHUFFLES = 1000
K_NEIGHBOURS = 10


def load_items():
    items = []
    for ev in ("eval1", "eval2"):
        for f in sorted((V1 / ev / "profiles").glob("*.json")):
            p = json.loads(f.read_text())
            for x in p.get("has", []):
                items.append({"key": f"{f.stem}.{x['id']}", "paper": f.stem, "set": ev,
                              "label": "asset", "text": x["neutral"]})
            for x in p.get("lacks", []):
                items.append({"key": f"{f.stem}.{x['id']}", "paper": f.stem, "set": ev,
                              "label": "need", "text": x["neutral"]})
    return items


def load_judged():
    judged = []
    for ev in ("eval1", "eval2"):
        for c in json.loads((V1 / ev / "checked_candidates_embed10.json").read_text()):
            need, asset = c["cid"].split("->")
            judged.append({"need": need, "asset": asset, "set": ev, "verdict": c["verdict"]["verdict"]})
    return judged


def remove_needs(text):
    if text.startswith("Needs "):
        rest = text[len("Needs "):]
        return rest[0].upper() + rest[1:]
    return text


def auc(pos, neg):
    """Probability that a random positive has a higher value than a random negative."""
    pos, neg = np.asarray(pos), np.asarray(neg)
    from scipy.stats import rankdata
    ranks = rankdata(np.concatenate([pos, neg]))   # tied values share the average rank
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def neighbour_mixing(E, items):
    """For each item: share of the opposite kind among its nearest items from other papers,
    compared with the share expected if kind played no part (the base rate)."""
    S = E @ E.T
    papers = np.array([x["paper"] for x in items])
    is_need = np.array([x["label"] == "need" for x in items])
    res = {}
    for kind, mask in (("need", is_need), ("asset", ~is_need)):
        obs, base = [], []
        for i in np.where(mask)[0]:
            other = papers != papers[i]
            idx = np.where(other)[0]
            top = idx[np.argsort(-S[i, idx])[:K_NEIGHBOURS]]
            obs.append(np.mean(is_need[top] != is_need[i]))
            base.append(np.mean(is_need[idx] != is_need[i]))
        res[kind] = {"opposite_kind_among_neighbours": round(float(np.mean(obs)), 3),
                     "expected_if_kind_irrelevant": round(float(np.mean(base)), 3)}
    return res


def cluster_stats(labels, items, rng):
    """Check 1 for one clustering. Label -1 = not assigned to any cluster."""
    labels = np.asarray(labels)
    papers = np.array([x["paper"] for x in items])
    is_need = np.array([x["label"] == "need" for x in items])
    ids = [c for c in np.unique(labels) if c >= 0]

    def measures(need_flags):
        mixed = cross = 0
        need_reached = np.zeros(len(items), bool)
        for c in ids:
            m = labels == c
            n_idx, a_idx = np.where(m & need_flags)[0], np.where(m & ~need_flags)[0]
            if len(n_idx) and len(a_idx):
                mixed += 1
                reach = [i for i in n_idx if np.any(papers[a_idx] != papers[i])]
                if reach:
                    cross += 1
                    need_reached[reach] = True
        return mixed / len(ids), cross / len(ids), need_reached.sum() / need_flags.sum()

    obs = measures(is_need)
    shuffled = np.array([measures(rng.permutation(is_need)) for _ in range(N_SHUFFLES)])
    exp = shuffled.mean(axis=0)
    sizes = [int((labels == c).sum()) for c in ids]
    n_papers = [len(set(papers[labels == c])) for c in ids]
    names = ("clusters_with_both_kinds", "clusters_with_need_and_asset_of_different_papers",
             "needs_in_a_cluster_with_an_asset_of_another_paper")
    return {
        "n_clusters": len(ids),
        "unassigned_share": round(float(np.mean(labels < 0)), 3),
        "median_cluster_size": float(np.median(sizes)),
        "largest_cluster": max(sizes),
        "median_papers_per_cluster": float(np.median(n_papers)),
        **{n: {"observed": round(float(o), 3), "expected_if_kind_irrelevant": round(float(e), 3)}
           for n, o, e in zip(names, obs, exp)},
    }


def judged_stats(labels, E, items, judged):
    """Check 2 for one clustering."""
    pos = {x["key"]: i for i, x in enumerate(items)}
    labels = np.asarray(labels)
    by = defaultdict(list)
    for j in judged:
        a, b = pos[j["need"]], pos[j["asset"]]
        by[j["verdict"]].append(labels[a] >= 0 and labels[a] == labels[b])
    res = {v: {"pairs": len(x), "same_cluster": int(sum(x)), "share": round(float(np.mean(x)), 3)}
           for v, x in by.items()}
    linked = by["fills"] + by["partly"]
    res["fills_or_partly"] = {"pairs": len(linked), "same_cluster": int(sum(linked)),
                              "share": round(float(np.mean(linked)), 3)}
    # all need-asset pairs of different papers inside the same paper set, as a reference rate
    same = total = 0
    for ev in ("eval1", "eval2"):
        n_idx = [i for i, x in enumerate(items) if x["set"] == ev and x["label"] == "need"]
        a_idx = [i for i, x in enumerate(items) if x["set"] == ev and x["label"] == "asset"]
        for i in n_idx:
            for k in a_idx:
                if items[i]["paper"] != items[k]["paper"]:
                    total += 1
                    same += labels[i] >= 0 and labels[i] == labels[k]
    res["all_pairs_of_different_papers"] = {"pairs": total, "same_cluster": int(same),
                                            "share": round(same / total, 4)}
    return res


def similarity_by_verdict(E, items, judged):
    pos = {x["key"]: i for i, x in enumerate(items)}
    by = defaultdict(list)
    for j in judged:
        by[j["verdict"]].append(float(E[pos[j["need"]]] @ E[pos[j["asset"]]]))
    res = {v: {"pairs": len(x), "mean_similarity": round(float(np.mean(x)), 3)} for v, x in by.items()}
    res["separation_fills_or_partly_from_no"] = round(auc(by["fills"] + by["partly"], by["no"]), 3)
    res["separation_fills_from_no"] = round(auc(by["fills"], by["no"]), 3)
    return res


def clusterings(E):
    """Named clusterings of the same vectors. Label -1 = unassigned."""
    out = {}
    from evoc import EVoC
    ev = EVoC()
    ev.fit(E.astype(np.float32))
    for depth, lab in enumerate(ev.cluster_layers_):
        out[f"EVoC_layer{depth}"] = np.asarray(lab)
    import umap
    from sklearn.cluster import HDBSCAN, KMeans
    low = umap.UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                    random_state=SEED).fit_transform(E)
    out["UMAP_HDBSCAN"] = HDBSCAN(min_cluster_size=5).fit_predict(low)
    out["KMeans_60"] = KMeans(n_clusters=60, n_init=10, random_state=SEED).fit_predict(E)
    return out


def write_clusters(path, labels, items, texts):
    labels = np.asarray(labels)
    lines = []
    for c in sorted(set(labels[labels >= 0]), key=lambda c: -int((labels == c).sum())):
        idx = np.where(labels == c)[0]
        kinds = Counter(items[i]["label"] for i in idx)
        lines.append(f"\n## Cluster {c}: {len(idx)} items, {kinds['need']} needs, {kinds['asset']} assets, "
                     f"{len(set(items[i]['paper'] for i in idx))} papers\n")
        for i in sorted(idx, key=lambda i: (items[i]["label"], items[i]["key"])):
            lines.append(f"- **{items[i]['label']}** {items[i]['key']}: {texts[i][:230]}")
    path.write_text("\n".join(lines) + "\n")


def main():
    from sentence_transformers import SentenceTransformer
    items = load_items()
    judged = load_judged()
    model = SentenceTransformer(MODEL)
    results = {"model": MODEL, "items": len(items),
               "needs": sum(x["label"] == "need" for x in items),
               "assets": sum(x["label"] == "asset" for x in items),
               "judged_pairs": dict(Counter(j["verdict"] for j in judged)), "wordings": {}}
    for wording in ("as_written", "needs_removed"):
        texts = [x["text"] if wording == "as_written" or x["label"] == "asset" else remove_needs(x["text"])
                 for x in items]
        E = model.encode(texts, normalize_embeddings=True)   # every item encoded the same way
        r = {"neighbour_mixing": neighbour_mixing(E, items),
             "similarity_by_verdict": similarity_by_verdict(E, items, judged), "clusterings": {}}
        for name, lab in clusterings(E).items():
            rng = np.random.default_rng(SEED)
            r["clusterings"][name] = {"check1": cluster_stats(lab, items, rng),
                                      "check2": judged_stats(lab, E, items, judged)}
            if name in ("EVoC_layer0", "UMAP_HDBSCAN"):
                write_clusters(OUT / f"clusters_{wording}_{name}.md", lab, items, texts)
        results["wordings"][wording] = r
    (OUT / "results.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
