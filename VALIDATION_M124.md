# M124 — default autonomous reference learning

## Outcome

Implemented against the exact M122 archive (M123 was a reference pilot, not a changed runtime). Once a local approved `ReferenceLibrary` is supplied to `Engine`, default `ContinuousMeaning.append()` and `replace()` initiate bounded reference acquisition, and ordinary `read_and_learn()` can initiate a cycle for the retained target passage. Explicit `learn_references()` resumes learning. Opt out with `reference_learning=False`; no library configured means no lookup. No new runtime dependency, seed change, or semantic truth store. Queries stay read-only. Offline retrieval is exact-key indexed; passage content is not transmitted.

## Implementation and reliability boundary

- `reference_learning.py`: schema checks, read-only local JSON or indexed SQLite lookup, lexical need collection with source-span fallback even on a failed clause, structured projection, provenance (source URL, record SHA256, projection and lesson SHA256), bounded learning via existing `acquire_support`, journal-history deduplication (including withdrawn/corrected revisions), receipts with held and missed records, provider counts and remaining requests.
- `reference_import.py`: offline builders for Wiktextract JSONL (English, explicit form-of and tags), WordNet WN-LMF XML/XML.gz with release-specific reviewed synset alignment, VerbNet XML with reviewed class/frame signature alignment, and normalized reviewed JSON. These raw-format parsers are tested with synthetic schema fixtures. Full official exports were NOT available in the environment; import at corpus scale is not verified. The installed catalogue must be an approved, complete-for-the-claimed-coverage source. It is not authenticated just because a record has an HTTPS URL.
- Morphology: exact past-form evidence only; other analyses are retained and can block admission. Past-participle metadata does not by itself imply finite past. The native lesson remains a form relationship, not a full action definition.
- Taxonomy: requires an existing native category need and agreement of all reported noun senses on one reviewed native type; a single reviewed sense is held. The existing validator checks type requirements, cycles and conflicts. For nutrient, both reported noun senses share substance as hypernym. This is a source-backed projection, not independent proof that the publisher is correct.
- Interaction: supported positive end-possession signature in a direct Agent–V–Theme frame with approved Agent→person/Theme→physical mapping. This is a deliberately narrow **partial acquisition-sense model**. It retains conditionality and unknown action meaning, and does not execute an event or prove that an actual object is possessed. Unaligned predicates, roles, and negative predicates are held. It does not translate all VerbNet classes or predicates.
- All admitted content goes through the existing native journal and native validation path; no provider may directly write the World. Existing evidence can be withdrawn using `Engine.withdraw(step)` or `Engine.withdraw_lesson(surface)`; the exact previously admitted reference document revision is not automatically reinstated. Independent source knowledge survives target passage withdrawal. A newly revised catalogue record can be considered as new evidence; this is not a permanent publisher-level ban.
- Bounds: 32 keys/cycle, 32 retrieved records/key (truncation blocks projection), 64 native candidate work allowance and six acquisition rounds by default (two rounds maximum per stage). These are not a complete recursive dependency traversal or wall-clock guarantee. The current implementation may revisit the passage and scan the bounded journal; it is not a performance optimization.

## Reproduction

```sh
python -m unittest discover -s tests -p test_reference_learning_m124.py -v
python -m unittest discover -s tests -q
python evaluation/reference124/evaluate.py --workers 3
python -m cemm_grounded.reference_import /tmp/references.sqlite --release reviewed-pilot --reviewed-json evaluation/reference124/catalogue.json
```

For real exports, download externally and pass `--wiktionary FILE.jsonl.gz`, `--wordnet FILE.xml.gz --synset-alignment MAP.json`, and/or `--verbnet DIR --frame-alignment MAP.json`. Synset map keys are release-specific synset IDs, values reviewed native kind labels. Frame map keys are the canonical JSON signature of class, syntax and sorted predicates (as in the candidate evidence), values are reviewed native role maps. Without mappings, unmatched structures remain candidates. `--release` records the operator-selected source release. Review actual dataset licensing, version completeness, and alignment correctness before production. Raw imports are deliberately incomplete: no comprehensive morphological, semantic, inheritance, sense-disambiguation, or paraphrase compiler yet.

## Focused behavior

Eleven tests cover automatic form admission, learning when a whole-clause parse emits zero native needs, all-sense category acquisition, offline transfer, native hypothetical interaction reuse, rejection of conflicting forms/taxonomy and unaligned/negated predicates, source withdrawal and non-reinstatement, query purity, opt-out and bounded retrieval, indexed parity/truncation, and synthetic importer fixtures.

Actual reference controls: `A child bought a cup.` acquires the form and a partial possession model; `What did the child buy?` returns a partial description while strict verification abstains. `A child buys a cup.` automatically retrieves its explicit dictionary base and VerbNet model; a fresh `A person buys a box.` after reopening without the library reuses it hypothetically. The possession question remains unknown. `A plant uses nutrients.` acquires the noun category and `Are nutrients substances?` is supported even in a separate reading after reopening; withdrawal removes support. The intentionally competing category/form inputs are synthetic rejection controls, not erroneous entries in the genuine references.

