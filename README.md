# MissingLink

MissingLink helps researchers at the University of Luxembourg find possible collaborators.

It takes papers from ORBilu. A language model reads each paper and lists what the paper has
(methods, data, systems, expertise) and what it lacks (limitations, missing data, missing
validation). The tool groups the papers by these lists and shows them in an interactive tree.

<img src="docs/tree.png" alt="The tree of papers, zoomed in one step, with one-word labels on the papers of one group" width="720">

<img src="docs/upload.png" alt="An uploaded paper linked to its closest papers and their authors" width="720">

Top: the tree of the 152 papers of the SerVal group after one zoom step; the papers of the group in view carry a one-word label.
Bottom: an uploaded paper read by the model, linked to the papers that have what it lacks (solid)
and to the papers that lack what it has (dashed), with their authors.

## Where the idea comes from

Three researchers at the University of Luxembourg started a collaboration by chance. Their topics
did not overlap, and a tool that matches researchers by topic would not have connected them. The
connection came from what each of them did not have. One had a verification method and no realistic
use case. Another had a causal model and no executable system to test it on. The third had the
executable system.

MissingLink applies this observation to a whole repository. It describes each paper by what it
**has** and by what it **lacks**. It then compares researchers through both lists, and mainly
through what they lack.

**Features**

- In the tree, zoom with the mouse wheel or with the control at the left. Its levels are
  groups, whole tree, one word per paper, and authors. Nodes can be papers or authors.
  You can rename labels, inspect links and filter the tree by group or year. The question
  mark in the top menu opens a short guide.
- Find Collaboration places an uploaded paper in the tree. A language model lists what the
  paper has and lacks, and the paper is linked to the papers that have what it lacks. While
  the model reads, the paper floats above the tree with an estimated percentage. Its details
  can be saved as a PDF.
- A click on the name MissingLink starts again from a clean tree.
- `src/describe_papers.py` describes the papers of a research unit from their full text, so the
  tree can be built for any unit of the catalogue.
- The harvested ORBilu catalogue is in `data/orbilu_catalogue.csv` (56,460 records).

**Run it**

```bash
pip install -r requirements.txt
python src/gui/server.py
```

Then open http://127.0.0.1:8765. It shows the SerVal tree; `python src/gui/server.py 8765 data_public`
shows the random sample. The first start downloads the embedding model once (about 440 MB).
Uploading a PDF needs `pdftotext` (part of poppler). Reading an uploaded paper with the language
model needs the `claude` command, installed and signed in; the text of the paper is then sent to
that service. Without the command the paper is placed by the closeness of its text alone, on
your own computer.

**Describe more papers**

```bash
python src/describe_papers.py --unit SerVal
python src/gui/build_data.py --set serval
```

The first command takes the papers of a unit from the catalogue, fetches the open-access PDFs from
ORBilu and lets the language model describe each paper from its full text. A paper costs about
30,000 tokens; `--budget` sets a ceiling for the whole run. The second command builds the tree.

**Layout**

| Path | Content |
|---|---|
| `src/gui/` | The viewer: local server, page, and the data of the trees (`data_serval/`, `data_public/`). |
| `src/describe_papers.py` | Fetches the papers of a unit and lets the model describe them. |
| `src/harvest_orbilu.py` | Reads the public ORBilu records. |
| `src/sample_orbilu.py` | Draws a random sample of papers from the harvest. |
| `src/prompts/` | The instructions given to the language model. |
| `data/orbilu_catalogue.csv` | The harvested ORBilu catalogue. |

## Status

This is ongoing research and the method is not settled. The viewer ships with two trees: the
152 papers of the SerVal group (131 described from their full text, 21 from their abstract)
and a random sample of 40 ORBilu papers. A language model wrote all descriptions, and the authors
of the papers have not checked them.
