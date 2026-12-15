"""Write a review sheet for human judgement of the suggested links (evaluation 2, precision).

For every paper pair with at least one accepted lack-asset link (neighbourhood.json), list the
links with both evidence quotes, the proposed joint work and the main risk, and a line to mark
plausible / not plausible / cannot judge. Pairs are listed by strength; existing ties last.

Usage: python3 review_sheet.py eval2
Writes <eval>/REVIEW_SHEET.md.
"""
import json
import sys
from pathlib import Path


def main():
    d = Path(sys.argv[1])
    nb = json.loads((d / "neighbourhood.json").read_text())
    profiles = {f.stem: json.loads(f.read_text()) for f in (d / "profiles").glob("*.json")}
    checked = {c["cid"]: c for c in json.loads((d / "checked_candidates_embed10.json").read_text())}

    def paper(p):
        x = profiles[p]
        return f'**{p}** — {x["title"]} *({x["field"]})*'

    def link_block(i, j, links):
        out = []
        for l in links:
            c = checked[f'{i}.{l["lack"]}->{j}.{l["asset"]}']
            out += [f'- *{l["verdict"]}* — {i} lacks ({c["lack"]["kind"]}): {c["lack"]["neutral"]}',
                    f'  - evidence in {i}: "{c["lack"]["evidence"]}"',
                    f'  - {j} has ({c["asset"]["type"]}): {c["asset"]["neutral"]}',
                    f'  - evidence in {j}: "{c["asset"]["evidence"]}"',
                    f'  - joint work: {c["verdict"]["joint_work"]}',
                    f'  - main risk: {c["verdict"]["main_risk"]}']
        return out

    pairs = sorted(nb["pairs"], key=lambda p: (bool(p["existing_tie"]), -p["strength"]))
    md = ["# Review sheet — suggested collaborations (evaluation 2)", "",
          "For each pair: is this a collaboration the two research lines could plausibly start?",
          "Mark one: [ ] plausible  [ ] not plausible  [ ] cannot judge — and add a short reason if useful.", ""]
    for n, p in enumerate(pairs, 1):
        a, b = p["a"], p["b"]
        md += [f'## {n}. {a} – {b}  (strength {p["strength"]}{", mutual" if p["mutual"] else ""}; topical similarity {p["topical_similarity"]}, rank {p["topical_rank"]} of {nb["n_pairs_total"]})', "",
               f'- {paper(a)}', f'- {paper(b)}']
        if p["existing_tie"]:
            md.append(f'- existing tie: {p["existing_tie"]}')
        md.append("")
        if p["links_a_from_b"]:
            md += [f"What {b} could give {a}:"] + link_block(a, b, p["links_a_from_b"]) + [""]
        if p["links_b_from_a"]:
            md += [f"What {a} could give {b}:"] + link_block(b, a, p["links_b_from_a"]) + [""]
        md += ["Judgement: [ ] plausible  [ ] not plausible  [ ] cannot judge — reason:", "", "---", ""]
    (d / "REVIEW_SHEET.md").write_text("\n".join(md))
    print(f"{len(pairs)} pairs written to {d / 'REVIEW_SHEET.md'}")


if __name__ == "__main__":
    main()
