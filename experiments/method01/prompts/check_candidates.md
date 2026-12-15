You are checking proposed links between research papers. Each candidate pairs a LACK of one paper (something that research line needs but does not have) with an ASSET of another paper (something that line has and could offer). The candidates were found by a crude text similarity and many will be wrong.

Input: {CAND_FILE} (a JSON list of candidates; each has the lack and the asset with a field-neutral description, the paper's own words and a verbatim evidence quote) and the one-paragraph profiles of the papers in {PROFILE_DIR}/*.json (read only the fields "title", "field" and "summary" of each, to know what each paper is about). Read nothing else on the machine and do not use the web.

For EVERY candidate decide whether the asset would genuinely help fill the lack:
- `fills`: the asset directly provides what the lack needs; a concrete joint piece of work follows.
- `partly`: the asset addresses part of the need, or would need substantial adaptation.
- `no`: the match is only verbal, the asset does not address the need, or the two cannot realistically be combined.
Be strict. Matching words, a shared buzzword ("data", "model", "evaluation", "machine learning"), or a generic statement like "B's method could be applied to A's data" is not enough. Ask: would the researcher who has this lack, reading the asset, say "yes, that is what I am missing"?

Write {OUT_FILE}: a JSON list, one object per candidate, in the same order:
```json
{"cid": "...", "verdict": "fills|partly|no", "joint_work": "one sentence, empty if no", "main_risk": "one sentence, empty if no", "reason": "one sentence"}
```
Check that the file is valid JSON. Reply only with the counts of fills / partly / no.
