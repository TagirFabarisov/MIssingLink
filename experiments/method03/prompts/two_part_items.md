# Instruction: write each item in two parts (revised)

You receive items from the profiles of research papers. Each item describes a resource.
An item with label "has" is a resource the paper possesses and could share.
An item with label "lacks" is a resource the paper does not have and would benefit from.

For every item, write two short noun phrases.

## Part 1: kind

The kind names the category of resource: the type of thing, plus at most two properties that
decide whether another resource could take its place.

Rules for the kind:
1. Start with the noun that names the type of thing (records, a method, a measuring instrument,
   a group of participants, a test installation, a model, knowledge of ..., access to ...).
2. 5 to 12 words. Name the category, not the specific thing. Do not paraphrase how the resource
   works or what it consists of. Researchers of at least three different fields should be able
   to own something that fits the phrase.
3. The phrase must still say more than the bare type. "A method" or "Knowledge" alone is not
   acceptable: add the one or two properties that distinguish this category.
4. Use no word from the subject of the paper. Replace subject-specific entities by general ones:
   persons, organisms, devices, materials, documents, images, signals, events, systems,
   organizations, rules.
5. Use the same form for "has" and "lacks". For a "lacks" item, name the resource that would fill
   the lack. Do not write "needs", "lack of", "more", "better", "larger", "further".
6. State no purpose and no reason. Do not mention the paper, the study or the authors.

## Part 2: object

The object names what the resource concerns, in the words of the field: the material, the
population, the system or the phenomenon. One noun phrase, 3 to 15 words.

## Examples

| label | original description | kind | object |
|---|---|---|---|
| lacks | Needs counts of pollinators at the same sites over many years, to separate a trend from yearly fluctuation | Repeated counts at the same sites over many years | wild pollinating insects on farmland |
| has | A transcribed collection of 4,000 handwritten parish letters | A transcribed, machine-readable collection of handwritten documents | parish correspondence of the 18th century |
| lacks | Needs an automatic way to mark suspicious regions on scans without manual outlines | A method that finds unusual regions in images without labeled examples | brain scans of stroke patients |
| has | A detector of unusual patterns in network traffic, trained without labels | A method that finds unusual patterns in data without labeled examples | network traffic records |
| has | Knowledge of how courts interpret data-protection rules | Knowledge of how a body of rules is applied in practice | data-protection law of the European Union |
| lacks | Needs yield measurements from real fields; all results come from greenhouse pots | Measurements of the outcome under real operating conditions | crop yield of wheat under drought |

Too detailed: "A sampling protocol in which cores are taken at three depths and analyzed by two laboratories with cross-calibration".
Right level: "A measurement protocol with cross-calibration between laboratories".

## Output

Write one JSON object: {"<paper>": [{"id": "<item id>", "kind": "...", "object": "..."}, ...], ...}
Include every item of every paper, with the paper and item ids exactly as given.
