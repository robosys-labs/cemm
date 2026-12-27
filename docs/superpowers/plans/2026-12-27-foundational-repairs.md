# Foundational Repairs (v2, nucleus-native) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the decode/operate disconnect at its native joints: occurrence-owned qualifier tuples from `_claims` through `Claim` into kernel frames/fluents, a single witness filter in `nested.arguments`, quantity ownership in the kernel join, and one shared coverage tier for decide and funnel.

**Architecture:** Four independently measured phases. Each phase deletes or consolidates a re-derivation; none adds a translation table. Legacy flat fields remain as compatibility derivations of the typed tuples.

**Tech Stack:** Python, unittest (`$env:PYTHONHASHSEED="42"; python -B -m unittest discover -s checks|tests|acceptance`), `evaluation/funnel.py`, panel runners under `C:\Users\Son\AppData\Local\Temp\opencode\`.

**Spec:** `docs/superpowers/specs/2026-12-27-foundational-repairs-design.md` (v2)

---

### Task FDD-1R: Typed owned qualifier tuples

**Files:**
- Modify: `cemm_sapiens/acquired.py` (`_claims`: emit `quantities`/`shades`/`attributes` tuples from `_part_desc` per part; keep flat fields derived first-wins)
- Modify: `cemm_sapiens/situation.py` (`Claim` dataclass gains `quantities=()`, `shades=()`, `attributes=()`; `_read` populates from tuples or synthesizes from flat fields in one place; `_execute`/`_inventory` consume tuples deterministically, heuristic derivation only as legacy fallback)
- Modify: `cemm_sapiens/nucleus.py` (`SemanticFrame` gains the tuple fields with defaults; `add_event`/`add_frame` pass through)
- Test: `checks/test_partial.py` (SoftPlans), existing quantity tests in `tests/test_schema_prose.py`

- [ ] **Step 1: Probe** current claim dicts for a two-quantity authored text and record flat-field collisions.
- [ ] **Step 2: Write failing tests**: claim-level tuple ownership for the probed text; shade bearer from tuple without prior-claim scan (existing shade tests must stay green).
- [ ] **Step 3: Run RED.**
- [ ] **Step 4: Implement** tuples end-to-end as spec'd; delete tuple-backed heuristic paths in `_inventory` derivation and shade/attribute scans (keep legacy fallback when tuples empty).
- [ ] **Step 5: Run targeted + full gate + funnel.** Report stage delta; commit phase (reseal) only if gate green. Zero-delta is reportable as representation-only.

### Task FDD-2R: Witness filter in `nested.arguments`

**Files:**
- Modify: `cemm_sapiens/nested.py` (`arguments`: after `product(*_per_role)`, retain combos witnessed by a single claim; fallback to unfiltered product if filter empties it)
- Test: `checks/test_partial.py`

- [ ] **Step 1: Probe** one bound-miss item: record per-role candidate idents from `descriptions()` and which single claim witnesses the gold combination.
- [ ] **Step 2: Write failing test** for the probed shape (decide returns claim-frame filler, not fragment).
- [ ] **Step 3: Run RED.**
- [ ] **Step 4: Implement** filter reusing existing operator-family evidence (lemma/groups/morph as in `semantics.plans` compatibility). No `_chart_question` changes.
- [ ] **Step 5: Run targeted + full gate + funnel + panels.** Gate: bound_miss census class must shrink; neutral wrong=0.

### Task FDD-3R: QuantityFluent owner + kernel join terms

**Files:**
- Modify: `cemm_sapiens/nucleus.py` (`QuantityFluent` gains `event`/`role` fields with defaults; `add_quantity*` pass through)
- Modify: `cemm_sapiens/situation.py` (`_inventory` writes owner from FDD-1R tuples)
- Modify: `cemm_sapiens/logic.py` (owner binding on quantity branches, or one `quantity_of` branch)
- Test: `checks/test_partial.py`

- [ ] **Step 1: Write failing test**: two-quantity clause where scalar belongs to other participant; quantity query binds only the owned (event, role).
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement** owner fields + kernel binding. No `decision.py` changes.
- [ ] **Step 4: Run targeted + full gate + funnel + panels.**

### Task FDD-4R: Shared coverage tier; funnel trusts decide

**Files:**
- Modify: `cemm_sapiens/logic.py` (named tier function over `QueryResult.coverage`)
- Modify: `cemm_sapiens/decision.py` (`_soft_ok_row` delegates to it)
- Modify: `evaluation/funnel.py` (covered tiers from `decide().status`; delete duplicate audit expression)
- Modify: `cemm_sapiens/proof.py` only if a failing test proves chart-template hijack
- Test: `checks/test_partial.py`, `checks/test_integration.py`

- [ ] **Step 1: Write failing test**: decide/funnel agreement on Korean-boxes and blue-basket shapes.
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement** tier hoist + funnel simplification.
- [ ] **Step 4: Run targeted + full gate + funnel + panels.** Gate: audit_fails reconciles with decide tiers; report both counts.

### Task FINAL: Reseal and commit per phase

After each phase gate: update seal note in `C:\Users\Son\AppData\Local\Temp\opencode\make_seal.py` (append phase sentence before test-count phrase; **no apostrophes**), run `make_seal.py`, copy seal over `a22_langgen_source.seal.json`, commit with measured numbers, push. One commit per phase.
