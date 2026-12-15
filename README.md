# MissingLink

Find who has what your research lacks.

MissingLink looks for research collaborations that a search by topic does not find. Each paper is
described by what it **has** (methods, data, systems, expertise) and by what it **lacks** (stated
limitations, missing data, missing validation). Researchers are then compared through these two
lists, and most of all through what they lack.

The data source is ORBilu, the open repository of the University of Luxembourg
(https://orbilu.uni.lu/).

This is ongoing research. The method is not settled and the results are preliminary.

## Contents

| Path | What it is |
|---|---|
| `harvest_orbilu.py` | Reads the public ORBilu records. |
| `sample_orbilu.py` | Draws a random sample of papers from the harvest. |
| `experiments/` | Scripts and the instructions given to the language model for each test of the method. |
| `gui/` | The viewer. |
| `gui/data_public/` | Viewer data for a random sample of 40 ORBilu papers. |

## The viewer

The viewer shows the analysed papers as a tree: trunk, three main branches, eight groups, and the
papers or their authors as nodes. A paper can be uploaded; it is placed next to the papers whose
text is closest to it. The upload is compared by text similarity only, on your own computer.

Start it:

```bash
pip install -r gui/requirements.txt
python gui/server.py
```

Then open http://127.0.0.1:8765.

On the first start the embedding model (BAAI/bge-base-en-v1.5, about 440 MB) is downloaded once.
Uploading a PDF needs the `pdftotext` program (part of poppler).

## What the published sample contains

`gui/data_public/` holds, for 40 randomly drawn ORBilu papers, the title, the authors, and a
summary and lists of needs and assets written by a language model from the paper's text. These
descriptions were not checked by the authors of the papers and can be imprecise.
