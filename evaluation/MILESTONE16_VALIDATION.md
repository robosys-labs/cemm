# Milestone 16 validation and limitations

## Reproduce

From the unpacked release directory (Python 3.10+, executed on 3.13.5):

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_holdout.json
```

The unmodified M15 baseline was evaluated with the same diagnostic script, with
`PYTHONPATH` pointing to its extracted runtime. Both frozen reports are included.
Timings are wall-clock CPU-local observations on one container, not production
latency commitments. They include normal transactional read/replay work. The
initial read and learning+verification timers are measured separately.

## Masked vocabulary, all combinations

A mask replaces selected content tokens with deterministic fresh nonce words.
The articles remain known. Four-token clauses have six two-token masks; five-token
clauses have ten three-token masks and five four-token masks. All positions are
included, not only favorable masks. Five-token clauses contain a two-token
compound nominal; explicit replies can classify the compound as one unit. This
is not a test of learning the individual semantics of both compound components.

| Content tokens masked | M15 exact verified | M16 initial graph/fragment | M16 exact verified after replies | Post-freeze exact verified |
|---|---:|---:|---:|---:|
| 50% | 3/6 | 6/6 | 6/6 | 6/6 |
| 60% | 0/10 | 9/10 | 10/10 | 7/10 |
| 80% | 0/5 | 4/5 | 5/5 | 4/5 |
| Total | 3/21 | 19/21 | 21/21 | 17/21 |

The percentages correspond to 33.3%, 42.9% and 57.1% of all tokens respectively.
The first pass accepts a retained native graph or a typed fragment, not a mere
lexical anchor. An ambiguous candidate alone does not count as a recovered graph.
Final scoring requires an exact native target graph, no remaining reported gaps or
clarification dependencies, and a replay-verified native answer. No source rephrase
was provided in either mask experiment. Replies provide missing definitions,
properties and categories, and never automatically assert a speculative sense.
The development cases were used during debugging, so the separately selected
post-freeze control is the more informative generalization result. It remains
restricted to the same causative/maintenance clause families. Four failures are
recorded: the system asks about a compound head rather than accepting the intended
more specific category through the automated reply protocol. We have not altered
their grading or supplied additional manual answers.

## External prose

Three unchanged source passages from the USGS Water Science School (evaporation
and the water cycle) were read without lessons or source edits. Each paragraph
was read in its own episode, except the two paragraphs of the evaporation passage
which share one episode. Source URLs appear in `evaluation/benchmark.py`.

| Structural result | M15 | M16 |
|---|---:|---:|
| Gap-free source graph | 0/11 | 1/11 |
| Partial native graph | 1/11 | 1/11 |
| Unresolved | 10/11 | 9/11 |

These are structural counts, not an independently annotated comprehension score.
The external trial does not establish correct ordinary-language answers across the
passages. A separate invariant verifies the movement graph with a native query
and an explicit category reply. The failed sentences remain in the JSON report.
The remaining major gaps are relative-restrictor and parenthetical composition,
expository generic pronouns, genitive reference resolution, open lexical relations,
and multi-role/coordinated argument composition. The diagnostic report exposes
recognized anchors on unsupported sentences without pretending to assert a graph.

## Implementation boundaries

- `acquisition.py` and `session.py`: reviewed aliases preserve complement operator
  memberships and exact Unicode forms across journal rebuilds. The current primary
  frame lookup remains in the bounded adapter; not all lexical polysemy is solved.
- `grounding.py`, `audit.py`, `world.py`: native result/patient consistency and
  typed alternative projections. Candidates are not facts or executable effects.
- `language.py`, `composition.py`, `reading.py`: bounded nominal anchors and
  predicate boundary fallback, state-valued result composition, and marked role
  binding. Opaque compounds remain provisional meanings, not learned word parts.
- `clarification.py`, `inspection.py`: specific open dependencies and nonasserting
  source diagnostics. No second fact store or new reasoning engine.
- Core seed additions describe native role alternatives and higher-order
  relationships. English grammar is still a bounded adapter. Exact lexical
  aliasing with a French word demonstrates shared meaning identity, not full
  multilingual sentence decoding.
- The existing numerical evaluator is unchanged. Broader physical, mathematical,
  causal and language-independent constraint convergence has not been demonstrated.

## Compatibility

The journal profile is now `grounded-episode/16`. Existing M15 databases are
intentionally rejected to avoid silently reinterpreting old persisted inputs
under the changed semantics. Export the original active source records and
explicit lessons and replay them into a new M16 journal; no automatic migration
was implemented. The archive does not include the historical M15 test files;
11 new invariant tests are delivered, not a claim that the full legacy suite passed.
