# Unified native frontier — design v2 (grounded comprehension and learnable semantics)

Date: 2026-12-28
Status: v2 (review-corrected 2026-12-28) supersedes the 2026-12-28 v1 draft (uncommitted draft); written after the Ultra identifiability review and in-memory kernel verification. Awaiting review alongside the implementation plan.

## Context

CEMM Sapiens stores events, operators, referents, temporal and spatial
scopes, descriptors and causal relations in a typed native kernel, yet
scores poorly on ordinary unseen prose and extractive QA, and its
summaries and certified answers often fail semantically while passing
self-consistency checks. Fresh measurements on current `main`
(`081880d9`, clean `Situation` behavior) established where the failure
actually sits:

- On `evaluation/funnel.py`'s 240-item SQuAD sample, `decide()` returns
  `value=None` on 209/240 items and scores EM 3.33%, F1 4.22%. Only 5 of
  21 `supported` answers are exact matches; 16 wrong answers pass
  `proof.validate`, `proof.covers_question` and subset replay.
- Native graph partial bindings contain the gold answer at `?answer` on
  only 4.58% (11/240) of items. Oracle F1 over `binding`-origin options
  in `reasoning.distribution` is 23.5%; top-ranked binding option F1 is
  10.2%. This is a candidate-support and alignment failure, not a
  scoring-temperature failure.
- `Decision.estimate` and `reasoning.distribution` are **contaminated by
  pre-trained U5 weights**: `open_model.interpret()` calls
  `proposals.span_evidence()`, which runs `proposals/joint.npz` (the
  U5-trained tree ensemble). 156/240 top options have `origin='span'`.
  The apparent `estimate` F1 (36.8%) and top-option F1 (40.1%) are mostly
  U5 model output, not native reasoning. Top `binding`-only option F1
  is 9.9%–10.2%. `retrieve()` likewise uses `joint.npz` (26.7% EM /
  34.6% F1 on the same 240 items).
- MC160 open-answer baseline on current `main` is 8/240 (3.33%) passes;
  3 of 60 stories raise during `read()` (9 questions lost): two raise
  `TypeError: unhashable type: 'list'` via list-valued mention labels in
  `Situation.display` (`situation.py:322`, root at `situation.py:774`),
  one raises `IndexError` on an empty purpose display in
  `discourse.compose` (`discourse.py:59`).
- Simple authored diagnostics already exceed 60% on current `main`:
  Age-5 parallel Forms A and B each score 50/50 (100%), sealed/blind
  panels score 40/40. Exceeding 60% on *an* easy benchmark is therefore
  not evidence of comprehension and must not be used as a success
  claim.
- The Ultra base work's mathematical results (identifiability from
  distinct role signatures across comparable observations with
  identifiable boundaries; `P′(h) ∝ P(h)L(h)` never creating zero-mass
  candidates; `F(x,q₁)=F(x,q₂) ⟹ g(F(x,q₁))=g(F(x,q₂))` identical-input
  cap; joint marginals vs correlated assignments) are conditional. They
  predict failure whenever (a) the gold graph is absent from candidates,
  (b) question and statement do not address the same variables/ports,
  (c) evidence factors are not independent of the hypothesis they score,
  or (d) coverage proofs accept omitted constraints.

In-memory checks on the committed `logic.py` and `BeliefKernel` also
proved that the kernel **already implements** the probabilistic
machinery a frontier needs — it is starved of good inputs rather than
missing an inference engine:

- `EventHypothesis` rows sharing `interpretation` IDs registered in
  `k.interpretations` and mapped to one `k._world_groups` group execute
  as mutually exclusive branches with exact prior-weighted marginals
  (verified: weights 0.7 / 0.3 yield answer probabilities 0.7 / 0.3;
  shared branch factors are charged once via `_Row.merge`/`min`).
- `k.operator_meanings` / `k.lexicon[form]` graded `(concept, mass)`
  posteriors are consumed directly by `logic._rows` (`op='event'` or
  `'frame'`), creating `('sense', row_identity)` latent factors so
  operator paraphrases match probabilistically with no `logic.py`
  matching rewrite.
- `solve_partial` evaluates `plan.soft` three-valued (`satisfied` /
  `violated` / `unknown`) after the hard join.
