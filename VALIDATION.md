# Current validation: M111

See [VALIDATION_M111.md](VALIDATION_M111.md) for final measurements, controls, limitations and reproduction.

---

# Current validation: M110

See [VALIDATION_M110.md](VALIDATION_M110.md) for final measurements, controls, limitations and reproduction.

---

# Current validation: M109

See [VALIDATION_M109.md](VALIDATION_M109.md) for final measurements, controls and reproduction.

---

# Current validation: M104

See [VALIDATION_M104.md](VALIDATION_M104.md) for the final measurements, controls, limitations and reproducibility instructions.

---

# M68 — connected native meaning simulation (experimental)

## What changed

M67's generator is reused to expose native alternatives before single-candidate
simulation. The optional `meaning_graph.py` solver evaluates connected groups
of candidates across source units. It reuses native guards, type evidence,
role constraints, effect evaluation, write validation and Boolean consensus.
Each path carries sparse state changes and proposed classification edges,
not a cloned world per candidate. A selected path is materialized and audited
in a disposable world. Default `Engine.read()` is unchanged. Neither a score
nor a successful hypothetical native proof establishes source truth.

- State constraints in later events can distinguish earlier candidate bindings.
- Direct positive category hypotheses constrain later native participant roles;
  negated, modal and alternative classifications do not become type edges.
- Unknown senses require evidence for their own writes: an independent observed
  state change or a later attested guard that uses a predicted write. This is
  explanatory plausibility, not proof of causation or a learned lexical form.
- Search budget exhaustion prevents selection. Tied graphs expose shared
  non-occurrence hypotheses through the existing native Boolean projection.
- An unresolved intervening unit prevents selection of a chronological event
  graph. Source ownership is maintained through unit-relative selected and
  deferred spans. Unresolved units remain visible in the search result.
- A conservative scope review withholds unowned material before the subject
  and potentially governing trailing adjuncts; bounded nominal attachments
  remain hypotheses. It is not a complete scope parser.
- Existing candidate generation now optionally proposes a competing nominal
  boundary for a postnominal participle and recursively composes a coordinated
  count slot under the native conjunction or disjunction. These are bounded
  adapter extensions, not a generalized recursive span chart.

## Native experiments

11/11 new diagnostic tests pass. 57/57 selected inherited tests pass, including
all 8 M67 tests. The entire inherited suite was NOT rerun. No new seed entries
or dependencies. Inherited M65 runtime/seed files remain byte-identical.

The two-door experiment begins with both doors locked. In isolation the unlock
utterance is ambiguous, and the open utterance has no feasible binding. The
combined graph has two equally plausible paths without an outcome observation.
When a subsequently open door is observed independently, both events bind to
that door. Reversing the observation reverses both bindings. Six graph expansion
attempts, two guard violations, and score 33.4 in the selected case. Native
state effects are independently audited in the hypothetical fork. The actual
world is unchanged.

The native type competition supplies two equally scored earlier hypotheses
that an initially untyped item is a person or a door. A subsequent opening
frame excludes the incompatible person classification. Native negative,
modal and disjunctive alternatives do not leak into the type overlay.

The unknown-action experiment selects `unlock` in the context of a later
lexically grounded opening event when the door was known locked initially.
This proposes an explanation, not an established definition. Separate tests
require independent evidence for each unknown action, preserve common
consequences under ties, and check coordinated AND/OR quantities.

## External evaluation

20 source excerpts, 660 words, 40 source units. Fourteen inputs match the exact
M67 SHA-256 fingerprints. Six newly sampled excerpts were selected after the
runtime was frozen. Sources and input hashes are recorded in the receipt.
Source bodies are not redistributed; the script takes a separate source array.
The samples are manually mapped, small, and not a representative language test.
A direct result means a native target proof *under a selected hypothetical
interpretation*; conditional-only results add one explicitly proposed nominal
premise. No target is passed into generation or scoring. M67 local-all runs
independent search for each unit, whereas M68 connected search composes the
entire excerpt. M67 first-unit results for the 14 matched inputs come from its
prior receipt; M67 local-all and fresh results are measured in this turn.

| Set | M67 direct | M68 direct | M67 conditional-only | M68 conditional-only |
| --- | ---: | ---: | ---: | ---: |
| Exact matched, first unit (14) | 6 | 7 | 3 | 2 |
| Exact matched, all units (14) | 6 | 7 | 3 | 2 |
| Post-freeze, first unit (6) | 3 | 3 | 0 | 0 |
| Post-freeze, all units (6) | 4 | 3 | 1 | 1 |
| All 20, all units | 10 | 10 | 4 | 3 |

Voltage regulator newly yields system classification. Thunderbird #1431541
now retains both coordinated counts and supports the broader account count
under an explicit compound-head assumption. #1438310 and #1607607 lose the
prior conditional result because attachment ownership is unresolved. Fresh
#1139566 loses a direct result due to the conservative scope filter. Database,
Sieve and #1412628 remain unresolved for their selected targets. A gain on the
matched examples is not evidence of better generalization. The fresh excerpts
show a direct-target regression (4 -> 3) on the all-units comparison.

The 18 previous scope diagnostics comprise 17 negative target controls and
one positive classification with a subordinate conditional purpose. The old
receipt treated all as negative, but the classification is genuinely positive.
M67 produced 3/17 erroneous positive target proofs under its hypotheses;
M68 produces 0/17 in this set, and now recovers the one positive control.
Scope is not solved generally; the conservative filter can lose recall and
unrecognized governing material can still produce wrong hypotheses.

## Performance and constraints

In a matched five-run unknown-action experiment, both paths evaluated 104
candidate expansions. M67 median was 671.72 ms; M68 median was 366.52 ms.
This is a 45.4% reduction for this one workload, including selected graph
materialization in M68, not a general latency claim. Generation and native
role assignment still consume substantial time. Bounded search is not a
complete search over possible language meanings; pruned/absent proposals and
unmodeled transitions cannot be recovered by the ranker.

The type overlay is bounded to direct positive categories, not the entire
persistent knowledge graph. New entity introduction, general coreference,
recursive within-sentence candidate competition, persistent dependency-local
updates and automatic sense acquisition are not implemented by this experiment.
No production ingestion or journal schema was changed. No automatic admission
is permitted. The experimental M67 implementation is retained as a comparison
path rather than removed in this milestone.

## Reproduction

```
PYTHONPATH=. python -m unittest discover -s tests -p test_meaning_graph68.py -v
PYTHONPATH=. python evaluation/meaning_graph68.py matched_inputs.json fresh_inputs.json receipt.json
sha256sum -c evaluation/meaning_graph68_frozen.sha256
```

See the receipt for actual source identifiers, SHA-256, candidate roots,
retained spans, scope diagnostics, time measurements and native proof results.
