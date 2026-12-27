# Unified Chart Question Route Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Questions in forms no existing compiler route covers (in-situ wh, wh-after-preposition, wh-head-noun) gain plans by parsing the question with the declarative statement chart and inverting the wh-containing frame role into the answer slot.

**Architecture:** A gated fallback in `Compiler.compile()` (cemm_sapiens/questions.py): when every existing route yields zero plans, parse the question declaratively, map the wh-containing part's frame role to the answer slot, and feed the remaining roles through the existing `expand_event` machinery. No new query engine, no new curriculum data.

**Tech Stack:** Python, unittest (`$env:PYTHONHASHSEED="42"; python -B -m unittest discover -s checks|tests|acceptance`), standing funnel `evaluation/funnel.py`, panel runners in `C:\Users\Son\AppData\Local\Temp\opencode\`.

**Spec:** `docs/superpowers/specs/2026-12-27-chart-question-route-design.md`

---

### Task 1: Failing tests for the three missing shapes

**Files:**
- Modify: `checks/test_partial.py` (class `SoftPlans`, insert before `test_degradable_surface_boundaries`)

- [ ] **Step 1: Write the failing tests**

```python
    def test_chart_question_in_situ_wh(self):
        # Wh in situ compiles from the declarative chart frame:
        # the wh part's role becomes the answer slot.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The cat chased the mouse.')
        d = m.decide('The cat chased what?')
        self.assertEqual(d.value, 'mouse')
        self.assertIn(d.status, ('supported', 'hypothesis'))
        m2 = Sapiens().read('Greta kept coins in her right pocket.')
        d2 = m2.decide('Greta kept coins in what?')
        self.assertIn('pocket', str(d2.value))
        self.assertIn(d2.status, ('supported', 'hypothesis'))

    def test_chart_question_after_preposition(self):
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Some boxes are inlaid with mother-of-pearl objects.')
        d = m.decide('Some boxes are inlaid with what objects?')
        self.assertEqual(d.value, 'mother-of-pearl objects')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_chart_question_by_agent(self):
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The miniseries was based on a novel by Alex Haley.')
        d = m.decide('The miniseries was based on a novel by what author?')
        self.assertEqual(d.value, 'Alex Haley')
        self.assertIn(d.status, ('supported', 'hypothesis'))
```

- [ ] **Step 2: Run tests to verify RED**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_partial.SoftPlans.test_chart_question_in_situ_wh checks.test_partial.SoftPlans.test_chart_question_after_preposition checks.test_partial.SoftPlans.test_chart_question_by_agent`
Expected: FAIL (all three decide unknown; verified by probe before planning).

### Task 2: Implement the gated chart route

**Files:**
- Modify: `cemm_sapiens/questions.py` (`Compiler.compile` and new `Compiler._chart_question` method)

- [ ] **Step 1: Add `_chart_question` method to `Compiler`** (place near `_compile`):

```python
    def _chart_question(self,q):
        """Fallback for wh forms no learned request construction
        covers (in-situ wh, wh after a preposition, wh head noun):
        parse the question with the declarative chart and invert
        the wh-containing frame role into the answer slot through
        the ordinary expand_event machinery."""
        if not self.v.language:return
        _slot_map={'subject':'actor','agent':'actor',
                   'object':'item','target':'item'}
        for chunk in self.v.language.lexicon.chunks(q):
            if not any(w.has('interrogative') for w in chunk):continue
            for frame in self.v.language.lexicon.parse(chunk,question=False):
                slot=None;roles={}
                for role,part in frame.roles:
                    _wh=(part.word.has('interrogative')
                         or any(m.has('interrogative') for m in part.mods))
                    _native=(role[len('descriptor_'):]
                             if role.startswith('descriptor_')
                             else _slot_map.get(role,role))
                    if _wh:
                        if slot is None:slot=_native
                        continue
                    if _native not in roles:
                        roles[_native]=' '.join(
                            [m.form for m in part.mods]+[part.word.form])
                if slot is None:continue
                yield from self.expand_event(
                    self.lex(frame.head.form),roles,slot)
```

- [ ] **Step 2: Gate it in `compile()`** — insert immediately before the modal-questions block (after the enclosed-location synthesis):

```python
        if not _reqs:
            _reqs=list(self._chart_question(q))
```

- [ ] **Step 3: Run the targeted tests**

Run: same command as Task 1 Step 2.
Expected: PASS (3 tests). If a value differs (e.g. display surface), inspect claims via a temp probe and adjust the *test text*, not the assertion to fit a wrong answer.

### Task 3: Full gate and measurement

**Files:**
- Test: `checks/`, `tests/`, `acceptance/`, `evaluation/funnel.py`

- [ ] **Step 1: Full test gate**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest discover -s checks; python -B -m unittest discover -s tests; python -B -m unittest discover -s acceptance`
Expected: all OK (checks grows by 3).

- [ ] **Step 2: Funnel + neutral + fresh**

Run from `C:\dev\cemm`:
`python -B evaluation/funnel.py`
`python -B C:\Users\Son\AppData\Local\Temp\opencode\compare_neutral.py .`
`python -B C:\Users\Son\AppData\Local\Temp\opencode\run_fresh_sap.py C:\Users\Son\AppData\Local\Temp\opencode\fresh_bench.txt C:\Users\Son\AppData\Local\Temp\opencode\fresh_sapiens_v36.json`
`python -B C:\Users\Son\AppData\Local\Temp\opencode\run_fresh_sap.py C:\Users\Son\AppData\Local\Temp\opencode\fresh_bench2.txt C:\Users\Son\AppData\Local\Temp\opencode\fresh2_sapiens_v36.json`
Expected: no_plan drops from 74; neutral wrong=0 all sets; fresh 50+39 pass.

- [ ] **Step 3: Panels + flip-diff**

Run `run_panel_generic.py` for `evaluation\schema_unseen_a9.txt` (sealed), `evaluation\schema_blind_a22h.txt` (blind), `evaluation\schema_gutenberg_fables.txt` (fables) writing `panel_*_v36.json` under the temp opencode dir, then diff grades/value flips vs `*_v35.json`.
Expected: sealed/blind 40/40; fables no wrong flips (miss->pass acceptable, report it); fresh outputs byte-identical to v35.

- [ ] **Step 4: Reseal and commit**

Update the seal note in `C:\Users\Son\AppData\Local\Temp\opencode\make_seal.py` (append Phase 4t sentence before the test-count phrase; update count to the new total), run `make_seal.py C:\dev\cemm <temp>\a22_try15_langgen_source.seal.json`, copy the seal over `a22_langgen_source.seal.json`, `git add -A`, commit with measured funnel/panel numbers, `git push origin main`.
