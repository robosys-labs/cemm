# M92 validation — learning-first continuous comprehension

## Architecture

The continuous reader previously owned an immutable snapshot, even when its
Engine acquired or revoked knowledge. It can now accept an Engine instead of
a bare World. A complete journal revision refreshes the reader and invalidates
stale candidate, semantic and surface-vector caches. Unchanged incremental
prefixes continue to reuse their source decoding. Journal-only changes that do
not replace the world do not force a rebase. Questions and reading alone do not
publish facts. Original source text remains unmodified. The reader's text is
still session-local; reviewed lessons and validated source evidence survive
reopening the existing SQLite journal.

`learning_needs()` projects source-owned lexical gaps and ungrounded category
references from native reader/open meanings; category targets carry existing
native frame role requirements. Duplicate requests are grouped by surface and
kind, prioritized by affected source-unit count. `teach()` routes explicit
reviewed lexical equivalences to existing Engine learning APIs. `acquire()`
uses existing approved-source category acquisition and explicit action-definition
validation with one shared candidate/round budget. No new seed knowledge,
operation schemas, runtime modules, or language aliases were added to the seed.

Explicit correction validates a proposed replacement in a detached knowledge
state before publishing a single journal operation. The old lesson and dependent
acquired schemas/properties are revoked; dependent reviewed action declarations
reconverge through the existing definition fixed point. Existing property
aliases dependent on the revoked lesson are conservatively withdrawn, not
silently reinterpreted. Base seed entries and source-scoped action definitions
cannot be overwritten through the manual correction API. The latter must be
reviewed as source evidence (withdraw/reacquire). M92 can open M91 journals;
older runtimes reject the new correction journal operations rather than silently
replaying corrections incorrectly.

Acquired action scope bug: speculative lexical candidate generation had ignored
`action_role_domains`. Both native and speculative lexical paths now use the
same native type evidence check. A definition restricted to computers cannot
license the same action sense for an ungrounded printer. Unknown domain evidence
remains open, not automatically true or false.

## Paired learning and correction evaluation

Run `PYTHONPATH=. python -m evaluation.adaptive92 evaluation/replay.json`.
For M91 baseline: run the same script by absolute path with M91 as working
directory and PYTHONPATH. The M91 workaround teaches its Engine using the old
APIs, retaining the original reader; it separately reconstructs a fresh reader
for comparison. It withdraws then reteaches a corrected lesson. Six authored
nonce-word episodes, each with two source units, one explicit reviewed lesson,
one explicit correction, fresh transfer passage, database close/reopen, and
withdrawal. Questions are natural language. Full answers and journal work
receipts in `evaluation/adaptive92_m91.json` and `adaptive92_m92.json`.
This is a controlled development diagnostic, not a blind or representative
language benchmark. No expected answers enter the reader or teaching path.

| Metric | M91 | M92 |
|---|---:|---:|
| Pre-teaching answerable | 0/6 | 0/6 |
| Original reader answerable after one lesson | 0/6 | 5/6 |
| Fresh reader after initial lesson | 5/6 | 5/6 |
| Original reader answerable after correction | 0/6 | 5/6 |
| Old meaning positively answered after correction | 0/6 | 0/6 |
| Fresh transfer | 5/6 | 5/6 |
| Incorrect transfer foil positive | 0/6 | 0/6 |
| Transfer retained after reopen | 5/6 | 5/6 |
| Positive answer after withdrawal in existing reader | 5/6 | 0/6 |
| Positive answer after withdrawal in fresh reader | 0/6 | 0/6 |
| Explicit correction journal entries, no Engine episode records | 2 | 1 |

All six M92 source gaps were identified. In the five successful cases,
revision and withdrawal do not leave stale answers. The sixth (opens/closes)
learns a lexical mapping but natural-language question decoding emits an
existential argument where the consensus graph contains a kind-level relation.
This remains a missed answer, not a success or an invented correction. No
benchmark inputs were removed to improve the reported result.

All six post-correction unchanged inspections generate zero new source units.
Each actual knowledge change regenerates both units; no dependency-selective
replay claim. Median final-run lesson/repair times roughly 53 ms each for the
small two-unit episodes, including replay; no speedup versus M91 is inferred
because M91 did not perform the same in-place repair work. These are local
single-process timings, not production-scale measurements.

## Source-directed acquisition

Two previously archived public definition excerpts (RIT scanner definition,
LINFO reboot definition), plus an authored unrelated distractor. The reader
starts with the authored usage `A scanner is offline. A person reboots a
computer.` Both questions are initially unknown. M92 projects the scanner
category and reboot action needs and acquires both from the supplied documents
in a single bounded acquisition call, without caller-specified target labels.
M91's Engine acquisition workaround uses its own journal and explicit topics;
its original reader still cannot answer. Fresh reader transfer/reopen succeeds
in both versions (2/2). M91 incorrectly accepts the printer-scope foil; M92
abstains. No new public source was fetched in M92; these are archived excerpts,
not fresh held-out documents. Acquisition validates the supported source
projections, not the complete published prose or source truth.

## Realistic prose diagnostic

The frozen five-passage M91 natural-language corpus remains an observational
measurement, not a gate. `evaluation/realistic91.py` and manifest are retained.
M92 replay: 1/25 correct answerable questions, 10/10 appropriate unknowns,
3/44 source units with lexical graph candidates, no source reading exceptions.
M91 baseline is identical. Learning was not supplied to these passages, so this
measures unassisted comprehension, not learning efficiency. No new realistic
multi-paragraph autonomous-learning score is claimed.

## Active semantic-integrity gate and retired history

`PYTHONPATH=.:tests python -m unittest discover -s tests -v` is the new compact
active suite: 29 tests (19 retained native integrity checks and 10 adaptive
checks). Final selected run passed 29/29. Two old assertions requiring an exact
partial status and exact count of clarification requests were loosened so
improved grounding does not break the gate. Other milestone test modules and
historical benchmark scripts/receipts are omitted from the active M92 package;
they remain in the unchanged M91 archive. See RETIRED_M92.txt for the removal
manifest. The historical 129-target/151-foil score is retired, not recalculated.
This is not a claim that every omitted test was defective or that all old tests
would pass. Native integrity, evidence scope, explicit correction, persistence,
transfer, and no stale answers remain gating requirements.

## Next work

Target meaningful fragment composition for undecodable external sentences,
learning from natural explanatory paraphrases beyond simple lexical aliases,
source-scoped correction of conceptual relations, efficient dependency-indexed
replay rather than full passage regeneration after each knowledge change,
and a larger learning-first multi-paragraph evaluation with teacher effort,
transfer, retention and erroneous generalization measured independently.
