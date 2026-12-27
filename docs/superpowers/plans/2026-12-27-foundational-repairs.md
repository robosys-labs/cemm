# Foundational Repairs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the four representation gaps behind the remaining funnel losses: occurrence-owned quantities/attributes, symmetric frame-template questions with joint binding, joint reconstruction before ranking, and one verification standard shared by decide and audit.

**Architecture:** Four independently measured phases (FDD-1..4), each ending in its own gate (targeted tests + funnel + panels) before the next begins. No phase proceeds on a negative measurement without reporting back.

**Tech Stack:** Python, unittest (`$env:PYTHONHASHSEED="42"; python -B -m unittest discover -s checks|tests|acceptance`), `evaluation/funnel.py`, panel runners under `C:\Users\Son\AppData\Local\Temp\opencode\`.

**Spec:** `docs/superpowers/specs/2026-12-27-foundational-repairs-design.md`

---

### Task FDD-1: Occurrence-owned amounts/units in `_claims`

**Files:**
- Modify: `cemm_sapiens/acquired.py` (`_claims` mods loop, ~line 1445)
- Modify: `cemm_sapiens/situation.py` (`_inventory` subject derivation, ~line 2267 and measured fallthrough branch)
- Test: `checks/test_partial.py` (SoftPlans)

- [ ] **Step 1: Probe current claim shape** for two-quantity authored text and record roles:

```powershell
$env:PYTHONHASHSEED="42"; $env:PYTHONIOENCODING="utf-8"; python -B -c "import sys; sys.path.insert(0,'.'); from cemm_sapiens import Sapiens; s=Sapiens().read('Builders completed the building at 7 Lincoln Square in June 1979.'); v=s.current; [print(c.op,{r:v.labels.get(x,x) for r,x in c.roles}) for c in v.claims]"
```

- [ ] **Step 2: Write failing test** asserting the year amount is owned by the item participant (owner field naming the role whose part carried the number), e.g.:

```python
    def test_amount_owned_by_participant_part(self):
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Builders completed the building at 7 Lincoln Square in June 1979.')
        claims = [dict(c.roles) for c in m.current.claims if c.op == 'complete']
        self.assertTrue(claims)
        roles = claims[0]
        self.assertEqual(m.current.display(roles.get('amount_owner', '')), 'item')
```

Adjust the authored text after Step 1 if decode shapes differ (keep the two-quantity shape).

- [ ] **Step 3: Run test to verify RED**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_partial.SoftPlans.test_amount_owned_by_participant_part`
Expected: FAIL (no `amount_owner` role today).

- [ ] **Step 4: Implement ownership fields**

