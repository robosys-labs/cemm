# CEMM Neural N12
**18 December 2026 · Engineering assessment**

N12 improved general comprehension by **10.04% relative to N2**. It gained 20 answers over N11 and remained 462 answers behind MiniLM. The strongest new result is narrower. A persistent learner predicted later semantic roles more accurately as it processed a novel, without answer labels. The book comprehension score stayed unchanged.

## General comprehension

| Assessment | Items | N2 | N11 | N12 | MiniLM |
|---|---:|---:|---:|---:|---:|
| SQuAD exact match | 3,335 | 62.10% | 69.27% | **69.84%** | 81.59% |
| MCTest MC160 and MC500 | 840 | 73.33% | 76.67% | **76.79%** | 80.60% |
| RACE Middle | 1,436 | 49.37% | 53.13% | **53.13%** | 55.78% |
| **Main pooled accuracy** | **5,611** | **60.52%** | **66.24%** | **66.60%** | **74.84%** |
| Additional SQuAD | 7,235 | 63.83% | 70.34% | **70.93%** | 82.29% |
| RACE High sample | 250 | 37.20% | 40.00% | **40.00%** | 43.60% |

N12 scored 3,737 against 3,396 for N2, 3,717 for N11 and 4,199 for MiniLM. The requested improvement strictly above 50% required 5,095 answers. N12 fell 1,358 short. The main score uses SQuAD normalized exact match and forced choice ranking, including ranks for unanswered questions. Ordinary replies gave 3,427 correct answers on 4,871 attempts, compared with N11’s 3,407 on 4,863. SQuAD token F1 moved from 77.67 to 78.34.

N12 gained 23 and lost three main answers relative to N11. The paired 95% interval for the difference was +0.18 to +0.55 percentage points. On 7,485 supplementary items, it gained 52 and lost nine, with an interval of +0.37 to +0.79 points. The analysis resampled passages 10,000 times within each panel. These assessments were familiar from earlier work. The interval reflects passage sampling, and cannot account for repeated development on the same panels.

N12 ran fresh on all 13,096 items. N2, N11 and MiniLM answers came from authenticated earlier evidence, rescored by ID. All four readers were rerun for timing. MiniLM used the local CPU ONNX model with the existing seed-17 task heads.

## What changed

### Event context before commitment

Time and modality answer different questions. A person may currently have the ability to move, permission to move, a plan to move or an actual new location. N12 records the event address, mode, reporting source, condition, polarity, participants and evidence offsets. The English adapter decodes those fields. The shared matcher requires the same event, fixed roles and compatible context. A reported or anticipated event can answer a matching question while leaving factual state unchanged.

The 40 authored development questions combined factual, hypothetical, denied, anticipated and reported events, reversed presentation order, conditions, speaker selection, complete arguments and four missing-evidence controls. N11 scored 19/40 in short reading and 14/40 through the book index. N12 scored 40/40 in both paths. MiniLM answered all 36 answerable questions and supplied a span on all four abstention controls. These small, repetitive tests informed development. They do not measure population accuracy.

The original substrate already contained useful capabilities. U10 held future statements outside current facts and supported conditional numerical forecasts. Its controlled English adapter grouped several modal senses together. The archived nucleus separately represented capability, permission and possibility. The N11 prose adapter lost restrictions for will, can, shall and must, producing four false state changes in 14 non-completed variants. N12 produced zero in the same controls. MODALS.md gives the native probes and limitations.

### Reconstructing complete arguments

The adapter joins supported noun modifiers and extends calendar mentions within the same source. A neural span may supply the whole phrase when it contains the matched semantic head in the same live record. A missing modifier still blocks a complete proof. Direct context matching supplied ten SQuAD answers, eight correct. The supplementary panel had nine correct out of 19 direct context matches. The reader still struggles with less direct questions, indirect arguments and contradictory interpretations.

### Learning from neural and structured disagreements

A small 16-unit neural network and a structured table of evidence frequencies were trained on 664 disagreements from the archived training features. There were 415 examples in which exactly one candidate was correct. On 262 separate development disagreements the selected pair model got 121 right, compared with 120 for the neural candidate alone and 26 for the structured candidate. The base neural recognizer was retained.

The comparison uses both learned estimates when deciding whether a located proposal can answer a source question. Existing protections for conflicting evidence, lessons and stronger structured constraints remain. The policy can distinguish evidence about an event from asserting the event. Its heuristics remain imperfect, especially for complex questions.

| Main SQuAD diagnostic | N11 | N12 |
|---|---:|---:|
| Correct leading neural proposals lost | 94 | 72 |
| Other answers recovered | 20 | 18 |
| Correct in the original 273 rejection cases | 201 | 209 |
| Correct in the later 179 rejection cases | 103 | 124 |

N12 recovered 22 of N11’s 94 losses. Disabling just the new disagreement decision reduced N12 from 2,329 to 2,310 correct. The paired change was 21 wins and two losses. This isolates the added decision policy. The comparison does not establish that training the network alone caused all 19 gains.

## Autonomous learning

