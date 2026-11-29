# CEMM Grounded Nucleus — Milestone 18

A local, standard-library Python nucleus for retaining source-relative meaning,
learning reviewed vocabulary and categories, and answering questions with replayable
evidence. This release contains the runtime, seed, native invariant tests and
reproducible diagnostic evaluation (separated from the runtime). No databases or
runtime caches are included.

## Milestone 18: native constraints and bounded generalization

The runtime distinguishes directional motion from a completed relocation. Native
optional roles preserve directional anchors without asserting arrival. Functional
marker aliases normalize argument boundaries without assigning an unknown verb a
semantic sense. Unknown verbs preserve the subject and marked operand; reviewed
clarification can then acquire and replay a compatible native relationship.

Native property intervals reuse exact rational unit conversion. Dimensional
compatibility and exact ordering are checked at admission and replay. Approximate
endpoints retain qualitative scale terms rather than invented values. The order
of qualitative bounds is a source description, not an exact numerical comparison.

Demonstrative naming can refer to a uniquely compatible prior situation, with
source provenance, rather than creating a fictional kind called `this`. Generic
process descriptions are not actual events. Missing or ambiguous source identity
is a clarification gap. Speculative branches share read-only seed and immutable
trace records; mutable world state remains isolated. Temporary lexical assumptions
detach their seed before editing.

### Executed release evidence

- Semantic invariant tests: **28/28**. All 21 previous tests retained.
- Previous masking trials: **21/21** development, **17/21** holdout, unchanged.
- Frozen-runtime novel directional trial: **12/12** at 2/3 content-word masking;
  **4/4** full-content-mask stress; **4/4** unmasked. Explicit clarification is
  required for unknown terms. Exact graphs and replay proofs are required,
  and arrival/opposite-direction foils must remain unsupported.
- Reused eight-sentence external development set: five source-grounded, three
  unresolved (M17: zero grounded, three partial, five unresolved). This is
  development coverage, not a new generalization claim.
- New external control: seven unchanged sentences across six public agency
  pages; zero fully grounded, one partial, six unresolved in both M17 and M18.
  One of four predeclared native positive probes was verified in each build;
  none of four foil queries completed. The unrepresented obligations are also
  recorded and are not excluded from the seven-sentence denominator.
- Seven-run sequential median read time: eight-sentence development set
  187.896 -> 83.666 ms; eleven-sentence set 389.095 -> 120.398 ms.

M18 adds 228 physical Python lines (+3.0%), no runtime module and no dependency.
English surface composition remains bounded; mathematical convergence is not a
complete physical simulator; unrestricted prose and multilingual interpretation
are not solved. See [VALIDATION.md](VALIDATION.md) for full evidence and caveats.

## Run

Use Python 3.10 or newer; the delivered build was executed with Python 3.13.5.
No network service, API key, model download or third-party package is required.
Run from the directory containing `cemm_grounded`.

```python
from cemm_grounded import Engine

with Engine("knowledge.sqlite", source="manual") as engine:
    result = engine.read(
        "A refrigerator is a machine used for making food cold."
    )
    answer = engine.ask("Refrigerator make cold?")
    print(engine.render(answer))
    print(answer["status"], answer["complete"], engine.verify(answer))
    print(engine.clarifications())
```

The fragment query retrieves the cooling function and its affected food operand.
The function description does not instantiate a refrigerator, assert that any food
is currently cold, or record a cooling occurrence.

For an ordered support conversation, choose chronological mode at creation:

```python
with Engine("support.sqlite", source="case", chronological=True) as engine:
    engine.read_transcript([
        {"speaker": "Mia", "text": "My account is locked."},
        {"speaker": "Noah", "text": "Please unlock your account."},
        {"speaker": "Mia", "text": "I unlocked it. It is available."},
    ])
    answer = engine.ask("Is the account available?")
    print(engine.render(answer))
    print(engine.verify(answer))
```

