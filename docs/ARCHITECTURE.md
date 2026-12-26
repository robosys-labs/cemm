# CEMM Sapiens — architecture & contributor guide

Text companion to the interactive visual guide
[`architecture.html`](architecture.html) (regenerate:
`python -B docs/build_architecture.py`). Read this top-to-bottom once;
after that, use the diagrams/code pointers to locate the stage you need.

## The one-sentence model

Text enters as immutable journal records; a deterministic *Situation*
build replays those records through proposal → claim → execution into a
native belief kernel; questions compile to the same typed graph and are
executed and replay-verified against that kernel. There is exactly one
reader (`Sapiens`) — the web chat is an adapter over it, never a second
reasoner.

Two invariants govern everything (see `AGENTS.md`):

1. **Understanding is continuous and defeasible.** Partial meanings
   compute immediately; strict certification gates only verified
   answers, effects and admission — never comprehension.
2. **Code speaks the native substrate only.** Roles, relations,
   operations, tags, constructions and scopes are internal algebra;
   surface forms of any language live only in curriculum/lexicon
   **data**. A distinction that needs a new cue must be added as
   teachable data through a supported mechanism, proven with a
   custom-language control — never as a code branch on a word.

## System context

```mermaid
flowchart TD
    U[User / tests / panels] --> UI[Reading Room UI<br/>chat/app.js]
    U --> F[Sapiens facade<br/>cemm_sapiens/facade.py]
    UI --> H[Loopback HTTP<br/>chat/__main__.py]
    H --> S[Conversation session<br/>chat/session.py]
    S --> F
    F --> J[Journal<br/>journal.py]
    F --> L[Language memory<br/>acquired.py + curricula/*.json]
    J --> K[BeliefKernel<br/>nucleus.py]
    L --> K
```

- `Sapiens` owns the journal, language memory, view cache and rollback
  snapshots. Every public path (`read`, `decide`, `teach_*`, `correct`,
  `retract`, …) goes through it.
- The journal is append-only truth: `(rev, source, document, kind,
  payload, valid, branch)`. Correction = withdraw + replacement at the
  original time; nothing is mutated in place.
- Language memory is the **only** home of language-specific forms:
  starter curriculum, runtime lessons, learned operator posteriors and
  corroborated constructions, rebuilt atomically and versioned
  (`fingerprint`, `_proposal_version`) on every learn/retract.

## Ingestion: text → journal → view

```mermaid
flowchart TD
    T[Input text] --> SEG[Segmentation<br/>facade.segment anchor]
    SEG --> COM[_commit transaction<br/>snapshot language → append records]
    COM --> J[Journal]
    J --> ACT[_activate: build view<br/>Situation per doc/rev/branch]
    ACT --> LP[Learning passes<br/>effects · groundings · episodes]
    LP -->|changed| L[Language rebuild]
    L -->|re-activate| ACT
```

`_commit` is transactional: validate → snapshot language state →
append records → rebuild view → learn from fresh records → rebuild
again only if learning changed the language. Any failure restores
journal and language; a failed turn changes nothing.

## Situation build: records → meaning

```mermaid
flowchart TD
    J[Records] --> SU[Setup: source accounts, registries]
    SU --> RL[_read: per-record decode<br/>discourse state evolves]
    RL --> PR[Proposals: chart frames, pieces,<br/>analyses, alignments]
    PR --> EN[Discourse enrichment<br/>typed candidate domains]
    EN --> GA[Gloss + cross-situational alignment]
    GA --> CL[Claim construction<br/>bind roles, resolve entities]
    CL --> FI[_finish global passes]
    FI --> EX[_execute: claims → fluents]
    EX --> K[BeliefKernel]
```

Key ideas for contributors:

- **Proposals are hypotheses**, ranked with confidences and
  interpretations — never admissions. Taught constructions
  (`Knowledge.parse`) take precedence when present.
- **Entity identity belongs to the overt mention**, not to the role a
  parse chose; rival readings of one mention share its referent.
- Resolution attaches proof dependencies to the *smallest affected
  port*. Blocked proposals are recorded in `blocked`, never silently
  dropped; scoped/denied/quoted content never leaks into unconditional
  candidacy.
- `_finish` order matters: revisit → reconsider → schema reconstruct →
  continuity domains → `_execute` → causes/links → compose → attach →
  schema compose → continuity rebuild → hashes. Execution consumes
  domains built from current evidence; the second continuity build
  refreshes them after composition writes.
- `_execute` writes kernel fluents (states with owner/custody/
  location/color/…, quantities, events) preserving each claim's
  sign/phase/scope envelope and epistemic mode. Disputed or unsettled
  keys are blocked, not asserted.

## Native substrate

```mermaid
flowchart LR
    CL[Claim<br/>uid · op · roles · sign · phase · scope · proof] --> ST[Kernel stores]
    EV[Evidence<br/>provenance leaves] --> ST
    QP[QueryPlan<br/>constraints + aggregation] --> ST
    ST --> EM[Epistemic modes<br/>observed/reported/predicted/…]
```

- One algebra serves statements and questions: plans are data,
  executed by the same solver.
- Identity is provisional: mentions, bindings, collections and
  interpretations keep alternatives addressable instead of forcing a
  winner. A name supplies no gender/identity evidence.
