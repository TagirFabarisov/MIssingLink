# MissingLink

MissingLink searches for research collaborations that a search by topic does not find.

## Where the idea comes from

Three researchers at the University of Luxembourg started a collaboration by chance. Their topics
did not overlap, and a tool that matches researchers by topic would not have connected them. The
connection came from what each of them did not have. One had a verification method and no realistic
use case. Another had a causal model and no executable system to test it on. The third had the
executable system.

MissingLink applies this observation to a whole repository. It describes each paper by what it
**has** and by what it **lacks**. It then compares researchers through both lists, and mainly
through what they lack.

## What it does

- It harvests the public catalogue of ORBilu, the repository of the University of Luxembourg.
  The harvested catalogue is in `data/orbilu_catalogue.csv`.
- A language model reads a paper and lists what the paper has (methods, data, systems, expertise)
  and what it lacks (stated limitations, missing data, missing validation).
- The viewer shows the analysed papers as a tree of eight groups. The nodes are the papers or
  their authors. Zooming out leaves the groups, and zooming in shows one group.
- An uploaded paper is placed next to the papers whose text is closest to it. The comparison runs
  on your own computer.

## Start the viewer

```bash
pip install -r gui/requirements.txt
python gui/server.py
```

Then open http://127.0.0.1:8765. The first start downloads the embedding model once (about 440 MB).
Uploading a PDF needs `pdftotext` (part of poppler).

## Status

This is ongoing research and the method is not settled. The viewer ships with a random sample of
40 ORBilu papers. A language model wrote their descriptions, and the authors of the papers have
not checked them.
