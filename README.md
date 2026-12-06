# CEMM

A grounded cognitive engine capable of bounded autonomous semantic learning, knowledge-gap detection, recursive conceptual acquisition and persistent reasoning over acquired knowledge.

CEMM builds meaning from entities, their states, and their relationships. When a word is unfamiliar, CEMM can keep the parts of the sentence it understands and look for the missing meaning in supplied text. Learning a definition can change how it reads an earlier sentence.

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

“Heat travels through space. This norp is called vema.” CEMM can keep two readings of *vema* open. The name might describe heat travelling, or it might include the route through space. If the speaker explains that *norp* means *process*, the fuller reading gains support. The shorter one remains possible.

“John travelled to the garden” puts John in the garden in a chronological episode. “John travelled toward the garden” gives his direction and leaves his arrival open. CEMM uses the same distinction when it rehearses a possible journey.

After John arrives in the garden, “John flisked to the cellar” leaves his current location open. The garden is his last-known location. Learning “To flisk means to travel” lets CEMM reread the sentence and place John in the cellar.

## Learning from text

An open category can guide CEMM toward relevant passages in a supplied collection of documents. It checks a candidate classification and its dependencies, records the source, and adds the supported knowledge to the episode. If a dependency remains unresolved or evidence conflicts, the question stays open.

![Learning a category from supplied text](docs/diagrams/04-acquisition.svg)

The learned category can be reused in later turns, while the original entity remains connected to its changing state.

![A workstation concept and its changing state](docs/diagrams/05-concept-continuity.svg)

`acquire_from` learns classifications. `acquire_support` can also learn action meanings, expected outcomes and ordered instructions. A manual might say “Restart your printer. Then check your zindle.” The second step stays open. If a later document explains that a zindle is a device, CEMM can recover the whole procedure. Passing `source_scope="manuals"` on both calls also works when the episode is closed and reopened between documents.

Suppose a box and a door each “lorved.” A glossary says, “To lorve means to become closed.” CEMM can now answer “What lorved?” and identify both objects. The proof for each includes the glossary and the sentence about that object. If a second glossary says that *lorve* means becoming open, the two readings stay available while the result of each event is in doubt.

[Experiments and results](VALIDATION.md) · [Milestone history](docs/milestone-history.md)

## Counting and sharing

“Maya has 12 apples. Maya gives away 4 apples. Maya divides the rest equally among 2 friends.” In a chronological episode, CEMM can follow the apples through both changes and answer **4 apples per friend**. [Counting experiments and traces](evaluation/COUNTING40.md)

“I have three messages. Do I have enough messages?” leaves a question open. “I need at least three messages” supplies the target and makes the answer yes. If the speaker also reports having one message, CEMM keeps both counts until it can establish what changed.

## Reasoning about a goal

Given “My door is locked. My door is closed. I want my door to be open,” CEMM can work out that unlocking the door would make opening it possible. The door stays closed in the episode until an observation or action changes it. If the lock state is unknown, CEMM asks for that observation.

## Run the tests

From the repository root, with Python available:

```sh
python -m unittest discover -s tests -v
```
