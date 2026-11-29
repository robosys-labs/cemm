# Baby Nucleus

“A tavor mirps through blen.” There are three things worth remembering immediately. Something called *tavor* takes part, *mirps* describes an interaction, and *blen* fills the route. The speaker could mean one tavor or the kind. Learning the verb should settle the verb and leave that choice open.

Baby Nucleus is a standalone Python package. It uses the standard library. From the directory containing `baby_nucleus`, run the example or start a conversation.

```console
python -m baby_nucleus
python -m baby_nucleus --chat --journal baby.json
```

## Learning for a reason

The learner below has a question about motion. It chooses the word to look up, follows a second unfamiliar word, then returns to the original sentence.

```python
from baby_nucleus import Goal, Nucleus

baby = Nucleus()
sentence, = baby.read("A tavor mirps through blen.")
library = {
    "mirp": {"field glossary": "Mirps means daxes."},
    "dax": {"travel glossary": "Daxes means travels."},
}
route = Goal("motion", (("subject", "tavor"),), project="route")
lesson = baby.seek(route, lambda word: library.get(word, {}))

assert lesson.sought == ("mirp", "dax")
assert lesson.answer.values == ("blen",)
assert lesson.answer.evidence == (1, 2, 3)
assert len(baby.interpretations(sentence)) == 2

clarification, = baby.read("I meant tavor as a kind.")
assert len(baby.interpretations(sentence)) == 1
baby.withdraw(clarification)
assert len(baby.interpretations(sentence)) == 2
```

A source number identifies a sentence in `baby.journal`. Each possible reading carries a predicate, named roles, scope, and the evidence for that interpretation. The individual reading of an indefinite receives its own identity. Two different sentences that mention “a tavor” can therefore describe different individuals. A join follows shared participants across observations and respects the alternatives within each one.

`seek` asks a caller-supplied source for a missing term. `pursue` selects relevant evidence from an offered collection. Both have an evidence budget. Alternative definitions remain available together. Withdrawing a definition removes its support from earlier readings and later uses of the word.

## What it learns

| Input | What changes |
|---|---|
| “Heat travels through space. This process is called radiation.” | The name *radiation* points to the motion of heat through space. The earlier observation and the naming sentence both appear in the answer. |
| A customer says “My printer is offline.” A manual says “If a printer is offline, restart it.” | “What should I do about my printer?” returns *restart* for that customer's offline printer. An action suggestion leaves its state alone. |
| “Atlas is offline. Atlas reboots. Atlas is online. Beacon is offline.” | Rebooting Beacon has a candidate outcome of *online*. Its last observed state is still *offline*. A different observed outcome can challenge the prediction. |
| “Maya has 12 apples. Maya gives 4 apples to Jo. Maya shares the remaining apples equally among 2 friends.” | The count and transfer leave Maya with 8. Equal sharing yields 4 per friend. Jo's starting balance remains open. |
| A supplied Python function defines `fee(x)` as `x / 4`. | The learner retains the function as arithmetic terms. A call with a fresh argument of 10 gives exactly `5/2` and cites the function source. |

A function can be acquired in response to a question. The function name and argument belong to the goal. Its implementation comes from the supplied lesson.

```python
goal = Goal("call", (("function", "fee"), ("arg0", "10")))
lesson = baby.pursue(goal, {"fees.py": "def fee(x):\n    return x / 4"})
assert lesson.answer.values == ("5/2",)
```

### Design

- **Meaning and memory.** Observations keep competing readings together. Naming binds to a particular interaction in the conversation. The journal persists native terms, the source text and withdrawals. [Nucleus](nucleus.py) · [Term model](model.py)
- **Goal-directed comprehension.** Recall checks the requested roles and scope. Retrieval follows missing definitions and keeps prerequisite evidence. Joins can match a shared participant through several interactions. [Acquisition](acquisition.py) · [Relations](relations.py)
- **Learning and rehearsal.** State observations surrounding an unfamiliar action yield a tentative effect that can be tried on a new participant. Counting and transfer use exact fractions. Arithmetic functions compile into a small interpreter for local assignments, calls and returns. [Quantity dynamics](dynamics.py) · [Programs](programs.py)

The English adapter covers short statements, definitions, supported questions and simple conditional advice. Other constructions can remain unresolved. Programming currently covers straight-line arithmetic. Broad prose comprehension, general programming and maths benchmark performance remain open evaluation questions.
