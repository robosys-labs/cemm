# M114 — morphology, narrative continuity and native paraphrase

## Scope and outcome

Baseline: exact delivered CEMM Grounded Milestone 113 archive, SHA-256
`1bfd472aa605396c4ddf3213107b5017720aa30a7f46cae659fdd4ee96d7b6fe`.
The patch is relative to that archive. No external lexicon, language model,
seed vocabulary, runtime dependency, storage schema or parallel semantic store
has been added. The existing journal, World, native terms, source graph,
proof and acquisition machinery remain authoritative.

The authored development probe improved from 17/34 to 28/34 expected
answer/readout statuses, with all ten controls preserved. The previous M113
composition diagnostic improved from 24/29 to 25/29 English and from 22/27 to
23/27 native answers. The original natural-prose corpus remains 9/25 under
its unchanged automatic grader, 6/25 agreement-based, with all ten unsupported
controls abstaining. This is not a completed solution to broad comprehension.

## Foundational traces and fixes

| Layer | Observed failure | Implemented repair |
| --- | --- | --- |
| Morphological identity | An opaque irregular form could own roles but could not declare a dependent base and past tense separately. | An explicit reviewed past-tense declaration is retained in the existing definition journal. It can remain pending, inherit its base's exact native frame, role domain, valency and lexical parameters, and be corrected or withdrawn. Only the explicitly taught surface is added. |
| Historical source ownership | A native decoder's occurrence flag was rejected in descriptive islands even when it represented an ordinary past narrative. | Convert owned completed descriptive clauses into native past descriptions before scope/identity checks. Reuse exact source spans and independent positive roles. Do not execute effects. Preserve unresolved same-form tense instead of borrowing past force from a sibling. |
| Narrative sequence | Initial temporal connectives could be rejected as commands requiring an episode or become part of a nominal. | The lexical graph and full native island share the matrix-initial sequence-boundary function. Source order stays in the existing source journal; no clock offset, elapsed time or causal link is invented. |
| Mixed signed clauses | A negative sibling blocked remapping of ordinary positive participants. | Positive introductions supply independently supported identities. Signed siblings may reuse them but cannot supply new positive witnesses. Only completely owned factive sibling trees receive the relevant source ownership. |
| Owned nominal paraphrase | `screen of the machine` and `machine's screen` could bind different native terms. | Both attempt the same explicit native association lookup before generic nominal construction, respecting incompatible categories, ambiguous members and signed/temporal scope. |
| Quantified category equivalence | An explicit universally quantified classification was not visible to native category lookup or plural paraphrase. | Positive unrestricted native class-domain universals project a taxonomy edge. Signed counterparts remain separate source roots; disputed quantified edges do not extend the type graph. Existential, conditional, owned and attributed scopes cannot license it. |
| Tense independent of lexical closure | `did` plus an unknown action could be interpreted as part of a nominal or discarded. | The shared clause constructor owns explicit past auxiliary evidence independently of the operation. Conversational structural readout retains the roles; strict proof stays open. |
| Regular surface candidates | More permissive inflection hypotheses existed in the operation-role layer but were not used by partial answer alignment. | Reuse the existing bounded surface-base hypothesis function in the existing partial structural matcher. No lexical admission or proof upgrade occurs. |

## Morphological learning lifecycle

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine('knowledge.sqlite', diagnostics=False) as e:
    s = ContinuousMeaning(e, situated=True, incremental=True,
                          source_id='story-001')
    if not s.text:
        s.append('A child clent a box. The box was blue.')
    print(s.teach('clent is the past tense of glent.'))
    print(s.teach('glent means to open.'))
    print(s.converse('Did the child glent the box?'))
    print(s.converse('Does the child glent the box?'))