- Namespace contract: `frame`, `phase` and `frame_role` use `'frame:'`
  IDs (`SemanticFrame.identity`); `event` and `role` use unprefixed
  `EventHypothesis.identity`. Mixing them on one variable silently
  fails to join. Non-`ACTUAL` phases (`intended`, `attempted`,
  `hypothetical`) require a `('phase', ev_var, ...)` term in
  `plan.constraints` (putting `ev_var` in `explicit_phase`) to pass the
  `_rows` phase/modality gate.
- Existing soft kinds `'role'`, `'op'`, `'label_role'` probe unprefixed
  event IDs. To express soft constraints over `'frame:'` IDs (needed so
  `phase` and `frame` coexist consistently), `plan.soft` must gain
  frame-namespace siblings (`frame_role`, `frame_label`, `frame_op`,
  `frame_phase`) that use identical three-valued rules with frame goals.

## Design principles

1. **No parallel reasoning engine.** Frontier proposals compile into
   the existing `Claim`/`EventHypothesis`/`SemanticFrame` kernel stores
   with native `interpretation` worlds and native `QueryPlan`/`soft`
   execution. All candidate selection happens through `logic.execute`
   masses and three-valued coverage.
2. **Joint reconstruction before commitment.** Alternative passage
   readings stay live as mutually exclusive native interpretation
   branches with probability priors; identity alternatives use
   `open_identity`/`binding_options`; operator alternatives use graded
   posteriors; questions emit soft three-valued constraints over open
   ports instead of hard-coding guessed operators and entity IDs.
3. **One symmetric port map for statements and questions.** Passage
   `Claim` roles and question `QueryPlan` ports are derived through one
   canonical port-map function and curriculum-declared tables
   (`frontier_port_map`, `request_ports` in curriculum JSON). Any
   distinction that needs a new tag lives in curriculum data and has a
   custom-language control.
4. **Non-circular, teachable lexical grounding.** A distributional
   lexical space (`LexicalSpace`, random indexing over context
   features) learns from **unlabeled text** (general text or unlabeled
   reading doses — never SQuAD questions/answers or benchmark labels).
   It supplies graded evidence for operator sense priors and nominal
   compatibility — explicitly evidence, never proof. Every component
   works in a newly taught language with no English assets and no code
   change, and retracts cleanly with its source.
5. **Strictness at certification, availability at graded presentation.**
   `decide()` remains the strict assertion boundary (`value` is a
   certified answer or `None`; proper-referent empty domains and foils
   stay blocked). A separate explicit API `Sapiens.comprehend()` returns
   the best graded native candidate with honest `status`
   (`supported`/`hypothesis`/`tentative`/`unresolved`/`unknown`),
   alternatives and open dependencies. Certification (`supported`)
   requires non-vacuous obligation coverage, non-negative proof
   validation and source replay. Pre-trained U5 weights never enter
   native `decide`, `comprehend`, `estimate` or `reasoning`.

## Architecture

### 1. Shared frontier frame adapter (`cemm_sapiens/frames.py`)

`FrameBuilder` functionality lives in focused functions producing
immutable `FrameCandidate` objects:

- `SpanCandidate(surface, head, head_lemma, mass, proper, indefinite, pronoun)`
- `FrameCandidate(identity, operators, roles, quantities, phase, polarity, tense, strength, ask_kind, scope)`

Sources, all using the same `canonical_port_map(language, frame)`:

- passage `language.statements(text, limit=B)` claim rows (canonical
  role keys already used by `Claim`),
- passage and question `lex.parse(words, question=..., carry=...)`
  `Construction` candidates (all retained alternatives up to an explicit
  budget, with pruned residual mass recorded — never reported as
  complete enumeration),
- question `language.questions(text)` `QuestionProposal`s (canonical
  role keys such as `actor`, `item` — retained without letting
  downstream inverse rewrites silently drop a given role such as
  `Telnet` on `item`).

Wh-port candidates come from curriculum data (`request_ports` mapping
native request kinds to ordered canonical native ports), filtered
against ports already occupied by non-wh givens.

### 2. Passage projection into native worlds (`situation.py`)