The book learner operates within a persistent database. It does not read assessment labels, train on generated answers or promote its own predictions into facts. Its two mechanisms have different goals.

**Learning a transition rule.** A separate factual observation can supervise an earlier event. For example, a movement involving a person and destination may be followed by an explicit statement of that person's location. N12 compares the roles to the later state, stores positive and contradictory examples, and fits a logistic unit from visible evidence. Promotion requires consistent support across at least three source owners, three subjects and three values. The threshold is configured. The operator-to-role mapping is learned. Division into roles and available state dimensions comes from the existing decoder.

In the authored transfer experiment, six movement verbs each had six new actor–destination tests. The system made no predictions after zero, one or two examples per verb. Three and six consistent examples both yielded 36/36 correct predictions. Duplicate, contradictory, mixed and reported examples produced no promoted predictions in their respective 36 tests. The database was closed and reopened before transfer. Removing four of six teaching sources disabled the rules, and historical replay recovered them. These are narrow templates with informative follow-up statements. The experiment measures learned predictions separately from ordinary retrieval.

**Learning which role comes next.** Each chapter contributes observed role transitions to a persistent journal. A softmax layer learns corrections to a frozen role prior from the previous role and operator. Each operator–role–target combination contributes at most once per chapter. A repeat mention must be within six records. The adaptive model is reconstructed from visible source contributions, so withdrawal and historical views change the learned distribution. The book role-forecast API uses it. The frozen short-passage benchmark does not learn across evaluation items.

| Chapter-ahead prediction | Frozen | Adaptive |
|---|---:|---:|
| Correct next roles | 205/385 | **230/385** |
| Accuracy | 53.25% | **59.74%** |
| Mean negative log likelihood | 1.619 | **1.499** |
| Correct in chapters 31–61 | 109/199 | **119/199** |

All predictions for a chapter preceded training on that chapter. Targets were parser-derived observations, so accuracy concerns the system’s representation. It does not establish independent human agreement on semantic roles. No state-change rule met the promotion criteria in the novel.

## History and the novel

N12 now supports source-backed aliases, role-specific relationship queries, chronological cutoffs, knowledge revisions and withdrawal. Comparable explicit month or date anchors can reorder state observations. The small temporal controls improved from N11’s 17/18 to 18/18, compared with MiniLM’s 15/18. The previously missed pair narrated April before March. General flashback resolution remains open.

The [Project Gutenberg edition of Pride and Prejudice](https://www.gutenberg.org/ebooks/1342) contributed 61 chapters and 122,290 whitespace-separated words. The reader retained 6,278 source records and checked 30,368 argument spans against the text. It populated 16,383 event representations and borrowed 41 arguments from earlier records. The final database occupied 14.86 MiB. A clean reimport took 12.25 seconds. Those counts include incomplete interpretations.

The first identity pass connected 11 candidate names and included implausible matches such as British and British Court. After inspecting the novel, I restricted inferred given-name links to repeated full mentions in independent sources plus evidence of a person acting under the shorter name. Two links survived. Explicit aliases have separate support and ambiguity checks. This conservative rule loses valid aliases. The change was made after seeing the book and is documented in the pilot evidence.

| Matched book questions | N11 | N12 | MiniLM |
|---|---:|---:|---:|
| Original 12 | 3 | 3 | 2 |
| Additional 12 | 2 | 2 | 3 |
| **Total exact** | **5/24** | **5/24** | **5/24** |
| Token F1 | 34.72% | 34.72% | 35.42% |

The same retrieval contexts were verified by hash. Only 13 contained an accepted answer. N12 used retrieval on 23 questions. The context matcher withheld a response on the remaining question. All five successes used retrieved text. The final index retained six location observations, with no character acquiring two distinct locations. Neither a complete changing character history nor a faithful narrative summary has been established.

## Efficiency

| Reader | Questions/s | Correct/s | Median ms | p95 ms | Peak MiB |
|---|---:|---:|---:|---:|---:|
| N2 | 27.51 | 18.34 | 27.6 | 89.6 | 125.8 |
| N11 | 21.28 | 14.36 | 37.4 | 114.6 | 175.2 |
| N12 | 21.01 | 14.18 | 38.2 | 113.4 | 173.6 |
| MiniLM ONNX | 2.18 | 1.54 | 492.8 | 1,023.1 | 413.2 |

These are fresh one-thread CPU trials with the same 120 questions, 40 per panel, and no passage cache. The CEMM figures are medians of three rotated trials and MiniLM ran once. Timing was machine-dependent. N2 throughput ranged from 21.28 to 28.55 questions/s. Relative to the medians, N12 retained 98.8% of N11 throughput, achieved 9.66 times MiniLM throughput and fell 23.6% below N2. Peak memory rose 38% over N2. The N2 efficiency goal was missed.

## Engineering decision

Keep N12 as an experimental build. The next test should measure whether an automatically learned transition leads to a better answer on a fresh narrative, with independent annotations for identity, belief, event time and outcome. The strongest current evidence supports scoped recall and role prediction. The principal unresolved issue is converting enough natural-language events into reliable changes to an entity’s history.