```

On a fresh journal the first declaration remains pending until its base has a
meaning. The second enables a past native opening description; a present
opening is not established. Reopening the persisted reader retains the source
and lessons. `s.teach('clent is the past tense of close.', correct=True)` revises
the source interpretation, and `e.withdraw_lesson('clent')` removes that learned
support. Independently understood color remains available. There is no executed
native event in this process. The first lesson is an explicitly reviewed
metalinguistic statement, not automatic acquisition of irregular paradigms from
arbitrary prose. No spelling heuristic is treated as lexical proof.

## Evaluation receipts and reproducibility

- `evaluation/narrative114.py`: twelve authored passage fixtures, full source
  roots/gaps and query statuses. Run with `PYTHONPATH=. python ...` against
  either checkpoint. The baseline logs were collected against the unmodified
  M113 archive; the M114 logs against the final runtime.
- `evaluation/narrative114_review.py`: transparent status/readout adjudication
  for those fixtures. It checks presence of a binding, not an independent
  evaluation of each binding's identity; one ambiguous warm-identity question
  is allowed to abstain or return an explicitly probable result. This is a
  development diagnostic, not a blind accuracy benchmark. The review JSON
  preserves all passes and misses, including the six remaining failures.
- `evaluation/composition114_regression.json`: unchanged M113 authored
  diagnostic, one further correct type-direction answer through each interface;
  all 29 controls preserved, zero case errors.
- `evaluation/dependency114_regression.json`: unchanged M112 continuity
  diagnostic; 14 correct answers plus 3 returned bindings, 8 appropriate
  abstentions, one preserved conflict; interaction-learning protocol completes.
- `evaluation/realistic114_situated.json`: original natural-language corpus and
  grader. Results: 9 correct, 15 missed, one grader-incorrect among 25 answerable
  questions; all ten unsupported controls abstain. As previously documented,
  the beaver purpose result is a correct native description rejected by a
  string-based grading check, yielding 10/25 after the same manual correction
  for both versions. No score increase is attributed to M114.
- `tests/test_narrative_m114.py`: 14 focused behavioral tests, including
  persistence, correction, withdrawal, explicit unknown-action tense, mixed
  clause scope, sequence, ownership, class equivalence, contradiction and
  same-form tense. These test behavioral invariants, not exact serialized
  internal representations.
- `evaluation/tests114_final.txt`: full final regression receipt.

Reproduce using Python from the project root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/realistic91.py /tmp/realistic114.json --situated
PYTHONPATH=. python evaluation/composition113.py /tmp/composition114.json
PYTHONPATH=. python evaluation/dependency112.py /tmp/dependency114.json
```

## Remaining failures and foundational priorities

The six missed authored questions are three queries in `Ada took a box. She
bought a bag. She went home.`, two in `A child opened a box near a door. The box
was warm.`, and one `go home` query following `return home`.

* **Morphological grounding**: `took` and `bought` are not grounded by the seed.
  A native role/address can survive without that mapping. Arbitrary irregular
  mappings cannot reliably be derived from spelling. The newly teachable
  paradigm does not autonomously learn them from unreviewed external text.
* **Discourse and identity**: opaque proper names and objects can compete for
  personal pronouns. The existing graph can retain these alternatives, but
  it does not yet use the incomplete action's owned controller strongly or
  reliably enough for unrestricted narrative continuity. Generic/collective
  roles and long-range mentions also still need work.
* **Attachment and part-whole semantics**: a spatial attachment such as
  `near a door` can still obstruct the matrix action. Possession of a piece
  of meat is not uniformly projected to possession of meat. Nested adjuncts,
  relative clauses, dialogue and paraphrased intent remain major problems.
* **Paraphrase is broader than shared lexical frames**: a source `return home`
  does not currently entail a `go home` query. Relation entailment such as
  specialized motion, direction, result, and indirect role descriptions needs
  explicit native relation constraints and reusable acquisition, not string
  equivalence or a list of hand-coded synonyms. Signed scope, participant
  identity and temporal arguments must remain attached to those constraints.
* **Extended narrative**: eight-unit controlled narrative checks work, but the
  frozen children's fable is still almost entirely missed. The bounded reader
  still limits an episode to 32 source units and has finite dependency work.
  There is no new cross-document identity system, arbitrary chronology engine
  or unbounded dependency-local fixed point. The source journal retains text,
  and corrections can still cause broad reinterpretation.

Next foundational work should treat role-owned source spans, attachment scope,
lexical form-to-meaning bindings and semantic entailment as jointly revisable
constraints; admit independent matrix roles even when modifiers remain open;
then validate this on unseen narratives and paraphrases. Do not attempt to
raise natural-prose scores by adding passage words to the seed or by promoting
partial descriptions to verified facts. This release is intentionally limited
to the demonstrated repairs; it is not a claim of general language competence
or production-scale latency improvement.