Opt-in `frontier=True` mode on `Situation` and `Sapiens` (default
`False` during M1–M7 so the legacy 603-test contract stays intact until
promotion gates; `comprehend()` uses `frontier=True` views):

- Retain rival non-shared readings from `semantics` / `statements` (the
  existing `_interpretation` tagging path in `Situation._read` is
  extended to keep more than the top-ranked rival per chunk group under
  an explicit budget and residual mass report).
- Materialize each rival reading's `Claim`s into `k.add_event(...)`
  with `interpretation` set and `k.interpretations[interp]` probability
  proportional to its normalized reading confidence (never re-scaled
  by tuned constants), sharing one `k._world_groups` group per chunk
  group so mutually exclusive readings never merge.
- Apply `lexical_operator_priors` into `k.lexicon` (merging with
  episode-derived `language.operator_posteriors`) so paraphrased
  operators match through native `sense` latent factors.
- Fix multi-value `roles` fillers (`list`/`tuple` values on `roles`)
  so `display` and `_entity` normalize members structurally and never
  raise `TypeError`; add corpus ingestion-sweep tests requiring zero
  unhandled exceptions on MC160 and SQuAD passages.

### 3. Frame-namespace kernel extensions (`logic.py`)

Minimal, language-general additions to native constraint evaluation:

- Hard term `('polarity', frame_var, 1 | -1)`: matches
  `k.frames[identity].polarity` (sign is a hard kernel term, never
  relaxed).
- Soft kinds `frame_op` (4-tuple with comma-separated canonical operator
  names), `frame_phase` (4-tuple with comma-separated phase names),
  `frame_role` (5-tuple like `role`), `frame_label` (5-tuple like
  `label_role` using the shared label-alias matcher against
  `kernel.entities`). Each reuses `_rows` on `frame` / `phase` /
  `frame_role` goals and the existing contradicted-vs-unknown probe.
- `coverage_by_value(kernel, soft_terms, row) -> tuple[tuple[tuple, str], ...]`:
  exact per-row coverage for a specific surviving binding row (since
  `logic.execute` attaches plan-level `soft_coverage` to every grouped
  `QueryResult`, per-value ranking needs per-row evaluation).
- `obligations_covered(coverage, required_terms) -> bool`: true iff
  `required_terms` is non-empty and every one of them appears in
  `coverage` with status `'satisfied'`.

### 4. Symmetric frontier query compiler and runner (`cemm_sapiens/frontier.py`)

`compile_frontier(view, question) -> tuple[FrontierPlan, ...]` builds one
`QueryPlan` per (question candidate, wh-port candidate):

- Hard `constraints` (kernel terms, `'frame:'` namespace):
  - `('phase', '?ev', '?ph')` — binds `?ph` and puts `?ev` in
    `explicit_phase` so non-`ACTUAL` frames participate;
  - `('polarity', '?ev', q_polarity)` — hard sign boundary;
  - `('frame_role', '?ev', wh_port, '?answer')` — binds the answer slot
    on this plan's wh-port candidate (rival ports are rival plans).
- `soft` terms (three-valued, never killing the hard join):
  - `('soft', 'frame_op', '?ev', op_csv)` for operator candidates,
  - `('soft', 'frame_role', '?ev', port, ident_or_label_var)` for
    resolved referent IDs (or `('soft', 'frame_label', '?ev', port,
    token)` for surface noun labels),
  - `('soft', 'frame_phase', '?ev', phase_csv)` when question phase is
    explicit.

Per-value ranking is lexicographic with **no tuned penalty constants**
(AGENTS.md rule): `(n_violated, n_unknown, -n_satisfied, -mass, str(value))`
where `mass` sums `row.probability` across surviving rows tied at the
best `(n_violated, n_unknown)` for that value.

`execute_frontier(view, question, graded=True)` returns a `Decision`:

- `graded=False` (used by strict `decide()` on frontier models):
  requires `n_violated == 0`, `n_unknown == 0` across non-wh terms and
  `obligations_covered`, plus `proof.validate` and subset replay.
  Values from uncommitted interpretation alternatives stay available
  only via `graded=True` unless materialized and proven on the view.
