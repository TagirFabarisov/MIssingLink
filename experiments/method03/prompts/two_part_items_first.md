# Instruction: write each item in two parts

You receive items from the profiles of research papers. Each item describes a resource.
An item with label "has" is a resource the paper possesses and could share.
An item with label "lacks" is a resource the paper does not have and would benefit from.

For every item, write two short noun phrases.

## Part 1: kind

The kind names what sort of thing the resource is and the properties that decide whether
another resource could take its place.

Rules for the kind:
1. Write it as an entry in an inventory of resources: the thing itself, as its owner would list it.
   Start with the noun that names the type of thing (records, a method, a measuring instrument,
   a group of participants, a test installation, a model, knowledge of ..., access to ...).
2. Use no word from the subject of the paper. Replace every subject-specific entity by a general
   one: persons, organisms, devices, materials, documents, images, signals, events, systems,
   organizations, rules.
3. Use the same form for "has" and "lacks". For a "lacks" item, describe the resource that would
   fill the lack. Do not write "needs", "lack of", "more", "better", "larger", "further".
4. State no purpose and no reason. Do not write "to check ...", "so that ...", "for testing ...".
   Do not mention the paper, the study or the authors.
5. Keep the properties that matter for substitution (for example: confirmed by an independent
   source; repeated over years; requires no labeled examples; runs in real time; open to others).
   Drop names, numbers, brands and places.
6. One noun phrase, 8 to 25 words.

## Part 2: object

The object names what the resource concerns, in the words of the field: the material, the
population, the system or the phenomenon. One noun phrase, 3 to 15 words.

## Examples

| label | original description | kind | object |
|---|---|---|---|
| lacks | Needs counts of pollinators at the same sites over many years, to separate a trend from yearly fluctuation | Repeated counts at the same observation sites over many years | wild pollinating insects on farmland |
| has | A transcribed collection of 4,000 handwritten parish letters | A transcribed, machine-readable collection of handwritten documents | parish correspondence of the 18th century |
| lacks | Needs an automatic way to mark suspicious regions on scans without manual outlines | A method that marks unusual regions in images and requires no labeled examples | brain scans of stroke patients |
| has | A detector of unusual patterns in network traffic, trained without labels | A method that detects unusual patterns in high-dimensional data and requires no labeled examples | network traffic records |
| has | Knowledge of how courts interpret data-protection rules | Expert knowledge of how a body of rules is interpreted and applied in practice | data-protection law of the European Union |
| lacks | Needs yield measurements from real fields; all results come from greenhouse pots | Measurements of the outcome under real operating conditions outside the laboratory | crop yield of wheat under drought |

## Output

Write one JSON object: {"<paper>": [{"id": "<item id>", "kind": "...", "object": "..."}, ...], ...}
Include every item of every paper, with the paper and item ids exactly as given.
