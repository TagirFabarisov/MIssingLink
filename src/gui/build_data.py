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

Usage: python build_data.py              all analysed papers          -> data/         (stays on this computer)
       python build_data.py --public     the random sample of papers  -> data_public/  (published with the code)
       python build_data.py --set serval the papers of a unit, described by src/describe_papers.py -> data_serval/
       add --links to only add the years and the links between papers to data that is already built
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
V1 = HERE.parent.parent / "experiments" / "method01"     # profiles and paper texts, kept on this computer only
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


SUBJECT_END = re.compile(r"\s*(?::|–|—|\(|;| - | for | of | in | on | with | via | using | applied to | under | based on ).*$")
GENERIC = {"studies", "science", "sciences", "research", "analysis", "theory", "systems", "methods", "engineering", "learning", "data",
           "evaluation", "management", "modeling", "modelling", "optimization", "design", "development", "applications", "technology",
           "processing", "detection", "general", "policy", "history", "education"}
SMALL = {"and", "the", "for", "with", "from"}


def subject_phrases(field):
    """The subject phrases of a field line: what stands before the first colon, dash or preposition, without
    text in brackets, split at slashes, commas and 'and'. 'Software engineering / machine learning for source
    code (...)' gives 'Software engineering' and 'machine learning'."""
    head = re.sub(r"\s+", " ", re.sub(r"\([^)]*(\)|$)", " ", field.split(":")[0]))
    return [q for q in (SUBJECT_END.sub("", part).strip() for part in re.split(r"\s*/\s*|,| and | & ", head)) if q]


def group_names(papers, labels):
    """A name for each group: its two most characteristic subject phrases, taken from the field lines of its
    papers. A phrase counts when it ends a subject phrase ('machine learning' in 'adversarial machine learning'),
    so the name is never a cut-off fragment. A phrase scores higher the more often it occurs in the group, the
    larger the share of all its occurrences that fall in this group, and the longer it is. Groups without such
    a phrase are named by their characteristic words."""
    count, shown = defaultdict(Counter), {}
    for p, g in zip(papers, labels):
        seen = set()
        for phrase in subject_phrases(p["field"]):
            words = [(m.group().lower(), m.start()) for m in re.finditer(r"[A-Za-z][A-Za-z\-]{2,}", phrase) if m.group().lower() not in SMALL]
            for k in (1, 2, 3):
                if len(words) < k or (k == 1 and (words[-1][0] in GENERIC or words[-1][0].endswith(("al", "ive", "ous", "ary")))):   # no lone general word or adjective
                    continue
                key = " ".join(w for w, _ in words[-k:])
                if key not in seen:
                    seen.add(key)
                    count[g][key] += 1
                    text = phrase[words[-k][1]:]
                    shown.setdefault(key, text[0].upper() + text[1:])
    groups = sorted(set(labels))
    total = Counter()
    for g in groups:
        total.update(count[g])
    fallback, names = None, {}
    for g in groups:
        score = {key: n * (n / total[key]) * (1, 1.3, 1.45)[len(key.split()) - 1] for key, n in count[g].items()}
        picked = []
        for key in sorted(score, key=lambda t: (-score[t], t)):
            if not any(set(key.split()) & set(q.split()) for q in picked):
                picked.append(key)
            if len(picked) == 2:
                break
        if picked:
            names[g] = " · ".join(shown[t] for t in picked)
        else:
            fallback = fallback or word_names(papers, labels)
            names[g] = fallback[g]
    return names


def word_names(papers, labels):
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


def paper_years(sets):
    """Publication year of every analysed paper, looked up in the ORBilu catalogue by the record number.
    A paper that is not in the catalogue has no year (None) and is never hidden by the year filter."""
    import csv
    csv.field_size_limit(10 ** 9)
    root = HERE.parent.parent
    catalogue = {}
    for name in ("orbilu_catalogue.csv", "orbilu_metadata.csv"):          # the second one exists on this computer only
        f = root / "data" / name
        if f.exists():
            with open(f, newline="") as fh:
                for r in csv.DictReader(fh):
                    if r["year"].isdigit():
                        catalogue[r["id"]] = int(r["year"])
    years = {}
    for ev in sets:
        for pid, k in json.loads((V1 / ev / "key.json").read_text()).items():
            rec = k["id"] if isinstance(k, dict) else "10993/" + (re.findall(r"(\d+)$", k) or [""])[0]
            years[pid] = catalogue.get(rec)
    return years


def paper_links(E, item_paper, item_kind, item_text, n_links=5):
    """Links between papers, shown when a paper is selected in the viewer.
      fills  the papers whose assets are closest in wording to something this paper lacks
      helps  the papers whose needs are closest in wording to something this paper has
    The closeness is the largest cosine similarity between one item of each paper. Nothing is judged."""
    item_paper, item_kind = np.array(item_paper), np.array(item_kind)
    papers = list(dict.fromkeys(item_paper.tolist()))
    S = E @ E.T
    out = {}
    for pid in papers:
        out[pid] = {}
        for name, mine, theirs in (("fills", "lacks", "has"), ("helps", "has", "lacks")):
            rows = np.where((item_paper == pid) & (item_kind == mine))[0]
            best = []
            for other in papers:
                cols = np.where((item_paper == other) & (item_kind == theirs))[0]
                if other == pid or not len(rows) or not len(cols):
                    continue
                sub = S[np.ix_(rows, cols)]
                r, c = np.unravel_index(sub.argmax(), sub.shape)
                best.append((float(sub[r, c]), other, str(item_text[rows[r]]), str(item_text[cols[c]])))
            best.sort(reverse=True)
            out[pid][name] = [{"paper": o, "sim": round(s, 3), "mine": a, "theirs": b} for s, o, a, b in best[:n_links]]
    return out


