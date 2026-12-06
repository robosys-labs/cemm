# CEMM

A grounded cognitive engine capable of bounded autonomous semantic learning, knowledge-gap detection, recursive conceptual acquisition and persistent reasoning over acquired knowledge.

CEMM builds meaning from entities, their states, and their relationships. When it encounters an unfamiliar concept, it can retain what it knows, identify the missing connection, and learn a classification from supplied text. Acquired knowledge can then support later conversation and reasoning.

## A first conversation

```python
from cemm_grounded import Engine

with Engine(chronological=True) as engine:
    engine.read('My workstation is offline.', speaker='customer', addressee='helper')
    result = engine.acquire_from([
        {'id': 'approved:doc', 'text': 'A workstation is a computer.'}
    ])
    assert result['committed']
    engine.read('It is online.', speaker='customer', addressee='helper')
```

CEMM connects the workstation to the customer, learns that a workstation is a computer, and follows the same workstation as its state changes. The acquired classification carries its source with it.

![Meaning, grounding and open questions](docs/diagrams/01-foundation.svg)

## Architecture

The language adapter turns text into candidate meanings. The native world represents concepts, relationships and states, while the reasoning layer supports questions and hypothetical scenarios. An episode journal records the evidence used to rebuild the world and follow a conversation over time.

![CEMM architecture and data flow](docs/diagrams/02-architecture.svg)

## Meaning decoding

A sentence can contribute useful meaning even when a concept is unfamiliar. CEMM retains its source context and available relationships, and leaves the missing category open for later evidence. The decoding trace records how an interpretation was constructed.

![Decoding a workstation statement](docs/diagrams/03-decoding.svg)

## Learning from text

An open category can guide CEMM toward relevant passages in a supplied collection of documents. It checks a candidate classification and its dependencies, records the source, and adds the supported knowledge to the episode. If a dependency remains unresolved or evidence conflicts, the question stays open.

![Learning a category from supplied text](docs/diagrams/04-acquisition.svg)

The learned category can be reused in later turns, while the original entity remains connected to its changing state.

![A workstation concept and its changing state](docs/diagrams/05-concept-continuity.svg)

The current autonomous acquisition path learns conceptual classifications from documents supplied to `acquire_from`. For experiment results, supported operations and reproducibility, see [VALIDATION.md](VALIDATION.md). Earlier development notes are in the [milestone history](docs/milestone-history.md).

## Counting and sharing

“Maya has 12 apples. Maya gives away 4 apples. Maya divides the rest equally among 2 friends.” In a chronological episode, CEMM can follow the apples through both changes and answer **4 apples per friend**. [Counting experiments and traces](evaluation/COUNTING40.md)

## Run the tests

From the repository root, with Python available:

```sh
python -m unittest discover -s tests -v
```
