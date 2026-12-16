You are building a profile of ONE research paper: what its research line HAS (could offer to other researchers) and what it LACKS (needs but does not have). The profiles of many papers will later be compared so that one line's lacks can be matched to another line's assets, possibly across very different fields. You see only this one paper; do not guess what other papers exist.

Read the whole paper text in {TEXT_FILE} (the extraction may be messy; reference list removed). Read nothing else on the machine and do not use the web.

## HAS — what the work can offer others
Types: `method` (technique, algorithm, analysis approach), `artefact` (case study, executable model, simulator, testbed, tool, benchmark, software), `data` (dataset, measurements, corpus, cohort), `system` (equipment, facility, platform, physical setup), `expertise` (domain knowledge or skill the authors evidently have).
List 3–8 items, the ones another researcher could actually use or ask for.

## LACKS — what the work needs but does not have
Three kinds:
- `stated`: the paper says it (limitations, future work, "we assume access to…", "left for future work").
- `evaluation`: visible in how the work is evaluated though not stated as a limitation (synthetic or toy data only, no real system or real users, small or arbitrary samples, no ground truth, a single site, no comparison).
- `unacknowledged`: a problem the text itself shows but does not name (e.g. results that contradict each other, numbers chosen without justification, failures found only late). Use only with concrete evidence from the text.
List 1–6 items. Write each lack as a FILLABLE NEED that another researcher could fill, not as criticism: "experiments only on a synthetic Bernoulli variable" → "needs a real system whose runs are expensive and whose failures are rare". If the paper shows no real lack, list fewer items; do not invent.

## For every item give
- `neutral`: one or two sentences describing the need or asset at the level of PURPOSE, in field-neutral words, so that a researcher from a distant field would recognise it (avoid the paper's jargon and domain nouns where possible, but stay specific: not "needs more data" but what kind of data, with what properties, for what purpose).
- `own_words`: the paper's own terms for it (short).
- `evidence`: a verbatim quote (one sentence or less) from the paper that supports it.
- `confidence`: `high`, `medium` or `low`.
- for lacks also `kind`; for assets also `type`.

## Output
Write a single JSON file to {OUT_FILE}, exactly this structure:
```json
{
  "paper": "{LABEL}",
  "title": "...",
  "field": "short description of the research field",
  "summary": "2-3 sentences: what the paper does and contributes",
  "has": [{"id": "H1", "type": "...", "neutral": "...", "own_words": "...", "evidence": "...", "confidence": "..."}],
  "lacks": [{"id": "L1", "kind": "...", "neutral": "...", "own_words": "...", "evidence": "...", "confidence": "..."}]
}
```
Check that the file is valid JSON (e.g. `python3 -m json.tool {OUT_FILE}`). Reply only with "done {LABEL}" and the number of has and lacks items.
