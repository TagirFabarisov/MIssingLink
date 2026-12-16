"""Harvest publication records from ORBilu (University of Luxembourg repository).

Uses the public OAI-PMH interface (https://orbilu.uni.lu/oai/request) with the
MODS metadata format, which carries abstracts, author keywords, ORCID ids and,
for Uni.lu authors, their research unit (e.g. "SnT > SVV").

Output: one JSON object per publication, one per line (papers.jsonl).

Usage:
    python3 harvest_orbilu.py --set class_c05 --out data/papers_cs.jsonl
    python3 harvest_orbilu.py --set class_c05 --min-year 2018 --max-pages 3   # quick sample
"""
import argparse
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://orbilu.uni.lu/oai/request"
NS = {
    "oai": "http://www.openarchives.org/OAI/2.0/",
    "mods": "http://www.loc.gov/mods/v3",
}


def fetch(params, retries=4):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-collab-graph/0.1"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # network hiccup: wait and retry
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def text(el):
    return (el.text or "").strip() if el is not None else ""


def parse_record(rec):
    header = rec.find("oai:header", NS)
    if header is None or header.get("status") == "deleted":
        return None
    mods = rec.find("oai:metadata/mods:mods", NS)
    if mods is None:
        return None

    authors = []
    for name in mods.findall("mods:name", NS):
        roles = [text(r) for r in name.findall("mods:role/mods:roleTerm", NS)]
        if roles and "aut" not in roles and "author" not in roles:
            continue
        family = text(name.find("mods:namePart[@type='family']", NS))
        given = text(name.find("mods:namePart[@type='given']", NS))
        affs = [text(a) for a in name.findall("mods:affiliation", NS)]
        orcid = ""
        for ni in name.findall("mods:nameIdentifier", NS):
            if "orcid" in (ni.get("type", "") + text(ni)).lower():
                orcid = text(ni).replace("https://orcid.org/", "")
        unilu = [a for a in affs if a.startswith("University of Luxembourg")]
        authors.append({
            "family": family,
            "given": given,
            "orcid": orcid,
            "affiliations": affs,
            "unilu_units": [a.split(" > ", 1)[1] if " > " in a else "" for a in unilu],
            "is_unilu": bool(unilu),
        })

    date = text(mods.find("mods:originInfo/mods:dateIssued", NS))
    year = int(date[:4]) if date[:4].isdigit() else None
    keywords = [text(t) for t in mods.findall("mods:subject/mods:topic", NS) if text(t)]
    urls = [text(u) for u in mods.findall(".//mods:location/mods:url", NS)]
    doi = text(mods.find("mods:identifier[@type='doi']", NS))
    host = text(mods.find("mods:relatedItem[@type='host']/mods:titleInfo/mods:title", NS))
    access = [text(a) for a in mods.findall("mods:accessCondition", NS)]

    return {
        "id": text(header.find("oai:identifier", NS)).replace("oai:orbilu.uni.lu:", ""),
        "title": text(mods.find("mods:titleInfo/mods:title", NS)),
        "abstract": text(mods.find("mods:abstract", NS)),
        "keywords": keywords,
        "year": year,
        "genre": text(mods.find("mods:genre", NS)),
        "venue": host,
        "doi": doi,
        "urls": urls,
        "open_access": any("open access" in a.lower() for a in access),
        "authors": authors,
        "sets": [text(s) for s in header.findall("oai:setSpec", NS)],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="class_c05", help="OAI set, e.g. class_c05 (computer science); '' for all")
    ap.add_argument("--out", default="data/papers.jsonl")
    ap.add_argument("--min-year", type=int, default=0, help="keep only publications from this year on")
    ap.add_argument("--max-pages", type=int, default=0, help="stop after N pages of 100 (0 = all)")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    params = {"verb": "ListRecords", "metadataPrefix": "mods"}
    if args.set:
        params["set"] = args.set

    kept = seen = pages = 0
    with out.open("w") as f:
        while True:
            root = ET.fromstring(fetch(params))
            for rec in root.iterfind(".//oai:record", NS):
                seen += 1
                p = parse_record(rec)
                if not p or not any(a["is_unilu"] for a in p["authors"]):
                    continue
                if args.min_year and (p["year"] or 0) < args.min_year:
                    continue
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
                kept += 1
            pages += 1
            tok = root.find(".//oai:resumptionToken", NS)
            total = tok.get("completeListSize") if tok is not None else "?"
            print(f"page {pages}: seen {seen}/{total}, kept {kept}", flush=True)
            if tok is None or not (tok.text or "").strip() or (args.max_pages and pages >= args.max_pages):
                break
            params = {"verb": "ListRecords", "resumptionToken": tok.text.strip()}
            time.sleep(1)  # be polite to the university server
    print(f"done: {kept} records written to {out}")


if __name__ == "__main__":
    main()