- Learned hypotheses carry their teaching sources as dependencies; a
  guess never proves itself.

## Query pipeline: question → verified answer

```mermaid
flowchart TD
    Q[Question] --> D[decide<br/>facade → decision.answer]
    D --> C[Compiler.compile<br/>all families stay live]
    C --> E[Execute plans<br/>logic.solve + coverage audit]
    C --> DR[Draft: ?ref obligations<br/>only if unknowns remain]
    DR --> E
    E --> I[Interpret → Decision<br/>status · value · alternatives]
    I --> V[Proof verification + subset replay]
    V -->|replay agrees| A[Answer]
    V -->|disagrees| U[Demoted to unresolved]
```

- Compilation stages: semantic graph → taught constructions →
  inverse reconstructions → coordinated subjects → the `_acquired`
  proposal loop (owner/color/kind/name states, quantities,
  person/object/location/time/manner slots, matrix reheading, spatial
  joins), wrapped by universal/initial-anchor rewrites. No family is
  switched off because a richer one exists; completeness is judged at
  execution by material coverage (`proof.covers_question`).
- Draft keeps missing anchors as explicit obligations with candidate
  domains — absence means empty domain, never an invented entity.
- The final gate is **replay**: rebuild from only the evidence sources
  and require the same answer, or demote to unresolved. This is the
  anti-hallucination boundary.

## Learning loop

```mermaid
flowchart TD
    TE[Lessons: teach_* / in-prose glosses] --> RB[Language rebuild<br/>curriculum + lessons → Scene/Lexicon/Morph]
    RB --> ST[statements: ranked proposals]
    RB --> PO[Operator posteriors & effects<br/>≥2 independent bindings]
    PO --> K[Kernel use, with support dependencies]
    ST --> K
```

- Lessons are journal records with provenance; they replay and retract
  with their source.
- Posteriors align unfamiliar operators from shared effect patterns
  across independent bindings. Learning passes only use admitted,
  certified, non-scope-leaking evidence (`learning_gate`).

## Conversation (Reading Room) and the live knowledge panel

```mermaid
flowchart TD
    U[User] --> UI[chat/app.js]
    UI --> H[HTTP + token]
    H --> S[Conversation]
    S --> CF[talk / read / ask / teach / clarify / correct / retract]
    CF --> D[Sapiens.decide / read]
    CF --> SK[Social skill layer<br/>curriculum chat_skill, labeled]
    D --> KP[knowledge_snapshot<br/>entities · states · events · quantities · open]
    KP --> UI
```

The **Knowledge panel** (`#knowledge` in `chat/index.html`) shows the
session's current native view updating after every turn (and on a
4-second poll when another window changes the checkpoint):

- **Entities & objects** — label, types, current state fluents
  (relation → value, mode, sources), aggregated properties, and
  actions the entity was seen performing (`capabilities`). Mention-only
  artifacts (relation words, phrases) collapse under “Mentioned forms”.
- **Events** — decoded claims in reverse order with roles, negation,
  and missing roles.
- **Quantities** — subject · dimension = value, exactness, step.
- **Open & blocked** — blocked transitions, unsettled claims, disputes.
- Cards/events/quantities whose snapshot changed since the previous
  render flash amber, with an “Updated: …” summary line. The snapshot
  is presentation-only (`chat/session.py: knowledge_snapshot`): it
  reads the already-built view and never writes state.

Social turns (greetings, thanks, identity, wellbeing) are answered by
the labeled skill layer from curriculum data, only when the native
reader abstains; they write no story evidence and never override a
native answer.

## Evaluation & release

- Gates: `checks/` (mechanisms), `tests/` (integration), `acceptance/`
  (release) — `$env:PYTHONHASHSEED=42; python -B -m unittest discover -s checks|tests|acceptance`.
- Frozen panels (sealed/blind/neutral/fables) measure comprehension;
  wrong answers and abstentions are reported separately. Never tune to
  a panel item — fix mechanisms, then re-measure everything.
- Seal: `CONTENTS.sha256` + aggregate in `a22_langgen_source.seal.json`;
  regenerate after code changes only after gates + panels pass.

## Contributor cookbook

| Task | How |
|---|---|
| Add a language | Ship data (curriculum/inventory/paradigms), verify with a custom-language control; no code change. |
| Teach a verb in prose | Gloss it (`X means Y`, `X means to Y`) or `teach_operator`; glosses retract with their source. |
| Debug a wrong answer | `explain()` trace → claims/kernel states → `blocked` → compiled plan → `verify()` replay. Fix the earliest diverging stage. |
| Debug an abstention | Claims for the record → compiled requests + `compiler.unknown` → entity resolution → execution truncation. Never widen execution to accept unsatisfiable plans. |
| Add a semantic cue | Declare it in data via a supported mechanism (tag taught by lessons, construction, semantic rule, converse, paradigm slot) and consume by tag/role/relation. No code-side word lists. |
| Change execution | `_execute`/`_write`; preserve scope envelopes on every fluent; add a scoped/denied counterexample check. |
| Add a chat skill response | Declare forms + strings in curriculum `chat_skill`; fill only native abstentions; labeled, no evidence. |
| Show kernel state in UI | Extend `knowledge_snapshot` in `chat/session.py` (read-only) and render in `chat/app.js`; add a `test_chat` assertion. |