Alternatively, use the JSON-lines interface:

```bash
python -m cemm_grounded --db support.sqlite --source case --chronological
```

Submit one JSON object per line, for example:

```json
{"op":"read","text":"My account is locked.","speaker":"Mia"}
{"op":"ask","text":"Is the account locked?"}
{"op":"clarifications"}
```

## Unknowns and learning

Meaning gaps remain explicit work items. A new label, ambiguous pronoun, ambiguous
modal, unsupported construction, or unknown action consequence is not evidence that
a proposition is false.

```python
with Engine("learning.sqlite", source="example") as engine:
    engine.read("Energy can come from any source: quendor or water.")
    question = engine.clarifications()[0]
    print(question["question"])  # What kind of thing is quendor?
    engine.respond(question, {"kind": "source"})
    print(engine.clarifications())
```

The reply is explicit teaching evidence. It grounds the unknown category without
adding an actual transfer event or replacing the original sentence. Pass the whole
current clarification object to `respond`; stale objects are rejected. An alternative
is to read an explicit category statement, such as `A quendor is a source.`

Inspect both native graph coverage and recognizable lexical candidates without
modifying the episode:

```python
report = engine.grounding_report()
for row in report["sources"]:
    print(row["status"], row["lexical"]["unknown"])
```

The report is source-relative and diagnostic, not a truth certificate. A word
anchor is a candidate meaning, and `grounded` means no currently reported
source-level dependencies; it does not independently establish the correctness
of the original natural-language interpretation. `verify()` independently
replays a specific supported answer and its evidence.

Action definitions can use `learn_definition("resend means send")`. For qualitative
verbs, a reviewed definition such as `enlarge means expand` retains the dimension and
direction as well as the shared frame. Regular inflections and definitions through
another learned alias use the same parameters. Withdrawing a prerequisite lesson
revokes dependent interpretations. Definitions, corrections, withdrawals and accepted
assumptions are journaled. Guessing is separate
from confirmed knowledge: `hypotheses`, `assume` and `review_assumption` expose bounded
candidate interpretation and correction; their scores are not calibrated probabilities.

## One meaning path

Text and questions use the same immutable native term algebra:

- References identify entities, categories and typed constants; variables express
  unfilled roles, and numbers carry units.
- Atoms carry typed participant roles. Clauses and descriptive operands may contain
  further atoms and scoped forms recursively.
- Forms retain negation, possibility, capability, quantification, conditionals,
  purposes, causal and temporal relationships. A scoped child does not become an
  actual assertion merely because it occurs in a sentence.
- Definitions and functions retain their full context. Safe argument views can
  answer a simpler question while preserving ownership, origin and provenance in
  the original graph.
- Episodes maintain entity identity, state histories and recorded events. A possible
  action, instruction, reported clause or capability does not perform its action.
- Answers include source traces. `verify` reconstructs the answer from the journal;
  it checks derivation from the retained sources, not whether the sources are true
  in the outside world.

The reading adapter covers bounded clause composition, relative attachments,
parentheses, functional descriptions, nominalized transitions, explicit prerequisites,
ranked contextual topics, methods and purposes, illustrative source lists, material
composition, qualitative quantities, and explanatory reference across sentences. Native
contracts and inheritance constrain composition. A licensed `green plant` description
inherits from plant with its qualifier retained; a compound is not accepted merely
because its words occur together.

## Inherited runtime capabilities

The existing runtime now carries the semantic-perception experiment into normal
reading and querying: causal state complements, typed appearance and manner, scoped
functional questions, and loose queries with a missing affected participant.

Shared relative and purpose composition handles the long magnifying-glass example.
An ambiguous malformed relative receives a bounded, auditable surface repair only
when one typed attachment is licensed. Its original text and repair trace remain.

