# M120 independent evaluation method

## Fixed evidence and scope

The release comparison has two separate suites. `run_m120.py --suite legacy` uses the unchanged `run_m119.py` measurement helpers and the existing `prose119_manifest.json`. It therefore retains the original five external passages, their 25 positive questions and ten controls, the original literal grader, and the twelve M119 development passages. Neither source text, probe wording, expected answers, nor question schedule changes. The M119 authored set contains 35 main positive targets and 21 main controls, plus one pre-lesson control and a learned transfer with two positives and one control.

`run_m120.py --suite fresh` uses `prose120_manifest.json`, frozen before executing either runtime or inspecting M120 implementation edits. Its SHA-256 is `5882b8ea3337c19883ef7ae6e638bed612ba39776edc08a502598352a02f1688`; the freeze receipt is `prose120_freeze.json`. This compact set contains six continuous passages, twenty main positive targets, thirteen main controls, and eight separately reported source lifecycle questions (four positives/four controls).

The new passages target animal and named controllers, epistemically qualified materials with a relative restriction, attributed permission, illustration versus universal classification, and persistent source correction. These are feature-directed diagnostics, not a random or representative sample of English. Baseline findings are shared with implementers; any final gains influenced by that feedback are development transfer evidence, not blind holdout accuracy. The manifest remains unchanged after that feedback.

## Measurement

All ordinary question routes reuse M119's strict, conversational, literal external, and actual-English-native-target measurements. The harness does not substitute manually authored native translations for failed English questions. A native term can contain unresolved meanings; its existence alone does not certify semantic closure. Binding grading inspects selected native values and the source registry labels of those values; it does not search the whole response for a word.

Verified support/denial, probable answers, useful qualified descriptions, ambiguous descriptions, and unknown answers are recorded separately. Matching positive partial descriptions on unsupported controls count as a risk, even if marked conditional. Controls with `query_meaning_open` are reported separately and provide weaker evidence about scope handling. Retaining a native source graph is structural coverage, not correctness.

Source text, alternatives before/after questions, durable entity/claim/event counts, work/budget status, and runtime file hashes are retained. The wrapper adds a persistent-source lifecycle scenario in a temporary database: initial reading, replacement, reopening, withdrawal, and reopening after withdrawal. It records driver/bag identities, source text, question purity, stale-answer controls, durable counts, and persistence at each applicable stage. Lifecycle positives and controls remain separate from main comprehension totals.

The original M119 baseline receipts may be reused only after verifying that every recorded Python/JSON runtime hash equals the immutable M119 runtime. The fresh baseline is executed against that exact runtime. `compare_m120.py` refuses changed manifests, source/probe schedules, or lifecycle specifications. It extends the previous comparator without changing its literal grading.

`audit_native_scope120.py` separately exercises six manually constructed native negative controls over the already frozen material, quotation, and illustration passages. These controls were added after the first baseline run to address the concrete weakness of unparsed English controls. They use the existing `composed_of`, `state`, `open`, and `isa` contracts and preserve source-owned references where available. They are not additional comprehension successes or held-out main probes. The audit records focal source-graph retention, an independent verified fact from each passage, query purity, durable counts, and runtime hashes. M119 has no positive readout on the six controls, verifies all three independent facts, and retains focal native graphs for only two of the three cases; its material abstention is therefore weak scope evidence.

Timings are shared-host observations. Each query may exercise several routes, and a runtime that constructs more native targets also causes more native-target queries to run. Comparison times therefore do not establish production latency or throughput changes. The full behavioral suite and supplemental scope/readout audits remain separate checks.

## Baseline observations

The fresh M119 baseline yields fifteen verified positives, two probable positives, and three misses out of twenty positive targets. All thirteen main controls avoid positive readout; two have unresolved English query meanings. Sixteen of seventeen source units retain a native graph. The lifecycle yields four verified positives and four controls without positive readout, preserves both tracked identities through replacement/reopening, and persists withdrawal. Two withdrawal controls have unresolved English query meanings after their source inventory is removed.

The animal continuation has eight closed lexical native alternatives despite the primary `missing_reference:person` gap; constructed English-native questions still miss. Thus its immediate bottleneck includes reference competition/convergence rather than simply missing a source graph. The named continuation already supplies probable action and destination answers, so a simple honorific is not sufficient to explain the full original Rabbit failure. The epistemic material/relative source and its English question both fail construction. The exact attributed quoted-permission question already verifies, while bare-event controls remain unknown.

## Replay

Run from the M120 project root, selecting runtime roots explicitly:

```bash
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/run_m120.py evaluation/legacy120_m119_replay.json --suite legacy
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_120 python evaluation/run_m120.py evaluation/legacy120_m120_replay.json --suite legacy
python evaluation/compare_m120.py evaluation/legacy120_m119_replay.json evaluation/legacy120_m120_replay.json evaluation/legacy120_comparison_replay.json

PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/run_m120.py evaluation/fresh120_m119_replay.json --suite fresh
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_120 python evaluation/run_m120.py evaluation/fresh120_m120_replay.json --suite fresh
python evaluation/compare_m120.py evaluation/fresh120_m119_replay.json evaluation/fresh120_m120_replay.json evaluation/fresh120_comparison_replay.json

PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/audit_native_scope120.py evaluation/native_scope120_m119_replay.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_120 python evaluation/audit_native_scope120.py evaluation/native_scope120_m120_replay.json
```

`--only CASE_ID` supports targeted diagnostics, but complete comparison runs must use the same case schedule. Interim runtime observations should have `_interim` in their filename and must not be presented as final release results.
