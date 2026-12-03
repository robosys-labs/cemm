# M95 — Owned property changes and situation readout

Baseline: M94 ZIP. No new seed vocabulary, external dependencies, runtime modules, or changes to the frozen scorer/manifest. Three runtime files changed. The architecture is still bounded; this is not general semantic activation or a fully unified decoder.

## Mechanism

A known context-directed change verb (with no predefined context-dimension map) can take an explicit conceptual property-of operand in a descriptive, non-chronological clause. `cause(subject, property_change(property_of(bearer, dimension), direction))` preserves distinct owners. A negative relational type report prevents the candidate; an unknown type report retains a hypothesis. This branch does not infer a quantity or execute an event. The existing native scope tree retains intentions. Consensus now checks nested relational grounding before labeling common meanings closed; it conservatively uses the base world at projection time, so later source-local evidence need not close every row. Learning-target projection consults native relational contracts as well as frames.

Native `why`/`how` situation joins can retrieve an exact positive source-owned link using the existing situation planner and structural matcher when native proof is missing. No source is added, no confidence is calibrated, and the result is not a verified proof. Matrix concept addresses are session-local. This readout is restricted to exact unqualified conceptual matrix queries with a single agreed link, and does not extract events through negated or modal roots. Multiple distinct candidate links are conservatively withheld. This is not unrestricted causal inference, temporal reasoning or natural-language generation.

## Frozen realistic external-prose results

Manifest SHA-256: 3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea (unchanged).

| Metric | M94 | M95 |
|---|---:|---:|
| Correct, frozen string scorer | 4/25 | 4/25 |
| Missed answerable | 21 | 20 |
| Incorrect according to scorer | 0 | 1 |
| Appropriate abstentions | 10/10 | 10/10 |
| Lexical graph units | 7/40 | 7/40 |
| Reading exceptions | 0 | 0 |

Manual structural audit: the previously missed beaver purpose question now returns a provisional `intended(qualified(cause(beavers,property_change(property_of(water,depth),increase))))` with occurrence false. The frozen scorer requires contiguous strings such as `increase depth`; JSON structural encoding does not contain them. The answer is semantically responsive on manual review, but the frozen score remains 4/25. No scoring rule was revised. This is a development observation on a known passage, not a held-out generalization result.

## Learning and integrity

45 active unittest tests passed (42 retained + 3 invariant tests). Retired tests remain retired. M92 adaptive benchmark: 5/6 same-reader teaching, correction, transfer, retention; 2/2 published-source acquisition, no stale correction positives. M93 adaptive benchmark: 4/4 learning consequences, correction, subtype transfer and retention; zero incorrect scope, stale effect, unconditional positive, or events. New controlled diagnostic: unfamiliar zorp dimension yields a provisional intended increase; one approved explanation `A zorp is an ordered property.` makes the original question supported; transfer to a different created object and decrease is supported; journal withdrawal returns the original question to provisional, with zero events. Unknown bare `Zorp is an ordered property.` (no article) was rejected as an external nonconceptual source in a separate attempt; this remains a learning gap. A merely broad property-dimension classification was insufficient to verify ordering. No new durable knowledge is shipped in seed.

Receipts: evaluation/realistic95_m95.json, evaluation/adaptive92_m95.json, evaluation/adaptive93_m95.json, evaluation/owned95_learning.json, evaluation/tests95_active.txt. Run from package root: `PYTHONPATH=. python -m unittest discover -s tests`, `PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic95_m95.json` and the adaptive scripts with corresponding output paths.

## Next

Generalize property/reference construction to recursive nominal operands and recover unknown narrative actors/actions, then evaluate natural correction and source-only learning across independently selected ordinary passages. Resolve question inversion and source-acquisition inconsistencies without lowering scope safeguards. This milestone does not claim a production performance improvement, unrestricted operation grounding, or general external comprehension improvement.
