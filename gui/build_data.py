"""Prepare the data of the viewer from the version 1 profiles of the 55 analysed papers.

For each of three views, a paper is represented by the mean embedding of
  lacks  the descriptions of what the paper lacks,
  has    the descriptions of what the paper has,
  all    both together.
The papers are grouped by hierarchical clustering (Ward) of these vectors. The hierarchy is cut
at 3 main branches and at 8 groups, which gives the tree: root, branch, group, paper, researcher.
Each paper also receives a graded membership in every group (similarity to the group centers),
which the viewer shows as mixed colours.

For uploads, the script stores one vector per paper computed from its full text, and the vectors
of all single needs and assets.

Usage: python build_data.py            all analysed papers        -> data/         (stays on this computer)
       python build_data.py --public   the random sample of papers -> data_public/  (published with the code)
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = Path(__file__).parent
V1 = HERE.parent / "experiments" / "method01"
MODEL = "BAAI/bge-base-en-v1.5"
N_BRANCHES, N_GROUPS = 3, 8
TEMPERATURE = 0.04
CHUNK_WORDS, MAX_CHUNKS = 180, 60
VIEWS = ("lacks", "has", "all")


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def chunks(text):
    words = text.split()
    out = [" ".join(words[i:i + CHUNK_WORDS]) for i in range(0, len(words), CHUNK_WORDS)]
    return out[:MAX_CHUNKS] or [""]


def short_name(author):
    """'DUPONT, Marie' -> 'M. Dupont' ; upper-case family name marks a university author."""
    fam, _, given = author.partition(",")
    fam = fam.strip()
    return (given.strip()[:1] + ". " if given.strip() else "") + fam.title(), fam.isupper()


def group_names(papers, labels):
    """Characteristic words of each group, from the field line and title of its papers."""
    docs = defaultdict(str)
    for p, g in zip(papers, labels):
        docs[g] += " " + p["field"] + " " + p["title"]
    keys = sorted(docs)
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[A-Za-z][A-Za-z\-]{3,}")
    X = vec.fit_transform([docs[k] for k in keys]).toarray()
    terms = np.array(vec.get_feature_names_out())
    names = {}
    for k, row in zip(keys, X):
        picked = []
        for t in terms[np.argsort(-row)]:
            if not any(set(t.split()) & set(q.split()) for q in picked):
                picked.append(t)
            if len(picked) == 2:
                break
        names[k] = " · ".join(picked)
    return names


def group_words(papers, labels, n_words=9):
    """Characteristic words of each group with a weight in (0, 1], for the word cloud shown when zoomed out.
    Terms come from the field line and the title of the group's papers (TF-IDF across groups)."""
    docs = defaultdict(str)
    for p, g in zip(papers, labels):
        docs[g] += " " + p["field"] + " " + p["title"]
    keys = sorted(docs)
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"[A-Za-z][A-Za-z\-]{3,}")
    X = vec.fit_transform([docs[k] for k in keys]).toarray()
    terms = np.array(vec.get_feature_names_out())
    out = {}
    for k, row in zip(keys, X):
        picked, seen = [], set()
        for i in np.argsort(-row):
            words = set(terms[i].split())
            if row[i] <= 0 or words <= seen:          # every word of the term is already shown
                continue
            picked.append([terms[i], float(row[i])])
            seen |= words
            if len(picked) == n_words:
                break
        top = picked[0][1] if picked else 1.0
        out[k] = [[w, round(s / top, 2)] for w, s in picked]
    return out