def papers_of_set(name):
    """The papers of one unit as described by src/describe_papers.py (data/<name>/): the record of the catalogue,
    the lists the model wrote, and the text they were written from."""
    base = HERE.parent.parent / "data" / name
    papers = []
    for r in json.loads((base / "papers.json").read_text()):
        f = base / "profiles" / f"{r['num']}.json"
        if not f.exists():
            continue
        p = json.loads(f.read_text())
        uni = set(r["unilu_authors"])
        papers.append({"id": r["id"], "title": r["title"], "field": p.get("field", ""), "summary": p.get("summary", ""), "year": r["year"],
                       "authors": [{"name": short_name(a)[0], "unilu": a in uni} for a in r["all_authors"]],
                       "source": p.get("source", "full text"),
                       "has": [x["neutral"] for x in p["has"]],
                       "lacks": [re.sub(r"^Needs (\w)", lambda m: m.group(1).upper(), x["neutral"]) for x in p["lacks"]],
                       "text": json.loads((base / "text" / f"{r['num']}.txt").read_text())["text"]})
    return papers


def main():
    name = sys.argv[sys.argv.index("--set") + 1].lower() if "--set" in sys.argv else None
    public = "--public" in sys.argv
    sets = ("eval2",) if public else ("eval1", "eval2")     # eval1 holds the reference papers, which are not published
    out_dir = HERE / (f"data_{name}" if name else "data_public" if public else "data")
    out_dir.mkdir(exist_ok=True)
    years = {} if name else paper_years(sets)
    if "--years" in sys.argv or "--links" in sys.argv:    # only add years and links to data that is already built
        tree = json.loads((out_dir / "tree.json").read_text())
        z = np.load(out_dir / "vectors.npz", allow_pickle=False)
        links = paper_links(z["items"], z["item_paper"], z["item_kind"], z["item_text"])
        for p in tree["papers"]:
            p["year"] = years.get(p["id"])
            p.update(links[p["id"]])
        (out_dir / "tree.json").write_text(json.dumps(tree))
        print("years and links added to", len(tree["papers"]), "papers | without year:", sum(p["year"] is None for p in tree["papers"]))
        return
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL)
    papers, items = papers_of_set(name) if name else [], []
    for p in papers:
        for kind in ("has", "lacks"):
            for t in p[kind]:
                items.append({"paper": p["id"], "kind": kind, "text": t})
    for ev in ([] if name else sets):
        authors = json.loads((V1 / ev / "authors.json").read_text())
        for f in sorted((V1 / ev / "profiles").glob("*.json")):
            p = json.loads(f.read_text())
            pid = f.stem
            names = [short_name(a) for a in authors.get(pid, [])]
            papers.append({"id": pid, "title": p.get("title", pid), "field": p.get("field", ""),
                           "summary": p.get("summary", ""), "year": years.get(pid),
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
        text = p.pop("text", None) or Path(p.pop("text_file")).read_text(errors="ignore")
        c = model.encode(chunks(text), normalize_embeddings=True, show_progress_bar=False)
        text_vecs.append(unit(c.mean(axis=0)))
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
                names[g] = w_names.get(key, w_names.get(f"{v}|{g}", names[g]))      # by the exact set of papers, or by view and group number
        words = group_words(papers, groups)
        out["views"][v] = {
            "groups": [{"id": int(g), "name": names[g], "branch": int(Counter(branches[groups == g]).most_common(1)[0][0]),
                        "size": int((groups == g).sum()), "words": words[g]} for g in range(N_GROUPS)],
            "papers": {p["id"]: {"group": int(groups[k]), "member": [round(float(x), 3) for x in member[k]]}
                       for k, p in enumerate(papers)},
        }
        store[f"paper_{v}"] = P
        store[f"group_{v}"] = groups
    links = paper_links(E, [x["paper"] for x in items], [x["kind"] for x in items], [x["text"] for x in items])
    for p in papers:
        p.update(links[p["id"]])
    (out_dir / "tree.json").write_text(json.dumps(out))
    np.savez_compressed(out_dir / "vectors.npz", **store)
    for v in VIEWS:
        print(v, [(g["name"], g["size"], g["branch"]) for g in out["views"][v]["groups"]])
    print("papers", len(papers), "items", len(items), "researchers",
          len({a["name"] for p in papers for a in p["authors"]}), "of the university",
          len({a["name"] for p in papers for a in p["authors"] if a["unilu"]}))


if __name__ == "__main__":
    main()