- `graded=True` (`Sapiens.comprehend()`):
  - zero non-wh `unknown` and zero `violated` that pass strict proof +
    non-vacuous obligation check → `status='supported'` (`route` marks
    frontier proof path),
  - zero `violated` but some `unknown` → `status='hypothesis'`,
    `value` = best candidate (full noun-phrase rendering via existing
    `dependencies.qualify`), `alternatives` = next candidates, `missing`
    lists unknown ports, `proof_hash=''`,
  - if no non-violated structural candidate meets the dev-calibrated
    minimum mass, optional native lexical-alignment fallback
    (`origin='lexical_alignment'`, `status='tentative'`, never
    `'supported'`) scores source spans using native `LexicalSpace`
    similarities to non-wh question terms with scope/sign eligibility —
    reported separately in benchmark breakdowns so lexical alignment
    is never conflated with proven structural binding.

### 5. Non-vacuous certification on legacy paths (`proof.py`, `decision.py`)

- `proof.covers_question` fallback returns `False` when `requirements`
  is empty (`proof.py:634`); TDD tests verify valid question shapes
  populate `requirements` rather than regressing to vacuous truth.
- Wrong-operator and dropped-referent plans are tested to be denied
  `supported` even when they execute and replay deterministically.

### 6. Non-circular lexical grounding (`cemm_sapiens/lexical_space.py`)

`LexicalSpace` implements random indexing:

- Deterministic sparse context index vectors derived from
  `hashlib.blake2b` over `(context_lemma, offset_bucket)` strings
  (`k=8` non-zero ±1 entries over `D=1024` dimensions) — independent of
  Python hash randomization.
- Exact integer context-feature counts per lemma, with per-source
  contribution tables (`contributions[source]`) so `retract(source)`
  subtracts exact integer counts without float drift. Learned language
  source records are immutable journal facts; rebuilding replays them.
- Unit-normalized vectors computed on demand (cached and invalidated
  on mutation); cosine `similarity(a, b)` in `[-1, 1]` (`0.0` for
  unseen forms).
- Pure Python, O(window × k) per token: a corpus of ~90k short passages
  processes in under two minutes on CPU and uses bounded memory.
- Custom-language control: an invented language's distributional
  contexts induce similarity between synonymous novel forms and
  difference from contrasted forms with **no external vectors and no
  code change**; retracting the teaching sources removes the
  association.

`AcquiredLanguageMemory` embeds `lexical_space` (included in
`export`/`load` with backward-compatible defaults and integrated into
`retract(source)`), learns from every committed `text` record during
journal activation (so ordinary `read()` also builds lexical
grounding without labels), and provides `lexical_operator_priors(forms)`
mapping an operator form to graded canonical operator-lemma posteriors
over the language's declared operator inventory. Unlabeled pre-exposure
corpora (such as SQuAD v1.1 **train context strings with `qas` stripped**
or general Wikipedia text) are disclosed by source SHA and audited so
no question string or answer label from any benchmark enters training.

### 7. Identifiability guard for cross-situational learning

Before `observe_episode` / role-induction promotes a permutation or
lexical-operator correspondence from independent episodes, verify that
role signatures (observed filler sets per role across episodes) are
pairwise distinct and witnessed by independent sources. When two roles
have indistinguishable signatures, keep the mapping open and record an
explicit identifiability dependency instead of promoting a guess —
directly addressing Ultra's measured 0/64 failure when meanings are
observationally indistinguishable.

### 8. Summarization over the preferred native situation model

New focused builder used by `summarize()` in frontier mode: select
salient **native event/state nodes** (connected to the resolved topic
entity graph, state-change or causal chain, perspective-marked and
non-foil) rather than frequency of garbled scene strings. Verbalization
renders concise source-grounded clauses with antecedent names resolved
(full referent labels for pronouns where bound, never leaving bare
`It`/`number` protagonists or orphan `Therefore` openers without their
referenced premise included). `verify_summary` remains a provenance
check only.

Quality is measured by a frozen external-style rubric
(`evaluation/summary_score.py`): content-unit F1 over predeclared
salient vs non-salient units, subject to a compression cap and a
faithfulness floor. Self-replay equality is never reported as
comprehension quality.

