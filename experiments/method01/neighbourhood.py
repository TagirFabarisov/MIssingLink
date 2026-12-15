"""Step 4 of the proposed method (notes/03): the neighbourhood defined by absences.

Input: <eval>/checked_candidates_embed10.json (lack-asset candidates with model verdicts),
       <eval>/authors.json (paper label -> list of "FAMILY, Given"), <eval>/profiles/*.json,
       data/papers_all.jsonl (ORBilu records, for the co-author network).

Definitions
- score of an accepted link: fills = 1, partly = 0.5, no = 0.
- directed coverage c(i <- j): for each lack of paper i, the best score of any asset of paper j;
  summed and divided by the number of i's lacks (0..1). "How much of what i lacks does j have."
- pair strength = c(i <- j) + c(j <- i); mutual if both are > 0.
- existing tie: the two papers share an author, or an author of one has co-authored any ORBilu
  paper with an author of the other (names matched as FAMILY + first initial).
- topical similarity: cosine of text embeddings of the two papers' one-paragraph summaries
  (reported next to the strength, never mixed into it).
- groups: three papers in which every pair has strength > 0; marked "cycle" when the lacks can be
  followed round the three papers in one direction.
- hubs: papers whose assets cover lacks of many other papers.

Usage: ../../.venv/bin/python neighbourhood.py eval1
Writes <eval>/neighbourhood.json and <eval>/NEIGHBOURHOOD.md.
"""
import itertools
import json
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

SCORE = {"fills": 1.0, "partly": 0.5, "no": 0.0}
ROOT = Path(__file__).resolve().parents[2]


def norm(name):
    fam, _, given = name.partition(",")
    fam = unicodedata.normalize("NFKD", fam).encode("ascii", "ignore").decode().strip().upper()
    given = given.strip()
    return f"{fam} {given[:1].upper()}" if given else fam


def coauthor_pairs(names_of_interest):
    """Pairs of people (normalised names) who co-authored any ORBilu record."""
    pairs = set()
    with open(ROOT / "data" / "papers_all.jsonl") as f:
        for line in f:
            p = json.loads(line)
            names = {norm(f'{a["family"]}, {a["given"]}') for a in p["authors"]} & names_of_interest
            for a, b in itertools.combinations(sorted(names), 2):
                pairs.add((a, b))
    return pairs