## External evaluation

20 independent runs (two arms × ten passages). Five original frozen passages, three inherited natural scientific/security passages, M123's Ginger and Pickles excerpt, and one new O. Henry sentence. All questions remain outside retrieval. Baseline is the M124 runtime with no library; M123 used manual projections and the frozen results are comparable but its method differs. New passage selection is purposeful, not blind. Repeated source reads use separate databases per case. Original question schedules and frozen grader unchanged. Raw results and a computed summary are in `evaluation/reference124/results/`. The initial replay script failed on the list shape of the Ginger manifest; fixed the harness and resumed missing cases without changing the runtime or catalogue; retain both logs.

| Original positive grades | Baseline | Auto reference learning |
|---|---:|---:|
| Correct | 9 | 9 |
| Partial | 4 | 5 |
| Missed | 11 | 9 |
| Incorrect | 1 | 2 |
| Verified supported | 6 | 6 |

Two Rabbit questions move from unknown to explicitly ambiguous partial descriptions (taking a basket; buying bread and five currant buns). The latter is graded incorrect by the literal singular-`bun` test; it remains a partial description with unresolved actor identity, not a verified answer. The other four original passages are unchanged. Three inherited natural passages retain one literally correct, partial answer and five misses; the two new narrative excerpts retain four misses. **No proof-verified positive gain in the 35 total positive targets.** All 15 unsupported controls abstain, including undecoded questions; this is not equivalent to 15 verified semantic rejections. Native graph coverage stays 27/42 on the original corpus.

Across the 24 automatic cycles, 608 exact-key requests counted per cycle (561 miss decisions, including repeats across cycles; a tiny catalogue cannot establish coverage). Ten admissions across separate databases: six Wiktionary form admissions, one WordNet classification, three VerbNet partial models. These are not ten distinct concepts: the same form/model may be learned in multiple independent cases. Eleven sense-coverage holds, five unaligned predicate holds, and other unresolved decisions remain visible. Genuine reference transfer is demonstrated by the focused tests, not inferred from the number of stored records. Ginger and Pickles emits zero native learning needs in baseline; the new source-span fallback admits bought→buy and a partial model, but both questions remain unknown. The new O. Henry sentence admits sold→sell; it does not resolve the speaker or the purpose/operand construction. All ten automatic journals reproduce identical exported knowledge and question grade/evidence bands when reopened without the library. No actual entities/events were committed to the durable World in any arm.

Summed wall time for ingestion of five original passages, shared-host runs: 12.343 s → 32.643 s (about 2.64×). Query time: 25.026 s → 25.910 s. These are single measurements under concurrent workload; not isolated throughput benchmarks. The automatic reader currently replays on knowledge revision and can be more expensive in long/ambiguous passages.

## Source attribution and coverage

`catalogue.json` (44 rows: 34 Wiktionary, 7 WordNet, 3 VerbNet) extends the prior reviewed M123 sample. Each row carries its source URL and evidence. Wiktionary forms use Simple English Wiktionary (including the verified paradigms at /wiki/sells, /wiki/spending, /wiki/purchased). Wiktextract data format: https://github.com/tatuylonen/wiktextract ; downloads: https://kaikki.org/simplewiktionary/rawdata.html . WordNet sample is the 3.1 mirror entries (nutrient: https://www.vdict.co/index.php?dict=wn&word=nutrient ); Open English WordNet downloads: https://en-word.net/downloads . The acquisition-sense frame is VerbNet 3.3 get-13.5.1, https://verbs.colorado.edu/verb-index/vn3.3/vn/get-13.5.1.php . The other frame is unaligned. No full reference dump could be fetched (DNS/network unavailable). The catalogue is limited, manually normalized and purposefully selected; it is not an independent corpus-scale trust assessment or guarantee. No code changes to the seed or grammar were made specifically for the test passages. Published prose references are in the inherited and new manifests. Review publisher license and attribution terms for larger distribution.

## Remaining work

General-purpose raw gloss comprehension; complete and independently validated synset and role alignments; multi-sense context competition; broader predicate-to-native compilation; recursive application of learned models to collections, modifiers and reference domains; question-only dependency lookup (queries intentionally remain pure); efficient resumable global learning across many documents; corpus-scale blind evaluation with independent ground truth. Internal admission tests cannot detect an externally false but internally coherent source record. Reliability therefore remains per-record conditional on approved source quality, evidence coverage and native validation, rather than an autonomous factual authority rating. The bundled data is not automatically installed: deployment must configure an approved reference library. Full data access, automatic source authenticity checks, and broad general-comprehension gains are not established.

## Final regression validation

The final runtime passed **372/372 tests** (361 inherited and 11 new) in 229.029 seconds. See `evaluation/reference124/full_suite.log`. The release patch includes the implementation, tests, documentation and evaluation harness/catalogue; raw evaluation receipts are included in the complete archive.
