"""Prepare the input for the two-part rewriting: for each paper, the items of its version 1
profile (id, label, description, own words) and the field line of the profile.

Usage: python3 prepare_inputs.py stage1        -> input/stage1.json (10 random papers, seeded draw)
       python3 prepare_inputs.py stage2 N      -> input/stage2_<k>.json, remaining papers in N files
"""
import json, random, sys
from pathlib import Path

HERE = Path(__file__).parent
V1 = HERE.parent / "method01"
SEED = 20261214


def slim(pid, ev):
    p = json.loads((V1 / ev / "profiles" / f"{pid}.json").read_text())
    items = [{"id": x["id"], "label": "has", "description": x["neutral"], "own_words": x.get("own_words", "")}
             for x in p["has"]]
    items += [{"id": x["id"], "label": "lacks", "description": x["neutral"], "own_words": x.get("own_words", "")}
              for x in p["lacks"]]
    return {"field": p.get("field", ""), "items": items}


def main():
    random_papers = sorted(f.stem for f in (V1 / "eval2" / "profiles").glob("*.json"))
    reference_papers = sorted(f.stem for f in (V1 / "eval1" / "profiles").glob("*.json"))
    rng = random.Random(SEED)
    stage1 = sorted(rng.sample(random_papers, 10))
    if sys.argv[1] == "stage1":
        out = {p: slim(p, "eval2") for p in stage1}
        (HERE / "input" / "stage1.json").write_text(json.dumps(out, indent=1))
        print("stage 1 papers:", stage1, "items:", sum(len(v["items"]) for v in out.values()))
    else:
        n = int(sys.argv[2])
        rest = [(p, "eval2") for p in random_papers if p not in stage1] + [(p, "eval1") for p in reference_papers]
        rng.shuffle(rest)          # every file mixes random and reference papers
        for k in range(n):
            part = sorted(rest[k::n])
            out = {p: slim(p, ev) for p, ev in part}
            (HERE / "input" / f"stage2_{k + 1}.json").write_text(json.dumps(out, indent=1))
            print(f"stage2_{k + 1}:", [p for p, _ in part], "items:", sum(len(v["items"]) for v in out.values()))


if __name__ == "__main__":
    main()