def main():
    d = Path(sys.argv[1])
    C = json.loads((d / "checked_candidates_embed10.json").read_text())
    profiles = {f.stem: json.loads(f.read_text()) for f in sorted((d / "profiles").glob("*.json"))}
    authors = {k: [norm(n) for n in v] for k, v in json.loads((d / "authors.json").read_text()).items()}
    papers = sorted(profiles)

    # directed coverage
    best = defaultdict(float)  # (i, lack_id, j) -> best score
    links = defaultdict(list)  # (i, j) -> accepted links (i's lack <- j's asset)
    for c in C:
        i, j, s = c["lack"]["paper"], c["asset"]["paper"], SCORE[c["verdict"]["verdict"]]
        best[(i, c["lack"]["id"], j)] = max(best[(i, c["lack"]["id"], j)], s)
        if s > 0:
            links[(i, j)].append({"lack": c["lack"]["id"], "asset": c["asset"]["id"], "verdict": c["verdict"]["verdict"],
                                  "lack_text": c["lack"]["neutral"], "asset_text": c["asset"]["neutral"],
                                  "joint_work": c["verdict"]["joint_work"]})
    cov = {}
    for i in papers:
        nl = max(1, len(profiles[i]["lacks"]))
        for j in papers:
            if i != j:
                cov[(i, j)] = sum(best[(i, l["id"], j)] for l in profiles[i]["lacks"]) / nl

    # existing ties
    people = {n for v in authors.values() for n in v}
    co = coauthor_pairs(people)
    def tie(a, b):
        shared = set(authors.get(a, [])) & set(authors.get(b, []))
        if shared:
            return "shared author: " + ", ".join(sorted(shared))
        for x in authors.get(a, []):
            for y in authors.get(b, []):
                if tuple(sorted((x, y))) in co:
                    return f"co-authors on ORBilu: {x} / {y}"
        return ""

    # topical similarity
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("BAAI/bge-base-en-v1.5")
    E = m.encode([f'{profiles[p]["field"]}. {profiles[p]["summary"]}' for p in papers], normalize_embeddings=True)
    topic = {(a, b): float(E[x] @ E[y]) for x, a in enumerate(papers) for y, b in enumerate(papers) if a != b}

    pairs = []
    for a, b in itertools.combinations(papers, 2):
        s = cov[(a, b)] + cov[(b, a)]
        if s > 0:
            pairs.append({"a": a, "b": b, "a_lacks_covered_by_b": round(cov[(a, b)], 2), "b_lacks_covered_by_a": round(cov[(b, a)], 2),
                          "strength": round(s, 2), "mutual": cov[(a, b)] > 0 and cov[(b, a)] > 0,
                          "topical_similarity": round(topic[(a, b)], 2), "existing_tie": tie(a, b),
                          "links_a_from_b": links[(a, b)], "links_b_from_a": links[(b, a)]})
    pairs.sort(key=lambda p: (-p["strength"], -p["mutual"]))
    all_topic = [topic[(a, b)] for a, b in itertools.combinations(papers, 2)]
    for p in pairs:  # rank 1 = most similar, computed on unrounded values
        p["topical_rank"] = 1 + sum(1 for t in all_topic if t > topic[(p["a"], p["b"])])

    linked = {frozenset((p["a"], p["b"])) for p in pairs}
    groups = []
    for x, y, z in itertools.combinations(papers, 3):
        if all(frozenset(e) in linked for e in ((x, y), (y, z), (x, z))):
            cyc = any(cov[(p, q)] > 0 and cov[(q, r)] > 0 and cov[(r, p)] > 0
                      for p, q, r in ((x, y, z), (x, z, y)))
            st = sum(cov[(p, q)] for p in (x, y, z) for q in (x, y, z) if p != q)
            groups.append({"papers": [x, y, z], "strength": round(st, 2), "cycle": cyc,
                           "existing_ties": [t for t in (tie(x, y), tie(y, z), tie(x, z)) if t]})
    groups.sort(key=lambda g: -g["strength"])

    hubs = sorted(({"paper": j, "covers_lacks_of": sorted(i for i in papers if i != j and cov[(i, j)] > 0)} for j in papers),
                  key=lambda h: -len(h["covers_lacks_of"]))

    out = {"pairs": pairs, "groups": groups, "hubs": hubs, "n_papers": len(papers), "n_pairs_total": len(papers) * (len(papers) - 1) // 2}
    (d / "neighbourhood.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))

    title = lambda p: profiles[p]["title"][:60]
    md = [f"# Neighbourhood by absences — {d.name}", "",
          f"{len(papers)} papers, {out['n_pairs_total']} pairs; {len(pairs)} pairs with at least one accepted lack-asset link.", "",
          "## New suggestions (no existing tie), by strength", "",
          "| a | b | a's lacks covered by b | b's lacks covered by a | mutual | topical similarity (rank) |", "|---|---|---|---|---|---|"]
    for p in pairs:
        if not p["existing_tie"]:
            md.append(f'| {p["a"]} {title(p["a"])} | {p["b"]} {title(p["b"])} | {p["a_lacks_covered_by_b"]} | {p["b_lacks_covered_by_a"]} | {"yes" if p["mutual"] else ""} | {p["topical_similarity"]} ({p["topical_rank"]}) |')
    md += ["", "## Already connected (existing ties)", "", "| a | b | strength | tie |", "|---|---|---|---|"]
    for p in pairs:
        if p["existing_tie"]:
            md.append(f'| {p["a"]} | {p["b"]} | {p["strength"]} | {p["existing_tie"]} |')
    md += ["", "## Groups of three (every pair linked)", ""]
    for g in groups[:15]:
        md.append(f'- {", ".join(g["papers"])}: strength {g["strength"]}{", cycle" if g["cycle"] else ""}{"; ties: " + "; ".join(g["existing_ties"]) if g["existing_ties"] else ""}')
    md += ["", "## Hubs (whose assets cover lacks of most other papers)", ""]
    for h in hubs[:8]:
        md.append(f'- {h["paper"]} {title(h["paper"])}: covers {len(h["covers_lacks_of"])} papers ({", ".join(h["covers_lacks_of"])})')
    (d / "NEIGHBOURHOOD.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