In `_claims`, where `_nums` are composed per part (~line 1468): record the owning native role of the first measured part as `common['amount_owner']` (only when that part's native role is a participant-bearing role like item/actor/possessor/location), and the owning role of the measure part emitting `unit` (Phase 4o site) as `common['unit_owner']`. Keep global `amount`/`unit` fields byte-identical for single-measured-part frames (compat).

In `Situation._inventory`: when `amount_owner`/`unit_owner` present, derive the measured subject from `roles[amount_owner]` (falling back to current derivation), and the dimension from `roles[unit_owner]`'s filler unit surface when present. No dispatch-branch changes.

- [ ] **Step 5: Run targeted + gate**

Run: targeted test, then `$env:PYTHONHASHSEED="42"; python -B -m unittest discover -s checks; python -B -m unittest discover -s tests; python -B -m unittest discover -s acceptance`
Expected: all OK. Then funnel; record stage delta. **Gate:** if funnel EM/F1/stages all unchanged and no authored item improved, report FDD-1 as representation-only and stop for direction before FDD-2.

### Task FDD-2: Joint frame binding in `_chart_question`

**Files:**
- Modify: `cemm_sapiens/questions.py` (`_chart_question`)
- Test: `checks/test_partial.py` (SoftPlans)

- [ ] **Step 1: Probe** one bound-miss shape end-to-end (question NP resolves to fragment entity while the claim frame filler differs) and record candidate entities per role from claims with the plan operator family (lemma/groups/morph — reuse the equivalence computation already in `_compile_stream`'s paraphrase block and `decision._relaxed`).

- [ ] **Step 2: Write failing test** for the probed shape asserting decide returns the claim-frame filler (not the fragment).

- [ ] **Step 3: Run RED.** Expected: FAIL (fragment answer or abstention).

- [ ] **Step 4: Implement joint-first resolution** in `_chart_question`: for each declarative frame, find candidate claim events by operator family; resolve each bound part surface against that claim's same-role fillers (label/alias/descriptor-chain match via `v.labels` + claim roles) before falling back to `expand_event` surface resolution. Emit plans via `expand_event` with resolved entity ids as slot surfaces where joint binding succeeds (entity ids pass through `descriptions()` as exact matches). Gating unchanged (empty-reqs only, plus positional fallback from Phase 4u).

- [ ] **Step 5: Run targeted + full gate + funnel + panels.** Gate: no_plan/no_execution must not regress; neutral wrong=0; fables/sealed/blind zero wrong flips. Report stage delta before FDD-3.

### Task FDD-3: Joint consistency in ranking

**Files:**
- Modify: `cemm_sapiens/decision.py` (`execute` ranking: `value_complete`/`value_stable` computation)
- Test: `checks/test_partial.py` (SoftPlans)

- [ ] **Step 1: Write failing test** — authored two-quantity/two-entity clause where the scalar belongs to the other participant; assert the jointly-consistent candidate outranks the mass leader (or the inconsistent candidate is demoted to unresolved with estimate retained).

- [ ] **Step 2: Run RED.** Expected: FAIL (mass leader wins).

- [ ] **Step 3: Implement** joint-consistency component in the ranking keys: a row is jointly consistent when every owned qualifier (FDD-1 owner fields) on its supporting claims agrees with the bound fillers of the plan (amount owner role filler == bound entity for that role). Inconsistent rows rank below consistent rows within the same completion class; surfacing tiers unchanged.

- [ ] **Step 4: Run targeted + full gate + funnel + panels.** Gate as FDD-2.

### Task FDD-4: Verification unification

**Files:**
- Modify: `cemm_sapiens/proof.py` (`covers_question`)
- Modify: `cemm_sapiens/decision.py` (`_soft_ok_row` delegates to the shared audit)
- Modify: `evaluation/funnel.py` (audit classification uses the same audit)
- Test: `checks/test_partial.py`, `checks/test_integration.py` (existing proof contracts)

- [ ] **Step 1: Write failing test** asserting decide/funnel agreement on the Korean-boxes shape (decide hypothesis ⟺ audit covered) and that chart-template plans pass `covers_question`.

- [ ] **Step 2: Run RED.** Expected: FAIL (audit and decide diverge).

- [ ] **Step 3: Implement** one coverage audit in `proof.py`: per-term satisfied/violated/unknown recomputed from rows with owning roles; tiers named supported/hypothesis/unresolved per spec. `covers_question` accepts chart frame templates (port completeness vs question frame parts). `decision._soft_ok_row` and funnel stage classification both call it. Existing 4v/4w rules become audit tiers, preserving green-desk/fan blocking.

- [ ] **Step 4: Run targeted + full gate + funnel + panels.** Gate: audit_fails must reconcile with decide tiers (report both); no precision regressions (neutral/fresh wrong=0, panels zero wrong flips).

### Task FINAL: Reseal and commit per phase

After each FDD phase passes its gate: update the seal note in `C:\Users\Son\AppData\Local\Temp\opencode\make_seal.py` (append phase sentence before the test-count phrase; **no apostrophes in note text** — they break the single-quoted string), run `make_seal.py`, copy the seal, commit with measured numbers, push. One commit per phase.
