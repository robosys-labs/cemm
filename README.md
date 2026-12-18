# CEMM Neural N12

**Repository baseline · 18 December 2026**

CEMM reads passages, compares proposed answers with source evidence and tracks events across chapters. Factual state, reported claims and predicted changes have distinct evidential status.

![N12 evidence, reasoning and persistent learning paths](docs/n12/architecture.svg)

## Quick start

Tested on Windows x64 with Python 3.13.4. Run from the repository root.

~~~powershell
python -m pip install -r neural/n12/runtime/requirements-n2.txt
python . --version
python . verify
python . read --text "Ada moved to Paris. Ada will move to Rome." --question "Where will Ada move?" --assessment
python . book story.db --book novel --ingest manuscript.txt
python . book story.db --book novel --question "Where is Ada now?"
python . book story.db --book novel --frames --mode anticipated
~~~

The book database retains source text in plaintext. Start with a fresh database. A source ID may be added once. Different books share abstract learning within a database. Keep unrelated training populations in separate databases.

The optional local journal runs with `python . journal`. It uses the inherited conversation path. Passage reading and book commands invoke N12. The isolated runtime keeps earlier imports separate. Earlier modules and the [historical Nucleus 1.3 notes](README_Nucleus_1.3.md) remain available for research. Old relative links in historical notes refer to their original distribution.

## Validation

~~~powershell
python -m pip install torch==2.6.0 safetensors==0.5.3
python . test
~~~

N12 scored 3,737/5,611 on the pooled SQuAD, MCTest and RACE Middle panels. The score counts forced choices even when the ordinary reply requests clarification. The book reader answered 5/24 questions on Pride and Prejudice. N12 is an experimental baseline. Forecasts are tentative and cannot establish a fact.

[Design and processing flow](docs/n12/DESIGN.md) · [API and examples](neural/n12/START.md) · [Assessment](neural/n12/RESULTS.md) · [Modal semantics](neural/n12/MODALS.md) · [Reproduction](neural/n12/REPRODUCE.md)
