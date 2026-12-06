# M48 — support comprehension: preserve known meaning and localize uncertainty

## Release scope

Based on the supplied M47 archive; profile `grounded-episode/48` requires replay of earlier journals. Runtime Python 13,655 → 13,753 lines (+98, +0.72%). `core_seed.json` is byte-identical. The English adapter adds three grammatical qualifier mappings (now, still, yesterday); no domain vocabulary, native ontology entries, interaction frames, relational contracts, external dependencies or LLM calls are added. No new truth store or situation model. Changes are in `language.py`, `composition.py`, `inspection.py`, `language_en.json` and the session profile.

## Frozen evaluation

The existing `evaluation/support_assessment36.py` is unchanged, SHA-256 `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`. Its M47 and M48 receipts have the same 42 cases, 54 turns and 57 obligations. Positive probes require complete verified source support, and foils must not have sound support (nor fail to map). No evaluator or gold changes, and no answers to clarification questions were injected into this benchmark.

| Domain | M47 | M48 |
|---|---:|---:|
| Everyday physical world | 6/6 | 6/6 |
| General conversation | 7/8 | 7/8 |
| Accounts and authentication | 4/8 | 5/8 |
| Device and email support | 6/11 | 7/11 |
| Billing and orders | 7/9 | 8/9 |
| Policies and procedures | 0/6 | 0/6 |
| Published support excerpts | 0/9 | 0/9 |
| Total | 30/57 | 33/57 |
| Problematic turns flagged | 24/24 | 21/21 |
| Sound false-answer foils | 0 | 0 |

Three newly verified obligations: current printer state after “It is online now”; pending order after “My order is still pending”; past reset after “I reset my password yesterday.” The total increases from 52.6% to 57.9%. This is a development corpus, not a blind holdout or a production-accuracy estimate. Published support excerpts still have zero complete verified obligations; the three partial improvements described below are not counted as full comprehension.

## Architectural repairs

1. Relative temporal modifiers: the anchored decoder previously treated temporal adverbs as part of the property or nominal. In chronological non-query reading, the adapter now constructs an existing native `qualified` meaning with a source-relative time operand. `now` and `still` support an observed current state, with the corresponding qualifier retained. `still` does not manufacture an earlier observation or a duration. A supported yesterday-marked past action is represented as a qualified `past` description, not a newly occurring present action; no historical state effects are inserted into present history. A source withdrawal removes its proof. Unrecognized properties retain their temporal context in a gap. Calendar mapping, full interval semantics, arbitrary time phrases and retroactive event insertion are outstanding.
2. Modal possession: for a supported first/second-person possessive operand in a chronological modal scope, a missing possession witness can be represented by the existing `possessed` native descriptor. The user/account relationship remains within the modal statement, with no actual account instance or factual possession created. `I cannot access my account` now retains both participants in this form. Ability versus permission and negation scope remain explicitly unresolved until supplied evidence distinguishes them. No event is fabricated.
3. Modal contrast: the existing composition and semantic-antecedent machinery now supports a bounded contrast with an omitted subject/modal and conceptual plural object, e.g. the published Thunderbird statement “I can receive emails but not send them.” Both native modal operands and the shared subject and email kind are retained. A singular instance does not license plural anaphora in the new path. The focused test supplies explicit capability/negation clarifications and independently verifies both resulting propositions, reopens the journal, and withdraws the source. Those answers are test inputs, not a claim about the original author's actual intent, and do not change the frozen result. The implementation still asks two separate questions; common modal-sense propagation is outstanding.
4. Incomplete nominal attachment: an affirmative indefinite possession whose head is understood, with an unresolved `with` attachment, retains the known possession and a native attachment fragment. “I have an issue with my account” supports the `has` head (partial support only; `verify_support` succeeds, complete `verify` does not), while the unresolved attachment preserves the issue and scoped account descriptor. No attachment or actual account instance is asserted. The negative counterpart does not license the affirmative possession. Arbitrary attachment interpretation and scope closure are still missing.
5. Incomplete independent conjunct: an explicit repeated speaker/addressee and a known finite predicate can identify an independent clause boundary. A failed second clause need not erase the first scoped proposition. The published Thunderbird failure statement now retains the negated send modal independently of the unresolved message report. Explicit clarification in the focused test verifies the negative capability, with no send event. This is not full message-report comprehension or arbitrary conjunct recovery.

## Regression evidence

- Initial M47 regression run on the first implementation: 316/316 passed (116.373 s). Final full M48 suite after all runtime changes: 324/324 (115.208 s), including all eight new focused tests; focused suite 8/8 separately (1.688 s).
- Continuous comprehension 9/9, situation integration 3/3, retained-scope diagnostic 7/7, native-root diagnostic 7/7, open-continuity diagnostic 5/5 with five negative controls. Existing goal/procedure progression passes; prior difficult published procedures remain 0/3. Existing operand-local type-path checks still reuse unaffected role evidence. No new P1 dependency scheduler, persistence mechanism or end-to-end latency improvement is claimed.
- Evidence is in `evaluation/test_results48_release.txt`, `test_results48_focused.txt`, `support_assessment_m48.json`, and the other `*_m48.json` matched receipts and summaries. Prior M47 receipts and documentation remain in the archive. The runtime hash manifest is `evaluation/runtime48.sha256`.

## Outstanding priorities

The remaining 24 strict obligations include unresolved relationship composition (e.g. a phone connected to a network), event/state interaction and nominalized time anchors (application stopped working after the update), prerequisite role/scope grounding (password required to access an account), phrasal actions, requests and policy conditions, and quantitative/lexical gaps. Some naturally ambiguous modals legitimately require clarification. The 0/9 strict published score and 0/6 policies score are important limitations. Prioritize recoverable known relationships on these actual samples, shared scope/clarification propagation, long-range contextual reference, and then general dependency-local scheduling and checkpoint persistence; do not assume that more coverage of authored syntax will solve external comprehension. No blind benchmark, generalized autonomous support competence or real-world causal accuracy is established.

## Reproduce

From the unpacked M48 directory (Python standard library):

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python -m unittest discover -s tests -p test_support_continuity48.py -v
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support48.json
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous48.json
PYTHONPATH=. python evaluation/situation_integration44.py /tmp/integration48.json
PYTHONPATH=. python evaluation/open_scope45.py /tmp/scope48.json
PYTHONPATH=. python evaluation/native_root46.py /tmp/root48.json
PYTHONPATH=. python evaluation/open_continuity47.py /tmp/open48.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures48.json
sha256sum -c evaluation/runtime48.sha256
```

For M47 comparison use the identical evaluator outside the M48 root with M47 on `PYTHONPATH`. `M48.patch` contains runtime and focused-test changes relative to M47. Timing is environment- and concurrency-sensitive.