def main():
    public = "--public" in sys.argv
    sets = ("eval2",) if public else ("eval1", "eval2")     # eval1 holds the reference papers, which are not published
    out_dir = HERE / ("data_public" if public else "data")
    out_dir.mkdir(exist_ok=True)
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL)
    papers, items = [], []
    for ev in sets:
        authors = json.loads((V1 / ev / "authors.json").read_text())
        for f in sorted((V1 / ev / "profiles").glob("*.json")):
            p = json.loads(f.read_text())
            pid = f.stem
            names = [short_name(a) for a in authors.get(pid, [])]
            papers.append({"id": pid, "title": p.get("title", pid), "field": p.get("field", ""),
                           "summary": p.get("summary", ""),
                           "authors": [{"name": n, "unilu": u} for n, u in names],
                           "has": [x["neutral"] for x in p["has"]],
                           "lacks": [re.sub(r"^Needs (\w)", lambda m: m.group(1).upper(), x["neutral"]) for x in p["lacks"]],
                           "text_file": str(V1 / ev / "texts" / f"{pid}.txt")})
            for kind in ("has", "lacks"):
                for k, t in enumerate(papers[-1][kind]):
                    items.append({"paper": pid, "kind": kind, "text": t})
    E = model.encode([x["text"] for x in items], normalize_embeddings=True, show_progress_bar=False)
    idx = {v: {p["id"]: [i for i, x in enumerate(items) if x["paper"] == p["id"] and (v == "all" or x["kind"] == v)]
               for p in papers} for v in VIEWS}

    text_vecs = []
    for p in papers:
        c = model.encode(chunks(Path(p["text_file"]).read_text(errors="ignore")), normalize_embeddings=True, show_progress_bar=False)
        text_vecs.append(unit(c.mean(axis=0)))
        del p["text_file"]
    text_vecs = np.array(text_vecs)

    out = {"papers": papers, "views": {}}
    store = {"paper_ids": np.array([p["id"] for p in papers]), "text": text_vecs, "items": E,
             "item_paper": np.array([x["paper"] for x in items]), "item_kind": np.array([x["kind"] for x in items]),
             "item_text": np.array([x["text"] for x in items])}
    for v in VIEWS:
        P = unit(np.array([E[idx[v][p["id"]]].mean(axis=0) for p in papers]))
        Z = linkage(P, method="ward")
        groups = fcluster(Z, N_GROUPS, criterion="maxclust") - 1
        branches = fcluster(Z, N_BRANCHES, criterion="maxclust") - 1
        # order groups so that groups of the same branch are neighbours and colours stay with groups
        order = sorted(set(groups), key=lambda g: (Counter(branches[groups == g]).most_common(1)[0][0], -int((groups == g).sum())))
        remap = {g: k for k, g in enumerate(order)}
        groups = np.array([remap[g] for g in groups])
        centers = unit(np.array([P[groups == g].mean(axis=0) for g in range(N_GROUPS)]))
        sim = P @ centers.T
        w = np.exp((sim - sim.max(axis=1, keepdims=True)) / TEMPERATURE)
        member = w / w.sum(axis=1, keepdims=True)
        names = group_names(papers, groups)      # automatic keywords, used when no written name exists
        written = out_dir / "group_names.json"     # names written by hand for an exact set of papers
        if written.exists():
            w_names = json.loads(written.read_text())
            for g in range(N_GROUPS):
                key = v + "|" + " ".join(sorted(p["id"] for k, p in enumerate(papers) if groups[k] == g))
                names[g] = w_names.get(key, names[g])
        words = group_words(papers, groups)
        out["views"][v] = {
            "groups": [{"id": int(g), "name": names[g], "branch": int(Counter(branches[groups == g]).most_common(1)[0][0]),
                        "size": int((groups == g).sum()), "words": words[g]} for g in range(N_GROUPS)],
            "papers": {p["id"]: {"group": int(groups[k]), "member": [round(float(x), 3) for x in member[k]]}
                       for k, p in enumerate(papers)},
        }
        store[f"paper_{v}"] = P
        store[f"group_{v}"] = groups
    (out_dir / "tree.json").write_text(json.dumps(out))
    np.savez_compressed(out_dir / "vectors.npz", **store)
    for v in VIEWS:
        print(v, [(g["name"], g["size"], g["branch"]) for g in out["views"][v]["groups"]])
    print("papers", len(papers), "items", len(items), "researchers",
          len({a["name"] for p in papers for a in p["authors"]}), "of the university",
          len({a["name"] for p in papers for a in p["authors"] if a["unilu"]}))


if __name__ == "__main__":
    main()