## Benchmark contract and >60% verification

Pre-registered and hash-frozen before behavior milestones:

| Benchmark | Split and hygiene | Metric and pre-registered gate |
|---|---|---|
| SQuAD v1.1 dev (`frontier_squad_holdout`) | 600 questions from 16 articles disjoint from the dev pool; paragraphs disjoint from `funnel.load_sample(240)` and `role_accuracy.json`; dev pool is 300 questions from 16 other articles (also disjoint from funnel-240 paragraphs). U5 `joint.npz` forbidden and asserted by guard. | Primary: SQuAD token F1 **> 0.60** on `Sapiens.comprehend()` (graded native channel), broken down by `binding/unification` vs `lexical_alignment` origins. Certified `decide()` EM/F1 and `supported` precision reported alongside. |
| MC160 open-answer (`mc160_open_test`) | 60 test stories / 240 questions from MCTest, options never shown to reader, no U5 weights; ingestion errors counted as misses. | Open-answer pass **> 0.60** with **0 ingestion crashes**, plus `wrong`-on-negative and `neutral wrong=0` guards. |
| Fresh unseen ordinary prose (`prose_holdout_v1`) | 40 stories × 5 questions (160 answerable, 40 foil/unanswerable), authored by an isolated process without reading nucleus code, frozen by SHA-256 before M2. | Answerable-only pass **> 0.60** AND overall pass **> 0.60** AND foil false-assertion (`supported` on foils) ≤ 10%. |
| Summarization (`summary_units_v1`) | 40 multi-paragraph passages from SQuAD articles disjoint from both QA dev and holdout article pools, with author-predeclared salient/non-salient content units and paraphrase anchors frozen before summarizer changes. | Content-unit F1 **> 0.60** under a declared compression cap (≤ 45% of source tokens), plus `verify_summary` provenance floor and `verify_summary` never used as the score. |

Disclosure: SQuAD v1.1 dev and MC160 existed in older CEMM lineage
benchmarks. The native model never reads benchmark `qas` or MC160
questions/answers during training and never loads `joint.npz`; its
prior lexical exposure is unlabeled text (disclosed by corpus hash).
Cleanest generalization evidence is `prose_holdout_v1` (authored fresh
after freeze, disjoint construction families).

Every milestone reports:
- full suite (`checks` + `tests` + `acceptance`) on legacy default
  (`frontier=False`) plus frontier-specific tests,
- custom-language teachability tests for new cues,
- neutral literal/fresh/prior `wrong` counts (`wrong=0` required),
- funnel stages/EM/F1 and role accuracy,
- dev-slice candidate ceiling (`oracle F1` over surviving native
  partial-binding values) and realized F1 side by side: realized F1
  cannot exceed candidate ceiling, so ranker tuning is forbidden when
  the ceiling itself is below target.

## Stop / re-plan triggers

- Any new `wrong` on neutral or fresh panels, or new ingestion crash
  on frozen corpus: stop and fix/revert before proceeding.
- `given` four-way mode below 0.95 on determinate generated cases:
  native kernel / query lowering is at fault — do not touch linguistic
  heuristics.
- `question` four-way mode below 0.85 when `given` ≥ 0.95: question
  compiler is at fault — fix symmetric compiler before passage heuristics.
- `scene` four-way mode (gold question, raw passage) ceiling below 0.70:
  passage candidate support is insufficient — expand passage frontier
  recall rather than adding scoring weights.
- Locked holdout failing its >0.60 gate: record exact negative result,
  report per-origin and per-stage breakdowns, and return to dev-split
  diagnosis; never adjust parameters on holdout items.

## Non-goals

- No SQuAD QA-supervised fitting for the native comprehension claim
  (answer-supervised arms, if ever run, are labeled and separate).
- No use of U5 `joint.npz`, TinyRoBERTa or external neural QA weights
  inside native answers, estimates or `comprehend()` scores.
- No new parallel theorem prover, parser engine or message-passing
  network; reuse `BeliefKernel`, `logic.py`, `open_model` factor
  semantics, `proof.py`, and curriculum construction mechanisms.
- No chat pipeline rewrite; chat continues to call `Sapiens` APIs and
  labels tentative answers by native status.