Expository definitions now retain reflexive ownership, resource/source inputs,
participial means and nested goals. A nominal state transition retains its bearer,
origin, target and dimension. Contextual concern is separate from class identity;
resource necessity is separate from obligation or sufficiency. Possible sources retain
free-choice scope, nonexclusive examples and spatially restricted example branches.

Discourse selection uses the previous clause's participants and grounded categories.
Two plausible routers or two plausible people remain ambiguous. Capability queries
are insulated from unknown actual state outcomes. Unknown examples inside scoped
meanings now request grounding and are rechecked after teaching.

Explanatory discourse can retain a referential slot such as the main cause of a
phenomenon, assign its value, and then refine that value. The refinement remains a
separate relation to the earlier statement; it does not equate a property with a
difference in that property. The existing generic situation graph exposes the causal
explanation to ordinary why/what questions without asserting a physical occurrence.
Source traces include the earlier sentences needed to resolve the references.

Material compounds use category constraints, and alternative constituents preserve
OR. A shared reduced clause can describe both alternatives while staying inside the
composition assertion. Qualitative quantities retain descriptions such as many kinds;
they do not invent numeric counts or physical instances.

Categorical properties use typed values on one dimension, for example color=red.
A subsequent color=blue assignment supersedes red in current state while preserving
history. A later not-blue observation excludes blue but leaves the replacement color
unknown. These exclusions share the retained evidence and state audit machinery.
Negative, hypothetical, requested and reported states do not silently become current
observations. The seeded color dimension is functional and bounded; objects with
multiple simultaneous colors need a richer explicit description.

Qualitative property changes use one typed `property_change` representation. Expansion,
contraction and comparative results bind a property dimension and an increase/decrease
operator. An unspecified change retains an unknown direction. Directed changes require
an ordered property; categorical color does not acquire an invented ordering. A change
of an actual entity's property can record an occurrence and invalidate that property's
old value without inventing a replacement measurement or changing unrelated properties.

A description may introduce its name after its function: the reader binds the named
concept to the same native function and classification. Seasonal explanations retain
generic temporal association and future scope. Parenthetical verb explanations are
accepted as locally equivalent only when both decode to the same native meaning; the
source and interpretation annotation remain available in the answer trace.

## Operational boundaries

This is a bounded semantic engine with a small foundation, not a trained general
English model. Successful evaluation on the supplied panels does not establish
reliable comprehension of arbitrary Wikipedia articles. Unfamiliar syntax, unresolved
attachment, unsupported ellipsis or missing domain knowledge can still produce gaps.
Use `complete`, the clarification list and source coverage when deciding whether an
answer is usable; a supported partial answer is not a fully resolved reading.

The ordinary-question adapter also remains bounded. For example, an inflected source
such as `Air has enlarged.` can retain its native perfect-scoped meaning after a lexical
lesson, while the ordinary question `Has air expanded?` still requires rephrasing or a
native `ask_meaning` query. A native proof checks the retained interpretation, so it
cannot alone establish that every possible English construction was decoded correctly.

Raw `gaps` include history. Current clarification/coverage checks determine whether
later evidence resolved an earlier gap. An understood action can retain an unknown
outcome: after a restart, online/offline status remains unknown until evidence supplies
it. This is intentional state uncertainty.

Work is bounded: an episode has at most 256 source units and 256 entities; an input
clause has an 80-token budget, with additional composition and reasoning bounds.
`read(..., max_units=n)` and `resume(max_units=n)` allow cooperative processing, not
unbounded ingestion. Use separate journals for independent documents or support cases.

The journal profile is `grounded-episode/18`. Earlier-profile journals are deliberately
rejected; preserve the old journal and re-ingest its source records into a new journal
when upgrading. Seed contracts are stored with each new journal. Do not replace a seed
under a running episode and expect silent reinterpretation.

The evaluation directory contains frozen baseline and candidate results, masked
source expectations, test receipts and reproduction scripts. It documents failures
as well as successful repairs. Native proof verification is not an independent
linguistic translation review.
