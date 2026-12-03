# M106 — Locally owned incomplete native relationship networks

## Implementation

The M105 situated composer could lose a whole coordinated source when one operation lacked a role or had a locally owned attachment. A legacy recovery path could even capture a neighboring operation's object: in `A child eats and opens a box` M105 retained closed native agreement on `eat(child, box)`, despite both tested conversational queries returning unknown. M106 extends the existing source-lane join to retain incomplete native operations as opaque unresolved fragments containing the original role variable. Fully owned sibling relationships remain independently projectable. The join also preserves source-addressed spatial suffixes without asserting their attachment. The same local-spatial ownership check is reused by single and coordinated matrix composition.

A bounded, unfamiliar coordinated action with an inherited controller and an explicitly delimited object can be retained using the existing Grounder unknown-predicate constructor. Only exact source-owned role addresses are admitted to this experimental path. Entities introduced solely by unresolved operations are provisional; the complete siblings remain intact. Learning-needs discovery traverses the retained situated network rather than depending exclusively on the legacy reader's gaps. Teaching, correction and withdrawal use the existing durable journal. For an already-owned partial network, serial recovery providers no longer overwrite the source-local composition. No new runtime module, language binding, vocabulary, dependency, or independent store was introduced.

## Executed results

| Measurement | M105 | M106 |
|---|---:|---:|
| Positive answers in paired authored partial-network diagnostics | 0/9 | 9/9 |
| Appropriate abstentions in paired diagnostic controls | 9/9 | 9/9 |
| Frozen external graded answers | 6/25 | 6/25 |
| Agreement-based external answers | 5/25 | 5/25 |
| Source units yielding lexical graph candidates | 13/40 | 13/40 |
| Appropriate external abstentions | 10/10 | 10/10 |
| Lexical acquisition/correction/transfer/retention | 6/6 each | 6/6 each |
| Approved-source acquisition | 2/2 | 2/2 |
| Operational consequence acquisition/correction/transfer/retention | 4/4 each | 4/4 each |
| Stale or unsupported consequence positives | 0 | 0 |
| Active integrity tests passed | 92 | 97 |

The frozen corpus and scorer are byte-for-byte unchanged. Manifest SHA-256: `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. Seed and language JSON are also unchanged. The previously recovered beaver-purpose answer still does not pass the phrase scorer. No improvement in broad external comprehension is claimed. The paired diagnostic cases are authored development scenarios, not a blind holdout.

`evaluation/partial106_m105.json` and `evaluation/partial106_m106.json` contain the exact paired graphs, answers, entity inventories and learning needs. The M105 omitted-before case contains the incorrect `eat(child, box)` in native consensus; M106 contains a native open eat role and projects only the opening operation. The unknown action case demonstrates that a prior independent opening answer survives teaching, correction and withdrawal; a new object owned solely by an unknown action remains provisional. The four modal/disjunctive/negative/conditional controls remain unanswered. The `continuation106.json` receipt demonstrates reuse of exact child and box instance addresses after appending a sentence, with one old source unit reused and one newly generated. These are local work counts, not evidence of general latency improvements.

All 97 active tests passed across two nonoverlapping final batches (46 and 51). `evaluation/tests106_batch1.txt` and `evaluation/tests106_batch2.txt` contain final outputs. An earlier concurrent run was interrupted and is not used as the final test receipt (`tests106_active.txt`). The five new integrity tests cover role ownership, scope, learning/correction/withdrawal, instance continuity within a conjunction, and provisional witnesses. Net runtime growth: 81 lines across two existing modules.

## Reproduce

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/partial106.py evaluation/partial106_m106.json
PYTHONPATH=/absolute/path/to/M105 python evaluation/partial106.py evaluation/partial106_m105.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic106_situated.json --situated
PYTHONPATH=. python evaluation/adaptive103.py /tmp/learning106
```

## Limitations and next priorities

The situated profile remains opt-in. The join is bounded to positive `and`-coordinated matrix operations, with local spatial suffixes or an explicit unknown action with an inherited controller and delimited object. It does not handle arbitrary scope, group identity, comma coordination, nested descriptions, or unrestricted discourse-level event/role completion. Missing roles are retained but not automatically filled by subsequent ordinary prose. Revisions still rebase/redecode rather than selectively updating dependencies. Existing knowledge is not calibrated and no performance improvement is claimed. The original beaver coordination, which combines comma-separated actions, a collective actor and contextual location, remains outside the new primary join. The broad benchmark is unchanged; more general situation composition remains necessary before external language comprehension can be considered adequate. The next architectural priority is joining and resolving group and contextual role domains in the same native graph, with source-local uncertainty and reusable learning dependencies, rather than adding fallback providers or tuning scores.
