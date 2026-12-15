You are helping with a study on how research collaborations between colleagues at one university could be identified from their publications.

Folder: {INPUT}
It contains 15 plain-text files, P01.txt … P15.txt. Each is the full text of one paper (reference lists removed) by researchers at, or newly joining, the same university. Read ONLY the files in that input/ folder. Do not open, list or search anything else on the machine (not the parent folders, not other folders, not other projects), and do not use the web.

Task: assume the authors of these papers are all colleagues at the same university, and that each paper represents what its authors currently work on. Identify which research collaborations between the authors of these papers would be most promising.

Read every paper fully enough to judge it (the text extraction may be messy; that is fine).

Write three files into {OUTPUT}:

1. `pair_scores.csv` — a score for EVERY one of the 105 unordered pairs of papers. Columns: `paper_a,paper_b,score,one_line_reason`. Score is an integer 0–5 (0 = no sensible collaboration, 5 = highly promising, concrete joint work). Use the full range; be discriminating.

2. `top10.md` — the 10 most promising collaborations, ranked. Each can be a pair or a group of three papers. For each: (a) the papers involved, (b) the concrete joint work you would propose, (c) the specific evidence: short quotes from the papers (with paper id) that support it, (d) what each side brings and what each side gains, (e) your confidence and the main reason it could fail.

3. `paper_notes.md` — for each of the 15 papers, 3–5 lines: what it is about, what it contributes, and anything you noticed that it lacks or would need.

When finished, reply with: the top 10 list (paper ids + one line each), and the 5 highest-scoring pairs from the CSV.
