"""Export harvested ORBilu metadata to CSV and draw a random sample of full papers.

Usage:
    python3 sample_orbilu.py --jsonl data/papers_all.jsonl --csv data/orbilu_metadata.csv \
        --n 40 --seed 20261212 --out samples/random01

Sampling rules (one paper per research line, recent, full text available):
  - publication year 2022 or later; journal article or conference paper; abstract present;
  - at least one University of Luxembourg author;
  - open access, with a PDF on ORBilu whose extracted text is at least 15,000 characters
    (to skip abstract-only or poster files);
  - at most one paper per first Uni.lu author, so the sample covers different research lines;
  - not a correction, erratum, retraction or collection of abstracts (by title).
Candidates are shuffled with a fixed seed and tried in order until n papers are collected.
"""
import argparse
import csv
import json
import random
import re
import subprocess
import time
import urllib.request
from pathlib import Path

NOT_RESEARCH = re.compile(r"^\s*(author correction|correction|erratum|corrigendum|retraction)\b"
                          r"|\babstracts of\b|book of abstracts", re.I)
UA = {"User-Agent": "research-collab-graph/0.1"}


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def unilu_authors(p):
    return [a for a in p["authors"] if a["is_unilu"]]


def export_csv(papers, path):
    cols = ["id", "year", "genre", "title", "venue", "doi", "open_access", "keywords",
            "unilu_authors", "unilu_units", "all_authors", "disciplines_sets", "abstract"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for p in papers:
            ua = unilu_authors(p)
            w.writerow([
                p["id"], p["year"], p["genre"], p["title"], p["venue"], p["doi"], p["open_access"],
                "; ".join(p["keywords"]),
                "; ".join(f'{a["family"]}, {a["given"]}' for a in ua),
                "; ".join(sorted({u for a in ua for u in a["unilu_units"] if u})),
                "; ".join(f'{a["family"]}, {a["given"]}' for a in p["authors"]),
                " ".join(s for s in p["sets"] if s.startswith("class_")),
                p["abstract"],
            ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", default="data/papers_all.jsonl")
    ap.add_argument("--csv", default="data/orbilu_metadata.csv")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261212)
    ap.add_argument("--min-year", type=int, default=2022)
    ap.add_argument("--out", default="samples/random01")
    args = ap.parse_args()

    papers = [json.loads(l) for l in open(args.jsonl)]
    export_csv(papers, args.csv)
    print(f"{len(papers)} records exported to {args.csv}")

    pool = [p for p in papers
            if (p["year"] or 0) >= args.min_year and p["open_access"] and p["abstract"]
            and re.search(r"journal article|conference paper", p["genre"], re.I) and unilu_authors(p)]
    print(f"{len(pool)} candidates after filters")
    random.Random(args.seed).shuffle(pool)

    out = Path(args.out)
    (out / "pdfs").mkdir(parents=True, exist_ok=True)
    (out / "text").mkdir(parents=True, exist_ok=True)
    seen_lines, chosen, tried = set(), [], 0
    for p in pool:
        if len(chosen) >= args.n:
            break
        # excluded after shuffling, so adding this rule does not change the draw order
        if NOT_RESEARCH.search(p["title"]):
            continue
        first = unilu_authors(p)[0]
        line_key = (first["family"].upper(), first["given"][:1].upper())
        if line_key in seen_lines:
            continue
        tried += 1
        num = p["id"].split("/")[-1]
        try:
            page = get(f"https://orbilu.uni.lu/handle/{p['id']}").decode("utf-8", "ignore")
            m = re.search(r'href="(/bitstream/' + re.escape(p["id"]) + r'/[^"]+\.pdf)"', page)
            if not m:
                continue
            pdf = out / "pdfs" / f"orbilu_{num}.pdf"
            pdf.write_bytes(get("https://orbilu.uni.lu" + m.group(1)))
            text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout
        except Exception as e:
            print("  skip", p["id"], e)
            continue
        finally:
            time.sleep(1)
        if len(text) < 15000:
            pdf.unlink(missing_ok=True)
            continue
        (out / "text" / f"orbilu_{num}.txt").write_text(text)
        seen_lines.add(line_key)
        chosen.append(p)
        print(f"  [{len(chosen)}/{args.n}] {p['id']} {p['year']} {p['title'][:70]}")

    export_csv(chosen, out / "sample.csv")
    (out / "sample_ids.txt").write_text("\n".join(p["id"] for p in chosen) + "\n")
    print(f"done: {len(chosen)} papers (tried {tried}) in {out}")


if __name__ == "__main__":
    main()
