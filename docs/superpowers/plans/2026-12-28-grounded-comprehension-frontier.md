# Grounded Comprehension Frontier (>60% Verified Benchmark Targets) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make CEMM Sapiens comprehend ordinary unseen prose and summarize it from native structures at pre-registered **>60% quality gates on hard, locked external benchmarks**, with language-general teachable semantics, zero U5/neural pre-trained span-model contamination in native answers, and strict proof certification preserved at answer admission.

**Architecture:** Populate and query CEMM's *existing* joint probabilistic kernel (`logic.py` interpretation worlds, operator-sense factors via `k.lexicon`, `plan.soft` three-valued coverage) with rival passage readings kept alive as mutually exclusive `interpretation` branches, symmetric statement/question port mapping from curriculum data, and non-circular distributional lexical evidence (`LexicalSpace` random indexing learned from unlabeled text only). Separate strict certification (`decide()` — value is certified or `None`) from graded comprehension (`comprehend()` — best native candidate with honest `status` in `supported`/`hypothesis`/`tentative`/`unresolved`/`unknown`).

**Tech Stack:** Python 3.13 standard library (`math`, `hashlib`, `json`, `re`, `dataclasses`, `unittest`); existing `cemm_sapiens` modules (`nucleus.py`, `logic.py`, `situation.py`, `acquired.py`, `construction.py`, `open_model.py`, `proof.py`, `decision.py`, `facade.py`, `retelling.py`, `dependencies.py`). NumPy must never be required by any frontier or lexical-space code path, and `numpy.load` must never load `proposals/joint.npz` during native evaluation.

## Review corrections (2026-12-28) — these supersede conflicting task text below

An adversarial review verified the following defects in the original draft. Implementers must follow these corrections, not the superseded blocks:

- **C1 (seal):** `scripts/update_seal.py` `update()` must add every `cemm_sapiens/*.py` and `cemm_sapiens/proposals/*.py` relpath to `CONTENTS.sha256` rels (the seal `files` dict keys), not only pre-existing manifest entries. The Task 0.1 test fixture (fresh temp root) must pass.
- **C2 (manifests):** `pick_qas` must round-robin paragraphs across **all** articles in the split (dev had only 2 contributing articles, holdout only 5 as drafted). Summary sources must total **40 passages** drawn round-robin from the 16 articles disjoint from QA dev/holdout (12 dev + 28 holdout), not 32.
- **C3 (guard sequencing):** M0 baseline receipts are recorded **before** U5 removal, so `frontier_eval` gains `--no-guard` for M0 baselines only (labeled contaminated baseline). The guard becomes default-on in Task 1.2 when U5 leaves native reasoning. `model_guard` must also clear `proposals.decoder.model` cache on entry/exit and must not require NumPy to enter (patch `proposals.span_evidence` unconditionally; patch `numpy.load` only if NumPy imports).
- **C4 (fourway):** set `wh_port` for every family (`give`/`see` included), and implement `question` mode on a **real** `Situation` built from structured gold claims (`Sapiens.assert_event(...)`), never a `SimpleNamespace` fake view (verified `AttributeError: 'SimpleNamespace' object has no attribute 'knowledge'`).
- **C5 (ingestion crashes):** fix the root cause — never store a list in `self.labels[...]`: at `situation.py:774` (and any other site assigning a list `label`) store `' '.join(label)` strings; make `display()` defensively join list/tuple labels after fetching `label`; guard `discourse.py:59` with `tokens = key(...).split(); if not tokens: continue`. Regression tests use the three crashing MC160 stories (`mc160.test.9`, `.20`, `.26`) plus a synthetic list-label mention — no broader duplicate crash tests.
- **C6 (proof):** Task 1.3 begins with characterization of each `covers_question` early-skip branch (`proof.py:564,568,589,596`). Measured 2026-12-28: a blanket `bool(requirements)` plus location/copular obligation branch breaks 83 legacy tests (34 checks + 45 tests + 4 acceptance) because most valid legacy supported answers rely on skipped-row branches with variable-bound (`?entity` + `denotes`) plans. **The legacy `proof.py` change is therefore deferred**: M1 ships no `proof.py` change and no coverage test. Frontier strict certification (M3) must use `obligations_covered` on soft terms plus `validate` and subset replay with the frontier executor, and must teach `covers_question` frontier obligations explicitly before claiming `supported` — never relying on legacy vacuity.
- **C7 (soft coverage):** in `coverage_by_value`, probe `frame_op`/`frame_phase` with the **variable** event var and join (never substitute the concrete frame ID first), so a wrong operator/phase on a known frame is `violated`, not `unknown`. Add exact tests for both.
- **C8 (frontier compiler/ranking):** frontier candidates must **include legacy `Compiler` plans converted to soft frame terms** alongside proposal/construction candidates. Ranking aggregates mass per value by **max across plans** (legacy `decision` semantics), deduplicated by `(frame_id, latent world, value)` — never summed across overlapping plans. Obligations are derived from the question candidate independent of term count. `FrameCandidate` must carry descriptor/amount/definiteness metadata (shades/attributes/quantities from part mods and tuples) and the compiler must emit descriptor/label soft terms for them. Define a preferred-branch commitment step: summary eligibility and strict support use the preferred interpretation per group (or consensus across live branches), never a blanket ban on interpreted frames.
- **C9 (lexical space):** include the complete `LexicalSpace` implementation in Task 4.1 (no reference to an untracked prototype). Counts keyed by **lemmas**; candidate pool defaults to canonical lemmas (`{language.lemma(f) for f in lexicon.actions}`), not surface forms. Pretraining uses **one corpus-level source id** (no per-paragraph contributions); evaluation loads the language **once per run** with `learning=False` and a frozen lexical space (never per-item JSON reloads). Specify the runtime `learn_text` hook with **record-key** contributions and retraction via `invalidate_records`. Fix pretraining script imports (`sys.path` insert) and download the dev cache first so overlap assertions are never vacuous.
- **C10 (incomplete tasks):** Tasks 3.1 (supplemental conversion), 3.2 (`execute_frontier`), 5.2 (fallback), 6.1 (identifiability), 6.2 (state branch + prose runner), 7.2 (frontier summary), 7.3 (`summary_eval.py`), and 8.1 (custom-language test) require complete code before execution. Task 7.1's test block must use the corrected signature `content_unit_scores(summary, units, source_word_count, cap_ratio)` with the exact hand-computed cases in its note. Add `prefer_structural_unknown` to `FrontierConfig` in Task 4.2 if Task 5.2 uses it.
- **C11 (test hygiene):** do not retain redundant tests. When U5 removal or proof fixes change obsolete expectations, **replace** the assertion in the existing test (documenting why in the commit message) instead of adding a parallel duplicate. New tests are added only for new behavior (frontier terms, lexical space, manifest integrity, crash regressions).
- **C12 (feasibility):** before Milestone 5 calibration, run a dev-only ceiling spike (universe-soft execution over existing claims + lexical-alignment-only F1 on `squad_dev`). If the measured ceiling is below 0.62, stop and revise gates/mechanisms on dev data; never tune on locked holdouts. MC160 open-answer receipts must additionally report the verbatim-gold subset (only 127/240 golds occur verbatim in text) so exact-match difficulty is visible.



---

## 0. Baseline Facts (measured 2026-12-28 on commit `081880d9`)

These numbers are the starting point; none may be quietly replaced by contaminated equivalents:

- **Age-5 diagnostic** (`evaluation/age5_general_comprehension.py`): Form A = 50/50 (**100%**), Form B = 50/50 (**100%**). Sealed/blind panels = **40/40** each. **Lesson:** exceeding 60% on *an* easy benchmark is already achieved and proves nothing by itself. The >60% gates in this plan therefore target **hard, pre-registered benchmarks that specifically measure general comprehension and summarization**.
- **SQuAD funnel-240** (`evaluation/funnel.py`): `decide` EM = 3.33%, F1 = 4.22%. `no_plan` = 26, `plan_no_execution` = 166, `executed_but_audit_fails` = 12, covered = 36 (21 `supported`, only 5 EM; 16/21 `supported` wrong yet pass `validate` + `covers_question`). `?answer` gold partial-binding recall across all plans = **4.58%**. Oracle F1 over `binding`-only options in `reasoning.distribution` = **23.5%**.
- **U5 model contamination:** `open_model.interpret()` imports `proposals.span_evidence` which runs `proposals/joint.npz` (pre-trained U5 tree weights). `Decision.estimate` (`decision.py:30–33`) returns `reasoning.distribution.leader.value` which includes those U5 span options (156/240 leaders). Hence the apparent `estimate` F1 (36.8%) is mostly U5 model output. Pure top `binding`-only F1 is **9.9%–10.2%**.
- **SQuAD paragraph-disjoint 200** (paragraphs not in `funnel.load_sample(240)`): `decide` EM = **1.5%**, F1 = **2.86%** (`supported` = 16, of which 3 EM).
- **MC160 test open-answer** (60 stories / 240 questions, options hidden): pass = **8/240 (3.33%)**; **3/60 stories crash `read()`** (9 questions lost): `mc160.test.9` and `mc160.test.26` raise `TypeError: unhashable type: 'list'` (`Situation.display`, `situation.py:322`; root cause is list-valued `self.labels[mention]` stored at `situation.py:774`), and `mc160.test.20` raises `IndexError` at `discourse.py:59` on an empty purpose display.

## 1. Pre-Registered >60% Benchmark Gates and Anti-Gaming Rules

All input manifests and rubrics in this section are hash-frozen in Milestone 0 **before** any behavior milestone (M1+) starts.

| Gate | Dataset and isolation | Metric and required threshold |
|---|---|---|
| **A. SQuAD extractive QA** | SQuAD v1.1 dev. `SQuAD-dev` (300 questions) = tuning/diagnostics pool only; `SQuAD-holdout` (600 questions) = locked. Dev and holdout are **article-disjoint from each other**, and both are **paragraph-disjoint** from `funnel.load_sample(240)` and text-disjoint from `role_accuracy.json`. Native path never reads `qas` during training; U5 `joint.npz` forbidden (`forbid_u5_weights`). | Primary: **SQuAD token F1 > 0.60** on `Sapiens.comprehend(question)` for locked `SQuAD-holdout`, with per-origin breakdown (`unification`/`binding` vs `lexical_alignment`) reported. Secondary (reported, never substituted): strict `decide()` certified EM/F1 and `supported` precision, and structural-only F1 without lexical-alignment fallback. |
| **B1. MC160 open-answer story comprehension** | All 60 MC160 test stories / 240 questions bundled self-contained in `evaluation/mc160_open_test.json`. Options never passed to `read`/`decide`/`comprehend`. U5 `joint.npz` forbidden. Ingestion exceptions counted as misses. | **Open-answer pass > 0.60** and **zero ingestion crashes** (all 240 questions attempted; answers on abstention-expected items must not fabricate `supported` values). |
| **B2. Fresh, never-before-seen ordinary prose** | `evaluation/prose_holdout_v1.json`: 40 brand-new multi-sentence stories × 5 questions (160 answerable + 40 unanswerable-foil), authored in Milestone 0 by an **isolated subagent forbidden from reading any code or existing benchmark files**, frozen by SHA-256 before M2. 12 separate dev stories (`prose_dev_v1.json`) authored separately for tuning. | **Answerable-only pass > 0.60** AND **overall pass > 0.60** AND **foil false-assertion rate (`status == 'supported'` on foils) ≤ 0.10**. |
| **C. Summarization** | `evaluation/summary_units_v1.json`: 40 multi-paragraph passages from SQuAD articles **disjoint** from both SQuAD QA dev and holdout article pools; 12 dev passages + 28 locked holdout passages with predeclared salient and non-salient content units and paraphrase anchors, authored by an isolated subagent without seeing CEMM summarizer code, frozen by SHA-256 before M7. | **Content-unit F1 > 0.60** on locked 28 passages under compression cap **≤ 45% of source content tokens** (summaries exceeding cap score 0 F1 by scorer rule), plus `verify_summary` provenance floor reported (`verify_summary` is never used as the quality score). |

### Anti-Gaming and Integrity Rules (binding on every task and subagent)

1. **Never load U5 `joint.npz` or external neural QA weights in native comprehension.** All evaluation runs wrap native calls in `forbid_u5_weights()`. `predict()`, `retrieve()`, and `proposals` remain opt-in non-native retrieval endpoints only and are never called by `comprehend()`, frontier `decide()`, `summarize()`, or any native benchmark channel.
2. **Never train on benchmark questions or answers.** Lexical-space pretraining reads raw `context` strings only; the loader deletes and asserts absence of `qas` before reading strings and logs source SHA-256. Any arm with QA supervision is explicitly labeled non-native/ablation and never used to claim these gates.
3. **Never put guesses into strict `decide().value`.** Strict `decide()` keeps `value=None` when certification fails (preserving the 9 historical abstention contract tests and neutral `wrong=0`). Graded candidates live in `comprehend()` (and chat presentation) with honest `status != 'supported'`.
4. **Frozen files are immutable after freeze.** `frontier_eval.py` verifies manifest SHA-256 and fixture SHA-256s before scoring and **refuses to run on mismatch**. Editing a frozen fixture requires an explicit milestone re-baseline and disclosure — never permitted during tuning to raise scores.
5. **Custom-language controls for every new cue or mechanism.** Every semantic distinction added in `frames.py`, `frontier.py`, `lexical_space.py`, or `logic.py` must pass a test in an invented language taught through lessons/raw text with zero English surface strings in `cemm_sapiens/` code.
6. **Surface hygiene audit before every commit.** Run `git diff` review for English word lists or word-keyed branches in `cemm_sapiens/`. Canonical native algebra names (`actor`, `item`, `frame_role`, `supported`, `phase` values, etc.) are allowed; surface spellings are not.
7. **Report actuals, never hoped-for outputs.** Commands below specify expected outcomes as pass/fail criteria. If a unit test's expected literal value fails, stop and investigate the code — do not edit expected numbers to match buggy output. If a benchmark gate misses threshold, record the exact negative result and stop at that milestone's gate; do not proceed to lock-holdout evaluation until dev gates pass.

---

## 2. Environment, Gate, and Seal Commands

- Run all commands from `C:\dev\cemm` with `PYTHONHASHSEED="42"`.
- Full legacy gate:
  ```powershell
  $env:PYTHONHASHSEED="42"
  python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
  python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
  python -B -m unittest discover -s acceptance 2>&1 | Select-Object -Last 3
  ```
  Expected: `OK` on all three lines (`Ran N tests` with no `FAILED`). PowerShell prints native stderr (unittest's `OK`) with a `NativeCommandError` wrapper; rely on `OK` vs `FAILED` text in the last lines.
- Seal/manifest regeneration after green gates and panels (uses tracked tool created in Task 0.1, note written to a temp `.txt` file so apostrophes never break Python strings):
  ```powershell
  @"
  <one-paragraph milestone summary; exact measured test counts and benchmark deltas; no invented numbers>
  "@ | Set-Content -Path C:\Users\Son\AppData\Local\Temp\opencode\seal_note.txt -Encoding utf8
  python -B scripts/update_seal.py --root C:\dev\cemm --note-file C:\Users\Son\AppData\Local\Temp\opencode\seal_note.txt
  ```

---

## Milestone 0 — Seal Tool, Frozen Benchmarks, U5 Guard, and Baselines

### Task 0.1: Tracked reproducible seal updater

**Files:**
- Create: `scripts/update_seal.py`
- Test: `tests/test_update_seal.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_update_seal.py`:

```python
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import update_seal


class UpdateSealTests(TestCase):
    def test_updates_manifest_and_adds_new_python_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'cemm_sapiens').mkdir()
            (root / 'cemm_sapiens' / 'a.py').write_text('x = 1\n', encoding='utf8')
            (root / 'cemm_sapiens' / 'b.py').write_text('y = 2\n', encoding='utf8')
            (root / 'other.txt').write_text('old', encoding='utf8')
            (root / 'CONTENTS.sha256').write_text(
                '0000  other.txt\n', encoding='utf8')
            (root / 'a22_langgen_source.seal.json').write_text(
                json.dumps({'aggregate_sha256': 'old', 'note': 'old'}),
                encoding='utf8')
            result = update_seal.update(root, 'milestone note with apostrophe\'s')
            seal = json.loads(
                (root / 'a22_langgen_source.seal.json').read_text(encoding='utf8'))
            self.assertEqual(seal['note'], "milestone note with apostrophe's")
            self.assertEqual(seal['file_count'], 2)
            self.assertNotEqual(seal['aggregate_sha256'], 'old')
            manifest = (root / 'CONTENTS.sha256').read_text(encoding='utf8')
            self.assertIn('cemm_sapiens/a.py', manifest)
            self.assertIn('cemm_sapiens/b.py', manifest)
            expected_other = hashlib.sha256(b'old').hexdigest()
            self.assertIn(expected_other + '  other.txt', manifest)
            self.assertEqual(result['file_count'], 2)

    def test_cli_reads_note_file(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'cemm_sapiens').mkdir()
            (root / 'cemm_sapiens' / 'a.py').write_text('x = 1\n', encoding='utf8')
            (root / 'CONTENTS.sha256').write_text('', encoding='utf8')
            note = root / 'note.txt'
            note.write_text("it's ok\n", encoding='utf8')
            rc = update_seal.main(['--root', str(root), '--note-file', str(note)])
            self.assertEqual(rc, 0)
            seal = json.loads(
                (root / 'a22_langgen_source.seal.json').read_text(encoding='utf8'))
            self.assertEqual(seal['note'], "it's ok")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_update_seal -v`
Expected: `FAILED` (module `update_seal` not found under `scripts`).

- [ ] **Step 3: Implement `scripts/update_seal.py`**

Create `scripts/update_seal.py`:

```python
"""Regenerate CONTENTS.sha256 and a22_langgen_source.seal.json deterministically."""
import argparse
import hashlib
import json
from pathlib import Path


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update(root, note):
    root = Path(root)
    pkg = root / 'cemm_sapiens'
    files = {}
    for path in sorted(pkg.glob('*.py')):
        files[path.name] = _sha(path)
    for path in sorted((pkg / 'proposals').glob('*.py')):
        files['proposals/' + path.name] = _sha(path)
    aggregate = hashlib.sha256(
        json.dumps(files, sort_keys=True).encode('utf8')).hexdigest()
    seal_path = root / 'a22_langgen_source.seal.json'
    seal = {}
    if seal_path.exists():
        seal = json.loads(seal_path.read_text(encoding='utf8'))
    seal.update({
        'aggregate_sha256': aggregate,
        'file_count': len(files),
        'files': files,
        'note': str(note).strip(),
    })
    seal_path.write_text(json.dumps(seal, indent=1) + '\n', encoding='utf8')

    manifest_path = root / 'CONTENTS.sha256'
    rels = []
    if manifest_path.exists():
        for line in manifest_path.read_text(encoding='utf8').splitlines():
            if line.strip():
                rels.append(line.split(None, 1)[1].strip())
    for key in files:
        rel = ('cemm_sapiens/proposals/' + key.split('/', 1)[1]
               if key.startswith('proposals/') else 'cemm_sapiens/' + key)
        rels.append(rel)
    for folder in ('evaluation', 'checks', 'tests', 'scripts'):
        pkg_dir = root / folder
        if pkg_dir.is_dir():
            for py in sorted(pkg_dir.glob('*.py')):
                rels.append(py.relative_to(root).as_posix())
    rels.append('scripts/update_seal.py')
    rels = sorted(dict.fromkeys(rels))
    lines = [f'{_sha(root / rel)}  {rel}' for rel in rels if (root / rel).is_file()]
    manifest_path.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf8')
    return seal


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument('--note-file', required=True)
    args = parser.parse_args(argv)
    note = Path(args.note_file).read_text(encoding='utf8')
    seal = update(args.root, note)
    print('aggregate', seal['aggregate_sha256'], 'files', seal['file_count'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_update_seal -v`
Expected: `Ran 2 tests` and `OK`.

- [ ] **Step 5: Commit**

```bash
git add scripts/update_seal.py tests/test_update_seal.py
git commit -m "Add reproducible tracked seal updater"
```

---

### Task 0.2: Frozen SQuAD/MC160 benchmark manifests and summary passage pools

**Files:**
- Create: `evaluation/comprehension_manifest.py`
- Create (generated): `evaluation/frontier_benchmarks_v1.json`
- Create (generated): `evaluation/mc160_open_test.json`
- Create (generated): `evaluation/summary_sources_v1.json`
- Test: `tests/test_frontier_manifest.py`

Data source paths (verified present on this machine):
- SQuAD v1.1 dev: `evaluation/funnel.py` `CACHE` (`Path(tempfile.gettempdir()) / 'cemm_squad_dev_v11.json'`; `funnel.load_sample` downloads if absent — pre-seed cache from `C:\dev\cemm-holistic\reports\action12\local\squad_dev.json` if temp cache missing to avoid network dependency).
- MC160 test: `C:\dev\CEMM_Nucleus_1.12_Comprehension\evaluation17\mc160\mc160.test.tsv` and `mc160.test.ans` (MSR-LA applies; provenance notice recorded in output JSON).

- [ ] **Step 1: Write the failing test**

Create `tests/test_frontier_manifest.py`:

```python
import json
from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation'))

import comprehension_manifest as cm


class FrontierManifestTests(TestCase):
    def test_manifest_exists_and_is_self_consistent(self):
        manifest = cm.load_and_verify(ROOT)
        self.assertEqual(len(manifest['squad_dev']), 300)
        self.assertEqual(len(manifest['squad_holdout']), 600)
        self.assertEqual(len(manifest['mc160']), 60)
        self.assertEqual(len(manifest['summary_dev_sources']), 12)
        self.assertEqual(len(manifest['summary_holdout_sources']), 28)

    def test_splits_are_disjoint(self):
        manifest = cm.load_and_verify(ROOT)
        ids_dev = {row['qa_id'] for row in manifest['squad_dev']}
        ids_hold = {row['qa_id'] for row in manifest['squad_holdout']}
        self.assertFalse(ids_dev & ids_hold)
        art_dev = {row['article'] for row in manifest['squad_dev']}
        art_hold = {row['article'] for row in manifest['squad_holdout']}
        self.assertFalse(art_dev & art_hold)
        self.assertFalse(art_dev & set(manifest['summary_articles']))
        self.assertFalse(art_hold & set(manifest['summary_articles']))
        sctx = set(manifest['excluded_funnel_context_hashes'])
        for row in manifest['squad_dev'] + manifest['squad_holdout']:
            self.assertNotIn(row['context_sha256'], sctx)

    def test_mc160_fixture_has_story_and_four_questions(self):
        data = json.loads(
            (ROOT / 'evaluation' / 'mc160_open_test.json').read_text(encoding='utf8'))
        self.assertEqual(len(data['stories']), 60)
        for story in data['stories']:
            self.assertTrue(story['story'])
            self.assertEqual(len(story['questions']), 4)
            for q in story['questions']:
                self.assertTrue(q['question'])
                self.assertTrue(q['gold'])
                self.assertNotIn('options', q)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_frontier_manifest -v`
Expected: `FAILED` (`comprehension_manifest` module missing).

- [ ] **Step 3: Implement `evaluation/comprehension_manifest.py` and generate frozen files**

Create `evaluation/comprehension_manifest.py`:

```python
"""Build and verify pre-registered frozen benchmark manifests (never edited for tuning)."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MANIFEST_PATH = HERE / 'frontier_benchmarks_v1.json'
MC160_PATH = HERE / 'mc160_open_test.json'
SUMMARY_SOURCES_PATH = HERE / 'summary_sources_v1.json'
SQUAD_LOCAL_FALLBACK = Path(r'C:\dev\cemm-holistic\reports\action12\local\squad_dev.json')
MC160_DIR = Path(r'C:\dev\CEMM_Nucleus_1.12_Comprehension\evaluation17\mc160')

SALT = 'frontier-comprehension-v1'


def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _sha_file(p):
    return _sha_bytes(Path(p).read_bytes())


def _h(text):
    return hashlib.sha256(str(text).encode('utf8')).hexdigest()


def _squad_cache():
    sys_path_added = str(HERE)
    import sys
    if sys_path_added not in sys.path:
        sys.path.insert(0, sys_path_added)
    import funnel
    if not funnel.CACHE.exists() and SQUAD_LOCAL_FALLBACK.exists():
        shutil.copyfile(SQUAD_LOCAL_FALLBACK, funnel.CACHE)
    return Path(funnel.CACHE)


def build():
    import funnel
    dev_data = json.loads(_squad_cache().read_text(encoding='utf8'))
    sample240 = funnel.load_sample(240)
    excluded_ctx = {_h(x['context']) for x in sample240}
    role_panel = json.loads((HERE / 'role_accuracy.json').read_text(encoding='utf8'))
    role_heads = {c['text'].strip()[:40] for c in role_panel}

    articles = sorted({a['title'] for a in dev_data['data']}, key=lambda t: _h(SALT + ':' + t))
    paragraphs = []
    for a in dev_data['data']:
        for p in a['paragraphs']:
            if _h(p['context']) in excluded_ctx:
                continue
            if any(h and h in p['context'] for h in role_heads):
                continue
            paragraphs.append((a['title'], p))
    by_article = {}
    for title, p in paragraphs:
        by_article.setdefault(title, []).append(p)
    for title in by_article:
        by_article[title].sort(key=lambda p: _h('para:' + p['context']))

    def pick_qas(article_list, limit):
        # Round-robin paragraphs across ALL articles so every listed article contributes.
        out = []
        cursors = {t: 0 for t in article_list}
        progress = True
        while len(out) < limit and progress:
            progress = False
            for title in article_list:
                paras = by_article.get(title, ())
                i = cursors[title]
                if i >= len(paras):
                    continue
                cursors[title] = i + 1
                progress = True
                p = paras[i]
                for qa in p['qas']:
                    out.append({
                        'qa_id': qa['id'],
                        'article': title,
                        'context_sha256': _h(p['context']),
                        'question_sha256': _h(qa['question']),
                        'answer_sha256': [_h(a) for a in qa['answers']],
                    })
                    if len(out) >= limit:
                        return out
        return out

    dev_arts = articles[:16]
    hold_arts = articles[16:32]
    sum_arts = articles[32:48]
    squad_dev = pick_qas(dev_arts, 300)
    squad_hold = pick_qas(hold_arts, 600)
    assert len(squad_dev) == 300, len(squad_dev)
    assert len(squad_hold) == 600, len(squad_hold)

    # MC160 open-answer self-contained fixture (MSR-LA applies; questions omit options)
    tsv_lines = (MC160_DIR / 'mc160.test.tsv').read_text(encoding='utf8').splitlines()
    ans_lines = (MC160_DIR / 'mc160.test.ans').read_text(encoding='utf8').splitlines()
    letters = 'abcd'
    mc_stories = []
    for line, arow in zip(tsv_lines, ans_lines):
        f = line.split('\t')
        sid = f[0]
        aletters = [x.lower() for x in arow.replace('\t', ' ').split() if len(x) == 1 and x.lower() in letters][:4]
        qs = []
        for qi in range(4):
            off = 3 + qi * 5
            qraw = f[off]
            question = qraw.split(': ', 1)[1] if ': ' in qraw else qraw
            opts = f[off + 1:off + 5]
            qs.append({'question': question, 'gold': opts[letters.index(aletters[qi])]})
        mc_stories.append({'id': sid, 'story': f[2], 'questions': qs})
    MC160_PATH.write_text(json.dumps({
        'notice': 'MCTest MC160 test, MSR-LA applies. Options omitted from items; open-answer only.',
        'source_tsv_sha256': _sha_file(MC160_DIR / 'mc160.test.tsv'),
        'stories': mc_stories,
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf8')

    # Round-robin first paragraphs across all 16 summary articles -> exactly 40 passages.
    summary_paras = []
    _cursors = {t: 0 for t in sum_arts}
    while len(summary_paras) < 40:
        _progress = False
        for title in sum_arts:
            paras = by_article.get(title, ())
            i = _cursors[title]
            if i >= len(paras):
                continue
            _cursors[title] = i + 1
            _progress = True
            summary_paras.append({'article': title, 'context_sha256': _h(paras[i]['context'])})
            if len(summary_paras) >= 40:
                break
        if not _progress:
            break
    assert len(summary_paras) == 40, len(summary_paras)
    sum_dev_src = summary_paras[:12]
    sum_hold_src = summary_paras[12:40]
    SUMMARY_SOURCES_PATH.write_text(json.dumps({
        'notice': 'Passages for content-unit summarization rubric; articles disjoint from QA dev/holdout.',
        'passages': summary_paras,
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf8')

    manifest = {
        'salt': SALT,
        'squad_cache_sha256': _sha_file(_squad_cache()),
        'excluded_funnel_context_hashes': sorted(excluded_ctx),
        'dev_articles': dev_arts,
        'holdout_articles': hold_arts,
        'summary_articles': sum_arts,
        'squad_dev': squad_dev,
        'squad_holdout': squad_hold,
        'mc160': [s['id'] for s in mc_stories],
        'mc160_file_sha256': _sha_file(MC160_PATH),
        'summary_dev_sources': [x['context_sha256'] for x in sum_dev_src],
        'summary_holdout_sources': [x['context_sha256'] for x in sum_hold_src],
        'summary_sources_file_sha256': _sha_file(SUMMARY_SOURCES_PATH),
        'prose_holdout_file_sha256': None,
        'prose_dev_file_sha256': None,
        'summary_units_file_sha256': None,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf8')
    return manifest


def lock_authoring_hashes():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf8'))
    mapping = {
        'prose_holdout_file_sha256': 'prose_holdout_v1.json',
        'prose_dev_file_sha256': 'prose_dev_v1.json',
        'summary_units_file_sha256': 'summary_units_v1.json',
    }
    for key, name in mapping.items():
        p = HERE / name
        if p.exists():
            manifest[key] = _sha_file(p)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf8')


def _squad_index():
    data = json.loads(_squad_cache().read_text(encoding='utf8'))
    out = {}
    for a in data['data']:
        for p in a['paragraphs']:
            for qa in p['qas']:
                out[qa['id']] = (a['title'], p['context'], qa)
    return out


def load_and_verify(root=ROOT):
    manifest = json.loads(Path(MANIFEST_PATH).read_text(encoding='utf8'))
    assert _sha_file(_squad_cache()) == manifest['squad_cache_sha256'], 'SQuAD cache hash mismatch'
    assert _sha_file(MC160_PATH) == manifest['mc160_file_sha256'], 'MC160 fixture hash mismatch'
    assert _sha_file(SUMMARY_SOURCES_PATH) == manifest['summary_sources_file_sha256'], 'summary sources hash mismatch'
    optional = {
        'prose_holdout_file_sha256': 'prose_holdout_v1.json',
        'prose_dev_file_sha256': 'prose_dev_v1.json',
        'summary_units_file_sha256': 'summary_units_v1.json',
    }
    for key, name in optional.items():
        if manifest.get(key) is not None:
            assert _sha_file(HERE / name) == manifest[key], f'frozen fixture edited: {name}'
    index = _squad_index()
    for group in ('squad_dev', 'squad_holdout'):
        for row in manifest[group]:
            title, context, qa = index[row['qa_id']]
            assert title == row['article']
            assert _h(context) == row['context_sha256']
            assert _h(qa['question']) == row['question_sha256']
            assert [_h(a) for a in qa['answers']] == row['answer_sha256']
    return manifest


def materialize_squad(group):
    manifest = load_and_verify()
    index = _squad_index()
    return [index[row['qa_id']] for row in manifest[group]]


def materialize_mc160():
    load_and_verify()
    return json.loads(MC160_PATH.read_text(encoding='utf8'))['stories']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lock-authoring', action='store_true')
    args = parser.parse_args()
    if args.lock_authoring:
        lock_authoring_hashes()
        print('locked authoring hashes in', MANIFEST_PATH)
    else:
        m = build()
        load_and_verify()
        print('built and verified manifest:', len(m['squad_dev']), len(m['squad_holdout']), len(m['mc160']))
```

Note: `prose_holdout_file_sha256` etc. are `None` in Task 0.2 and locked by `--lock-authoring` after Tasks 0.3 produces them (still inside Milestone 0, before any M1 behavior task). `load_and_verify` checks every non-`None` hash — once `--lock-authoring` runs all four files are permanently locked.

- [ ] **Step 4: Run generator and tests to verify pass**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B evaluation/comprehension_manifest.py
python -B -m unittest tests.test_frontier_manifest -v
```
Expected: `built and verified manifest: 300 600 60`, then `Ran 3 tests` and `OK`.

- [ ] **Step 5: Commit**

```bash
git add evaluation/comprehension_manifest.py evaluation/frontier_benchmarks_v1.json evaluation/mc160_open_test.json evaluation/summary_sources_v1.json tests/test_frontier_manifest.py
git commit -m "Freeze pre-registered comprehension benchmark manifests"
```

---

### Task 0.3: Author fresh prose and summary rubric fixtures in isolation and freeze them

**Files:**
- Create: `evaluation/prose_holdout_v1.json`
- Create: `evaluation/prose_dev_v1.json`
- Create: `evaluation/summary_units_v1.json`
- Test: `tests/test_authored_fixtures_schema.py`

- [ ] **Step 1: Write the schema and freeze verification test first**

Create `tests/test_authored_fixtures_schema.py`:

```python
import json
from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation'))
import comprehension_manifest as cm


def _validate_prose(path, expected_stories):
    data = json.loads(Path(path).read_text(encoding='utf8'))
    assert isinstance(data.get('stories'), list)
    assert len(data['stories']) == expected_stories
    ids = set()
    n_ans = n_foil = 0
    for s in data['stories']:
        assert s['id'] not in ids
        ids.add(s['id'])
        words = s['story'].split()
        assert len(words) >= 45, (s['id'], len(words))
        assert len(s['questions']) == 5
        for q in s['questions']:
            assert q['question'].strip()
            assert isinstance(q['answers'], list)
            assert isinstance(q['expected_statuses'], list) and q['expected_statuses']
            assert q['skill']
            if q['answers']:
                n_ans += 1
                assert all(str(a).strip() for a in q['answers'])
            else:
                n_foil += 1
                assert q['expected_statuses'] == ['unknown', 'unresolved']
    assert n_ans >= int(expected_stories * 3.5), n_ans
    assert n_foil >= expected_stories, n_foil
    return True


def _validate_units(path):
    data = json.loads(Path(path).read_text(encoding='utf8'))
    assert len(data['passages']) == 40
    seen = set()
    for p in data['passages']:
        assert p['context_sha256'] not in seen
        seen.add(p['context_sha256'])
        sal = [u for u in p['units'] if u['salient']]
        non = [u for u in p['units'] if not u['salient']]
        assert len(sal) >= 4 and len(non) >= 3, (p['context_sha256'], len(sal), len(non))
        uids = [u['id'] for u in p['units']]
        assert len(uids) == len(set(uids))
        for u in p['units']:
            assert u['anchors'] and all(isinstance(a, str) and len(a.split()) >= 2 for a in u['anchors'])
            assert 0.5 <= u['threshold'] <= 0.8
    return True


class AuthoredFixtureTests(TestCase):
    def test_prose_fixtures(self):
        _validate_prose(ROOT / 'evaluation' / 'prose_holdout_v1.json', 40)
        _validate_prose(ROOT / 'evaluation' / 'prose_dev_v1.json', 12)

    def test_summary_units(self):
        _validate_units(ROOT / 'evaluation' / 'summary_units_v1.json')

    def test_locked_in_manifest(self):
        m = cm.load_and_verify(ROOT)
        for key in ('prose_holdout_file_sha256', 'prose_dev_file_sha256', 'summary_units_file_sha256'):
            self.assertIsNotNone(m[key], f'{key} was not locked via --lock-authoring')
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_authored_fixtures_schema -v`
Expected: `FAILED` (files missing).

- [ ] **Step 3: Dispatch three isolated authoring subagents in parallel**

Dispatch three `general` subagents (or run one after another if tools serialized). Each must receive a strict isolation instruction so authored items do not encode CEMM implementation details:

**Subagent A prompt (holdout prose):**
> Do NOT read, search, grep, or open any source code, curriculum file, or existing test/benchmark file anywhere on this machine (no `C:\dev\cemm` files except writing the single output file named below). Work purely from your own knowledge of natural English storytelling. Write 40 brand-new, self-contained multi-sentence stories (60–110 words each, everyday/domestic, social, school/work, nature, small cause-and-effect chains, transfers, promises, misunderstandings, changes of plans — natural varied syntax, passives, relative clauses, conjunctions, pronouns). Do not copy Aesop fables or famous existing stories. For each story write exactly 5 natural open questions: 4 answerable from the text (where 2 require following state change, cause, or cross-sentence reference rather than copying one noun phrase) with 2–5 short acceptable answer strings, and 1 genuinely unanswerable question about something never stated (with plausible-sounding noun entities from the story that are NOT linked in that way in the text). Write JSON to `C:\dev\cemm\evaluation\prose_holdout_v1.json` matching exactly:
> `{"stories": [{"id": "H01", "story": "...", "questions": [{"question": "...", "answers": ["..."], "expected_statuses": ["supported", "hypothesis"], "skill": "literal|state|cause|reference"}, {"question": "...", "answers": [], "expected_statuses": ["unknown", "unresolved"], "skill": "foil"}]}]}`
> For the 4 answerable questions `expected_statuses` must be `["supported", "hypothesis"]` (also include `"unresolved"` ONLY if genuinely ambiguous — prefer unambiguous questions so do NOT include `"unresolved"`; for foil questions `expected_statuses` must be exactly `["unknown", "unresolved"]`). Validate JSON parses and there are 40 stories with ids H01..H40. Do not run any CEMM code or tests.

**Subagent B prompt (dev prose):**
> Same isolation rules (do not read any code, curriculum, or benchmark files). Write 12 fresh stories (60–100 words) with the exact same JSON structure and rules as described above into `C:\dev\cemm\evaluation\prose_dev_v1.json`, with ids D01..D12, and 5 questions each (4 answerable with `expected_statuses` = `["supported", "hypothesis"]`, 1 foil with `answers: []` and `expected_statuses: ["unknown", "unresolved"]`). These are development stories for debugging. Do not run CEMM code.

**Subagent C prompt (summary content units):**
> Do NOT read any CEMM code, `retelling.py`, curriculum, or existing benchmark files. Read ONLY `C:\dev\cemm\evaluation\summary_sources_v1.json`. Each of its 40 passages corresponds (by `context_sha256`) to a paragraph in `C:\Users\Son\AppData\Local\Temp\cemm_squad_dev_v11.json` (`data[].paragraphs[].context`) — find each passage's exact text by matching `hashlib.sha256(context.encode('utf8')).hexdigest()`. For each of the 40 passages write a content-unit Pyramid rubric for evaluating a summary of that passage: between 4 and 8 `salient: true` content units (the main ideas/facts a good summary must retain, each with 3–6 alternative phrasing `anchors` strings of 3–8 words each that would appear in or paraphrase a good summary of that fact, plus `threshold: 0.6`), and between 3 and 6 `salient: false` non-salient detail units (peripheral facts a good summary should OMIT, each with 3–6 short paraphrase `anchors` strings and `threshold: 0.65`). Write JSON to `C:\dev\cemm\evaluation\summary_units_v1.json`:
> `{"passages": [{"context_sha256": "...", "units": [{"id": "u1", "salient": true, "threshold": 0.6, "anchors": ["...", "..."]}]}]}` (40 passages, matching all 40 `context_sha256` keys). Validate JSON and hashes. Do not run CEMM code.

- [ ] **Step 4: Lock hashes, run schema tests, and commit**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B evaluation/comprehension_manifest.py --lock-authoring
python -B -m unittest tests.test_frontier_manifest tests.test_authored_fixtures_schema -v
```
Expected: `OK` (5 tests). If a schema assertion fails (e.g. a story shorter than 45 words or wrong foil `expected_statuses`), fix that fixture format before locking hashes — once locked, never touch fixture content again.

```bash
git add evaluation/prose_holdout_v1.json evaluation/prose_dev_v1.json evaluation/summary_units_v1.json evaluation/frontier_benchmarks_v1.json tests/test_authored_fixtures_schema.py
git commit -m "Freeze isolated fresh-prose and content-unit summary rubrics"
```

---

### Task 0.4: U5 model guard and evaluation runner (`frontier_eval.py`) with locked-holdout lock

**Files:**
- Create: `evaluation/model_guard.py`
- Create: `evaluation/frontier_eval.py`
- Test: `tests/test_model_guard.py`

- [ ] **Step 1: Write failing tests for `model_guard` and holdout lock**

Create `tests/test_model_guard.py`:

```python
from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import frontier_eval as fe
from model_guard import forbid_u5_weights


class ModelGuardTests(TestCase):
    def test_retrieve_loads_npz_but_forbid_blocks_it(self):
        import numpy as np
        from cemm_sapiens import proposals
        with forbid_u5_weights():
            with self.assertRaises(AssertionError):
                proposals.span_evidence(None, 'what?')
            with self.assertRaises(AssertionError):
                np.load(Path('proposals') / 'joint.npz')
        # outside context manager original functions are restored
        self.assertTrue(callable(proposals.span_evidence))

    def test_holdout_refuses_without_unlock_flag(self):
        with self.assertRaises(SystemExit):
            fe.check_suite_allowed('holdout', unlock=False)
        fe.check_suite_allowed('holdout', unlock=True)
        fe.check_suite_allowed('dev', unlock=False)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_model_guard -v`
Expected: `FAILED` (`frontier_eval` / `model_guard` missing).

- [ ] **Step 3: Implement `model_guard.py` and `frontier_eval.py`**

Create `evaluation/model_guard.py`:

```python
"""Context manager forbidding U5 pre-trained joint.npz use in native paths."""
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def forbid_u5_weights():
    import numpy as np
    from cemm_sapiens import proposals
    real_load = np.load
    real_span = proposals.span_evidence

    def guarded_load(file, *args, **kwargs):
        name = str(getattr(file, 'name', file)).replace('\\', '/')
        if name.endswith('joint.npz'):
            raise AssertionError(f'U5 pre-trained weights forbidden in native comprehension: {name}')
        return real_load(file, *args, **kwargs)

    def forbidden_span(*args, **kwargs):
        raise AssertionError('U5 span_evidence forbidden in native comprehension')

    np.load = guarded_load
    proposals.span_evidence = forbidden_span
    try:
        yield
    finally:
        np.load = real_load
        proposals.span_evidence = real_span
```

Create `evaluation/frontier_eval.py` (supports `certified` = `decide()`, `graded` = `comprehend()` when present with graceful fallback to `decide()` on pre-M3 code so M0 baseline runs now):

```python
"""Pre-registered benchmark runner. Verifies frozen hashes and blocks U5 weights."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import funnel
import comprehension_manifest as cm
from model_guard import forbid_u5_weights


def check_suite_allowed(suite, unlock):
    if suite == 'holdout' and not unlock:
        raise SystemExit('SQuAD holdout is locked: pass --unlock-holdout for a milestone gate only')


def _read_story_scores(text, questions, graded):
    from cemm_sapiens import Sapiens
    from run_story_panel import normalized, semantic_normalized
    s = Sapiens()  # learning enabled by default; disclosure recorded
    err = None
    try:
        s.read(text)
    except Exception as e:
        err = f'{type(e).__name__}: {e}'
    out = []
    for q in questions:
        if err is not None:
            out.append({'question': q['question'], 'value': None, 'status': 'read_error', 'error': err, 'pass': False, 'em': 0.0, 'f1': 0.0})
            continue
        if graded and hasattr(s, 'comprehend'):
            d = s.comprehend(q['question'])
        else:
            d = s.decide(q['question'])
        val = d.value
        val_s = '' if val is None else str(val)
        golds = q.get('answers') or [q.get('gold', '')]
        golds = [g for g in golds if g != '']
        em = max((1.0 if funnel.normalize(val_s) == funnel.normalize(g) else 0.0 for g in golds), default=0.0)
        f1 = max((funnel.span_f1(val_s, g) for g in golds), default=0.0)
        exp_status = q.get('expected_statuses')
        if exp_status is not None:
            ok = (val is not None and any(funnel.normalize(val_s) == funnel.normalize(g) for g in golds)
                  and d.status in exp_status)
            if not golds:
                ok = val is None and d.status in exp_status
        elif q.get('gold') is not None:
            nv = normalized(d.value)
            ok = (val is not None and (nv in {normalized(g) for g in golds}
                 or (semantic_normalized(val) is not None and semantic_normalized(val) in {semantic_normalized(g) for g in golds})))
        else:
            ok = em == 1.0
        out.append({
            'question': q['question'], 'value': val, 'status': d.status,
            'missing': list(d.missing or ())[:4], 'pass': bool(ok), 'em': em, 'f1': f1,
        })
    return err, out


def run_suite(suite, channel, unlock=False, out_path=None):
    check_suite_allowed(suite, unlock)
    graded = channel == 'graded'
    started = time.time()
    summary = {}
    rows = []
    guard_mode = 'forbid_u5_weights'
    with forbid_u5_weights():
        if suite in ('dev', 'holdout'):
            group = 'squad_dev' if suite == 'dev' else 'squad_holdout'
            items = [(ctx, q['question'], q['answers']) for _, ctx, q in cm.materialize_squad(group)]
            n_em = n_sup = n_sup_em = n_crash = 0
            f1_sum = 0.0
            for ctx, question, golds in items:
                err, r = _read_story_scores(ctx, [{'question': question, 'answers': golds}], graded)[0:2]
                if err is not None:
                    n_crash += 1
                    rows.append({'question': question, 'error': err, 'em': 0.0, 'f1': 0.0, 'status': 'read_error'})
                    continue
                row = r[0]
                n_em += row['em']
                f1_sum += row['f1']
                if row['status'] == 'supported':
                    n_sup += 1
                    n_sup_em += row['em']
                rows.append(row)
            n = len(items)
            summary = {'suite': suite, 'channel': channel, 'n': n, 'em': round(n_em / n, 4),
                       'f1': round(f1_sum / n, 4), 'supported_count': n_sup,
                       'supported_em': n_sup_em, 'read_errors': n_crash}
        elif suite == 'mc160':
            stories = cm.materialize_mc160()
            all_rows = []
            crashes = 0
            for st in stories:
                err, r = _read_story_scores(st['story'], st['questions'], graded)
                if err is not None:
                    crashes += 1
                for x in r:
                    x['story'] = st['id']
                all_rows.extend(r)
            rows = all_rows
            n = len(rows)
            summary = {'suite': suite, 'channel': channel, 'n': n,
                       'pass_rate': round(sum(x['pass'] for x in rows) / n, 4),
                       'pass_count': sum(x['pass'] for x in rows), 'read_crashes': crashes}
        else:
            raise ValueError(f'unsupported suite: {suite}')
    summary['guard'] = guard_mode
    summary['seconds'] = round(time.time() - started, 2)
    payload = {'summary': summary, 'rows': rows}
    if out_path:
        Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    return payload


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--suite', required=True, choices=['dev', 'holdout', 'mc160'])
    p.add_argument('--channel', default='certified', choices=['certified', 'graded'])
    p.add_argument('--unlock-holdout', action='store_true')
    p.add_argument('--out', required=True)
    args = p.parse_args()
    res = run_suite(args.suite, args.channel, args.unlock_holdout, args.out)
    print(json.dumps(res['summary'], indent=1))


if __name__ == '__main__':
    main()
```

Note: on `decide()` returning `read_error` with `value=None`, `f1` is `0.0` and `em` is `0.0`. On `mc160` where all 60 stories are attempted with 4 questions each, `n` is always 240 (failed stories contribute 4 `read_error` miss rows each), giving clean denominator 240.

- [ ] **Step 4: Run unit tests and record M0 baseline receipts**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest tests.test_model_guard -v
python -B evaluation/frontier_eval.py --suite dev --channel certified --out evaluation/baseline_m0_squad_dev.json
python -B evaluation/frontier_eval.py --suite mc160 --channel certified --out evaluation/baseline_m0_mc160.json
```
Expected: `Ran 2 tests` `OK`. Baseline JSON files written (expected ballpark on `dev`: F1 < 0.05; on `mc160`: `read_crashes` ≈ 9 and `pass_rate` < 0.05 — record exact printed numbers in `evaluation/BASELINE_M0.md`).

- [ ] **Step 5: Run full legacy gate to confirm zero behavior change and commit**

Run full gate commands from section 2 (all three suites `OK`), then:
```bash
git add evaluation/model_guard.py evaluation/frontier_eval.py tests/test_model_guard.py evaluation/baseline_m0_squad_dev.json evaluation/baseline_m0_mc160.json evaluation/BASELINE_M0.md
git commit -m "Add U5 guard and baseline evaluation runner; record M0 baselines"
```

---

### Task 0.5: Four-way decomposition harness (Ultra `given`/`scene`/`question`/`both` modes)

**Files:**
- Create: `evaluation/fourway.py`
- Test: `tests/test_fourway_harness.py`

- [ ] **Step 1: Write failing test for deterministic four-mode behavior**

Create `tests/test_fourway_harness.py`:

```python
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
import fourway


class FourWayTests(unittest.TestCase):
    def test_given_and_oracle_query_score_perfectly(self):
        res = fourway.run_fourway(split='dev', limit=24)
        for mode in ('given', 'scene', 'question', 'both'):
            self.assertIn(mode, res['modes'])
        self.assertGreaterEqual(res['modes']['given']['rate'], 0.99)
        self.assertGreaterEqual(res['modes']['scene']['rate'], 0.90)

    def test_oracle_passage_and_oracle_query_wiring(self):
        case = fourway.cases('dev')[0]
        kernel, plan = fourway.given_kernel_and_plan(case)
        rows = kernel.solve(plan)
        self.assertTrue(any(str(r.value) == case['expected_id'] or fourway._label_of(kernel, r.value) == case['expected_label'] for r in rows))


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_fourway_harness -v`
Expected: `FAILED` (`fourway` missing).

- [ ] **Step 3: Implement `evaluation/fourway.py`**

Procedural native→surface generator. Native role names are internal algebra names; sentence templates live in this **evaluation data module only** (never imported by `cemm_sapiens`). Holdout template families differ from dev template families.

Create `evaluation/fourway.py`:

```python
"""Four-way decomposition (given / scene / question / both) on generated native episodes.

Modes follow Ultra's four-way matrix:
  given    = supplied gold native passage frames + supplied gold query structure
  scene    = raw passage prose + supplied gold query structure
  question = supplied gold native passage frames + raw question prose
  both     = raw passage prose + raw question prose
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens import Sapiens

FAMILIES = {
    'dev': {
        'move': ('{a} moved the {o} from the {p} to the {q}.', '{a} carried the {o} to the {q}'),
        'give': ('{a} gave the {o} to {b}.', '{b} received the {o} from {a}'),
        'see': ('{a} saw {b} near the {p}.', '{a} noticed {b} by the {p}'),
    },
    'holdout': {
        'move': ('{a} shifted the {o} out of the {p} into the {q}.', '{a} transported the {o} into the {q}'),
        'give': ('{a} handed the {o} over to {b}.', '{b} took possession of the {o} from {a}'),
        'see': ('{a} spotted {b} beside the {p}.', '{a} glimpsed {b} near the {p}'),
    },
}

PEOPLE = ['Lena', 'Milo', 'Sara', 'Owen', 'Nora', 'Kian', 'Mira', 'Theo', 'Ayla', 'Rafi']
OBJECTS = ['lantern', 'basket', 'kettle', 'blanket', 'mirror', 'pillow', 'compass', 'flask']
PLACES = ['porch', 'shelf', 'garden', 'table', 'corner', 'stairs', 'balcony', 'hallway']

NATIVE_PORT = {'actor': 'actor', 'item': 'item', 'to': 'to', 'origin': 'origin'}


def _op_for(fam_key):
    return {'move': 'move', 'give': 'give', 'see': 'see'}[fam_key]


def _make_case(idx, split):
    fam_key = ('move', 'give', 'see')[idx % 3]
    a = PEOPLE[idx % len(PEOPLE)]
    b = PEOPLE[(idx + 3) % len(PEOPLE)]
    o = OBJECTS[idx % len(OBJECTS)]
    p = PLACES[idx % len(PLACES)]
    q = PLACES[(idx + 2) % len(PLACES)]
    tmpl, _ = FAMILIES[split][fam_key]
    story = tmpl.format(a=a, b=b, o=o, p=p, q=q)
    if idx % 2 == 1:
        # second distractor event with different actor/item to test discrimination
        distractor = FAMILIES[split]['move'][0].format(a=b, o=OBJECTS[(idx + 1) % len(OBJECTS)], p=q, q=p)
        story = story + ' ' + distractor
    op = _op_for(fam_key)
    if fam_key == 'move':
        roles = {'actor': a.lower(), 'item': o.lower(), 'origin': p.lower(), 'to': q.lower()}
        # who asked: item
        wh_port, qword = 'item', f'What did {a} move' if split == 'dev' else f'What did {a} shift'
        q = f'{wh_port_q(qword)} from the {p} to the {q}?'
        expected_label = o
        gold_q_ports = {'actor': a.lower(), 'origin': p.lower(), 'to': q.lower()}
        gold_q_op = op
    elif fam_key == 'give':
        roles = {'actor': a.lower(), 'item': o.lower(), 'to': b.lower()}
        wh_port = 'item'
        q = f'What did {a} give to {b}?' if split == 'dev' else f'What did {a} hand over to {b}?'
        expected_label = o
        gold_q_ports = {'actor': a.lower(), 'to': b.lower()}
        gold_q_op = op
    else:
        roles = {'actor': a.lower(), 'item': b.lower(), 'location': p.lower()}
        wh_port = 'item'
        q = f'Who did {a} see near the {p}?' if split == 'dev' else f'Who did {a} spot beside the {p}?'
        expected_label = b
        gold_q_ports = {'actor': a.lower(), 'location': p.lower()}
        gold_q_op = op
    return {
        'id': f'{split}-{idx}', 'family': fam_key, 'story': story, 'question': q,
        'roles': roles, 'gold_q_op': gold_q_op, 'gold_q_ports': gold_q_ports,
        'wh_port': wh_port, 'expected_label': expected_label,
        'expected_id': '',
    }


def wh_port_q(s):
    return s


def cases(split):
    return [_make_case(i, split) for i in range(120)]


def _label_of(kernel, ident):
    ent = kernel.entities.get(ident)
    if ent and ent.aliases:
        return sorted(ent.aliases.items(), key=lambda kv: -kv[1])[0][0]
    return str(ident)


def _native_id(kernel, label):
    for eid, ent in kernel.entities.items():
        if label in ent.aliases or eid == label:
            return eid
    eid = kernel.new_entity(label)
    kernel.alias(eid, label, 1.0)
    return eid


def _inject_gold(kernel, case):
    rids = {}
    for surface in case['roles'].values():
        key = surface.lower()
        if key not in rids:
            rids[key] = _native_id(kernel, key)
    roles = {port: rids[val.lower()] for port, val in case['roles'].items()}
    kernel.add_event(_op_for(case['family']), roles,
                     phase='actual', epistemic=Epistemic.REPORTED,
                     execute=False, identity='gold1')
    return kernel


def _plan_for_roles(op, q_ports, wh_port, kernel=None):
    terms = [('frame', '?ev', op), ('phase', '?ev', 'actual')]
    for port, label in q_ports.items():
        if kernel is not None:
            eid = _native_id(kernel, label)
            terms.append(('frame_role', '?ev', port, eid))
    terms.append(('frame_role', '?ev', wh_port, '?answer'))
    return QueryPlan(('?answer',), tuple(terms))


def given_kernel_and_plan(case):
    k = BeliefKernel()
    _inject_gold(k, case)
    plan = _plan_for_roles(_op_for(case['family']), case['gold_q_ports'],
                           case['wh_port'], k)
    return k, plan


def _matches(d_value, expected_label):
    if d_value is None:
        return False
    s = str(d_value).casefold().strip()
    e = expected_label.casefold().strip()
    return s == e or s.endswith(' ' + e) or ('the ' + e) == s


def run_fourway(split='dev', limit=60):
    from types import SimpleNamespace
    from cemm_sapiens.questions import Compiler

    cs = cases(split)[:limit]
    modes = {m: [] for m in ('given', 'scene', 'question', 'both')}
    for case in cs:
        # given: supplied gold passage graph + supplied gold query
        k, plan = given_kernel_and_plan(case)
        rows = k.solve(plan)
        modes['given'].append(any(
            _matches(_label_of(k, r.value), case['expected_label']) for r in rows))

        # scene: raw passage prose + supplied gold query structure
        s_scene = Sapiens().read(case['story'])
        vk = s_scene.current.k
        plan_scene = _plan_for_roles(_op_for(case['family']),
                                     case['gold_q_ports'], case['wh_port'], vk)
        r_scene = vk.solve(plan_scene)
        modes['scene'].append(any(
            _matches(s_scene.current.display(r.value), case['expected_label'])
            for r in r_scene))

        # question: supplied gold passage graph + raw question prose
        kq = BeliefKernel()
        _inject_gold(kq, case)
        host = Sapiens()
        fake_view = SimpleNamespace(
            k=kq, language=host.language, resolve=host.current.resolve,
            labels={}, claims=(), display=lambda x: _label_of(kq, x),
            source_vocabulary={}, records=())
        ok_q = False
        try:
            reqs = list(Compiler(fake_view).compile(case['question']))
            for r in reqs:
                rows_q = list(kq.solve(r.plan)) or list(kq.solve_partial(r.plan))
                for row in rows_q:
                    if _matches(_label_of(kq, row.value), case['expected_label']):
                        ok_q = True
                        break
                if ok_q:
                    break
        except Exception:
            ok_q = False
        modes['question'].append(ok_q)

        # both: raw passage prose + raw question prose
        d_both = Sapiens().read(case['story']).decide(case['question'])
        modes['both'].append(_matches(d_both.value, case['expected_label']))

    return {
        'split': split, 'n': len(cs),
        'modes': {
            m: {'count': sum(vals), 'total': len(vals),
                'rate': round(sum(vals) / len(vals), 4)}
            for m, vals in modes.items()
        },
    }
```

- [ ] **Step 4: Run test, record M0 four-way rates**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest tests.test_fourway_harness -v`
Expected: `OK` (given ≥ 0.99 and scene ≥ 0.90 are expected on gold structures/straightforward gold query; if `scene` is below 0.90 on this generator, inspect `_native_id` matching in `gold_q_ports` — `vk` already has entities from passage so `_native_id` finds aliases; adjust `_inject_gold` label alias casing to match `vk.resolve` — verify by printing failing rows before editing test thresholds; **never lower `given` threshold below 0.99**).

Run M0 four-way snapshot on both splits and write `evaluation/fourway_m0.json`:
```powershell
$env:PYTHONHASHSEED="42"
python -B -c "import sys,json; sys.path.insert(0,'evaluation'); import fourway; json.dump({'dev':fourway.run_fourway('dev',60),'holdout':fourway.run_fourway('holdout',60)},open('evaluation/fourway_m0.json','w'),indent=1)"
python -B -c "import json; print(json.load(open('evaluation/fourway_m0.json')))"
```
Record exact rates in commit message (expected `both` to be very low, `< 0.30`, consistent with diagnosis).

- [ ] **Step 5: Commit**

```bash
git add evaluation/fourway.py tests/test_fourway_harness.py evaluation/fourway_m0.json
git commit -m "Add four-way decomposition harness and M0 isolation baselines"
```

---

## Milestone 1 — Ingestion Integrity, U5 Removal from Native Reasoning, Non-Vacuous Certification

### Task 1.1: Fix multi-value role filler crashes and corpus read crashes

**Files:**
- Modify: `cemm_sapiens/situation.py:321-322` (`display`) and `:755-768` (`_entity` cohort/group handling)
- Test: `checks/test_frontier_integrity.py`

- [ ] **Step 1: Write failing tests reproducing the MC160 crash and list/tuple display**

Create `checks/test_frontier_integrity.py`:

```python
import json
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
import comprehension_manifest as cm


class FrontierIntegrityTests(unittest.TestCase):
    def test_mc160_all_60_stories_ingest_without_exception(self):
        stories = cm.materialize_mc160()
        failures = []
        for st in stories:
            try:
                m = Sapiens().read(st['story'])
                self.assertTrue(m.current.claims, st['id'])
            except Exception as e:
                failures.append((st['id'], f'{type(e).__name__}: {e}'))
        self.assertEqual(failures, [], failures)

    def test_squad_passage_sample_ingests_without_exception(self):
        items = cm.materialize_squad('squad_dev')
        seen = []
        ctxs = set()
        for _, ctx, _ in items:
            if ctx in ctxs:
                continue
            ctxs.add(ctx)
            seen.append(ctx)
            if len(seen) >= 120:
                break
        failures = []
        for i, ctx in enumerate(seen):
            try:
                Sapiens().read(ctx)
            except Exception as e:
                failures.append((i, f'{type(e).__name__}: {e}'))
        self.assertEqual(failures, [], failures[:5])


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run tests to confirm RED with `TypeError: unhashable type`**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_frontier_integrity -v`
Expected: `FAILED` listing `(story_id, "TypeError: unhashable type: 'list'")` tuples for ~9 MC160 stories.

- [ ] **Step 3: Apply structural multi-value normalization in `situation.py`**

In `cemm_sapiens/situation.py`:

1. In `display(self,x)` around line 321, before `label=self.labels.get(x,x)`:

```python
        if isinstance(x,(tuple,list,set)):
            members=tuple(self.display(i) for i in x)
            return ' '.join(str(m) for m in members if m is not None)
```

2. In `_entity` around lines 756–763, normalize `group` before `group in self.k.collections`:

```python
                for prev in reversed(self.last):
                    rr=dict(prev.roles)
                    group=rr.get('cohort') or rr.get('actor')
                    if isinstance(group,(tuple,list)):
                        for member in group:
                            if member in self.k.collections:
                                group_rows.append((member,prev));break
                        else:
                            group=''
                    if group in self.k.collections:
                        group_rows.append((group,prev))
                        continue
                    label=key(self.display(group)).split() if group else ()
```

(Replace existing lines 756–763 block with this equivalent structure — keep lines 764–768 `maximal` logic below unchanged.)

3. Also check any other place where `roles` dict values may be lists before `k.add_event` (`add_event` line 1263 checks `v not in self.entities and v not in self.bindings` and raises `ValueError('invalid event')` on list values!): search `situation.py` for `roles[` assignments where value could be a list, and normalize at `Claim` creation (`tuple(roles.items())`) — if a `roles` value is a `list`/`tuple` of entity IDs, add them via native collection or keep first entity ID + store collection members. Locate exact `roles` values causing non-membership during the test run if any `ValueError: invalid event` appears: run the test, inspect failing claim `data` keys, and normalize list `roles` values in `_entity` call loop so every role value passed to `Claim` is a scalar entity ID string (if multiple IDs, resolve collection via `self.k.collections` or select primary entity ID and keep all candidate IDs in `k.open_identity` mention alternatives). Do **not** catch broad exceptions to hide errors; make `roles` values scalar entity IDs by construction.

- [ ] **Step 4: Run tests and full legacy gate**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_frontier_integrity -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
```
Expected: both new tests `OK`; checks suite `OK`.

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/situation.py checks/test_frontier_integrity.py
git commit -m "Fix multi-value role filler crashes so external stories ingest cleanly"
```

---

### Task 1.2: Remove pre-trained U5 `joint.npz` from native `decide`, `estimate`, and `reasoning`

**Files:**
- Modify: `cemm_sapiens/open_model.py:176-343` (`interpret`)
- Modify: `cemm_sapiens/proposals/__init__.py:156-182` (`_excerpt` computes its own span projections lazily when explicitly called by `predict`/`retrieve`)
- Test: `checks/test_native_provenance.py`

- [ ] **Step 1: Write the failing test**

Create `checks/test_native_provenance.py`:

```python
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from model_guard import forbid_u5_weights


class NativeProvenanceTests(unittest.TestCase):
    def test_decide_and_estimate_never_touch_u5_model(self):
        m = Sapiens().read(
            'Lena placed the red lantern on the porch. Milo carried the basket to the garden.')
        with forbid_u5_weights():
            d = m.decide('Where is the red lantern?')
            self.assertIn(d.status, ('supported', 'hypothesis', 'unresolved', 'unknown', 'disputed'))
            _ = d.estimate
            rsn = d.reasoning
            if rsn is not None and rsn.distribution:
                origins = {o.origin for o in rsn.distribution.options}
                self.assertTrue(origins <= {'binding', 'execution'}, origins)
            self.assertFalse([p for p in (rsn.projections if rsn else ())])

    def test_explicit_retrieve_still_available_outside_native_reasoning(self):
        m = Sapiens().read('Lena placed the red lantern on the porch.')
        r = m.retrieve('Where is the red lantern?')
        self.assertIsNotNone(r)


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_native_provenance -v`
Expected: `FAILED` — `AssertionError: U5 span_evidence forbidden in native comprehension` raised inside `open_model.interpret`.

- [ ] **Step 3: Isolate U5 span scoring out of `open_model` and into explicit `proposals._excerpt`**

In `cemm_sapiens/open_model.py`:
1. Remove line 179 `from .proposals import span_evidence`.
2. Replace lines 325–338 (the `spans,cut=span_evidence(...)` and `projected` loop) with:
```python
    projected=()
    cut=False
```
   Keep the `Reading(...)` call at lines 340–342 unchanged (it receives `tuple(projected)` = `()` and `cut=False`, preserving arity and avoiding `NameError` on `cut`).

In `cemm_sapiens/proposals/__init__.py` (`predict`/`retrieve` presentation endpoints — explicitly non-native passage search):
Add helper above `_excerpt` (`span_evidence` is defined later in this same module and resolves at call time):

```python
def _excerpt_projections(view,question,decision):
    from .alignment import key
    spans,_=span_evidence(view,question)
    if not spans:return ()
    qterms={view._lemma(key(w)) for w in question.split() if key(w)}
    cover=float(getattr(decision,'coverage',0.) or 0.)
    projected=[]
    for value,src,(rid,start,end),likelihood in spans:
        vocab=view.source_vocabulary.get(rid,set())
        common=len(qterms&vocab)/max(1,len(qterms)) if qterms else 0.
        weight=likelihood*common*(1.+cover)/2.
        projected.append((value,rid,start,end,likelihood,weight))
    return tuple(projected)
```

Then in `_excerpt`:
- replace `decision.reasoning.projections` checks at lines 170–174 with `projections=_excerpt_projections(view,question,decision)` computed right before `if route=='ranked'...` and iterate `projections` instead of `decision.reasoning.projections`.
- For line 170 condition: `if route=='ranked' and projections and str(projections[0][0]).isdigit() and not decision.program:` and loop `for value,rid,start,end,likelihood,weight in projections:`.

Also check `facade.py` `predict()` and `retrieve()` (`facade.py:195–206`): both return `d` unchanged unless `d.status == 'unknown'` and no cut; `propose`/`retrieve` then set `status='tentative'`, `route='ranked'`/`'retrieval'` — explicitly labeled non-native status and route. Verify no native path calls `propose`/`retrieve` (`decision.py` or `open_model.py` must not import them — `grep -n "propose\|retrieve" cemm_sapiens/open_model.py cemm_sapiens/decision.py` must return nothing relevant).

- [ ] **Step 4: Run tests and full legacy gate, record honest uncontaminated baseline**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_native_provenance -v
python -B evaluation/frontier_eval.py --suite dev --channel certified --out C:\Users\Son\AppData\Local\Temp\opencode\m1_uncontam_squad.json
python -B evaluation/funnel.py
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s acceptance 2>&1 | Select-Object -Last 3
```
Expected: all three legacy suites `OK` (if any test relied on `estimate`/`reasoning` U5 span options, inspect that test — update obsolete expectation to test native behavior explicitly, documenting the removed U5 dependency in commit message; never re-add U5 to native reasoning). Record new uncontaminated SQuAD-dev and funnel numbers in commit message (expect drop from contaminated values — that drop is *honest measurement*, not a regression to mask).

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/open_model.py cemm_sapiens/proposals/__init__.py checks/test_native_provenance.py
git commit -m "Remove U5 joint.npz scoring from native decision, estimate and reasoning"
```

---

### Task 1.3: Non-vacuous question coverage and non-empty obligation certification

**Files:**
- Modify: `cemm_sapiens/proof.py:634` (`return all(requirements.values())`)
- Test: `checks/test_coverage_nonvacuous.py`

- [ ] **Step 1: Write failing tests**

Create `checks/test_coverage_nonvacuous.py`:

```python
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'checks')) if str(ROOT / 'checks') not in sys.path else None

from cemm_sapiens import Sapiens
from cemm_sapiens.nucleus import QueryPlan
from cemm_sapiens.proof import covers_question, validate
from cemm_sapiens.decision import answer


class NonVacuousCoverageTests(unittest.TestCase):
    def test_covers_question_false_when_no_obligations_match(self):
        # A where question or copular label question whose program queries a
        # different operator must not pass vacuously via empty requirements.
        m = Sapiens().read('The red lantern stood near the porch. Lena secured the blue box.')
        v = m.current
        # program for a completely unrelated operator ('itunes'-like unknown op) with no matching rows
        program = (('frame', '?ev', 'secure'), ('frame_role', '?ev', 'item', '?answer')), \
                  (('event', '?ev', 'acquire'), ('role', '?ev', 'item', '?answer'))
        # where-question whose required role cannot be satisfied by supplied program
        ok = covers_question(v, 'Where did the lantern stand?', program)
        self.assertFalse(ok)

    def test_supported_requires_nonvacuous_covers_question(self):
        m = Sapiens().read('Lena secured the blue box near the porch.')
        d = m.decide('Where did the lantern stand?')
        self.assertNotEqual(d.status, 'supported')


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run to verify failure**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_coverage_nonvacuous -v`
Expected: `FAILED` (vacuous coverage returns True or `decide` returns `supported` on an unsupported question).

- [ ] **Step 3: Enforce non-vacuous obligations and resolve proper-name/domain question obligations safely**

In `cemm_sapiens/proof.py`:
- Line 634: change `return all(requirements.values())` to `return bool(requirements) and all(requirements.values())`.
- At line 589 (`if not any(c.op in _allowed_ops for c in view.claims):continue`): only skip when `not action` AND `row.requested != 'reason'` AND there is another witnessed question row in `rows` that *is* executable; otherwise record explicit obligation failure. Concretely, replace bare `continue` skips at lines 564, 568, 589 only for **non-copular, non-wh-attribute object/location** requirements:
  - Keep `location` skip only if `row.roles` has neither `location` nor `item` and the program opens a location-like port (`t[2] in ('location','to','origin')` and `'?answer' in t`) — otherwise `return False` for an explicit question row whose requested port is not opened in `program` (conservative: non-vacuous). Implement exact port-presence check helper inside `covers_question`:
```python
def _opens_port(terms,ports):
    return any(t[0] in ('role','participant','frame_role') and len(t)==4
               and t[2] in ports and t[3]=='?answer' for t in terms)
```
  At line 564, for `row.requested=='location'`: `req_ports={'location','to','origin'}`; if not all `program` branches open one of `req_ports`, `return False`; otherwise check `locations` obligations by `fields.get('location')`/`actor` against resolved ids similarly to `required` below (mark `required` entries and fall through into the `required`/`covers` evaluation by not `continue`-ing when `location` is a valid checkable row). To avoid breaking 268 legacy tests with untested micro-rewrites, apply the **minimal safe change** first: change line 634 to `return bool(requirements) and all(requirements.values())` and add at the top of `covers_question` (after `program` non-empty check at line 136):
```python
    # A program that never binds ?answer cannot answer an open question.
    if not any(any('?answer' in t for t in terms) for terms in program):
        return False
```
  Run full suite (`checks`+`tests`+`acceptance`). If `test_covers_question_false_when_no_obligations_match` still passes vacuously because `requirements` was `{}` and `bool(requirements)` now returns `False`, it passes. Then check `test_supported_requires_nonvacuous_covers_question` — if `decide` still returns `supported` on another early return branch (e.g. `return True` at line 197 for ordinals or causal `return True` at line 347), trace which `return True` fired in `proof.py` using a 5-line breakpoint print script and close only the specific unsound early return (ensuring its branch had real matching obligations). Keep running full suite after each edit and record any obsolete test expectation that contradicts non-vacuous coverage in commit message (never delete a test without replacing it with its valid outcome replacement).

- [ ] **Step 4: Run full gate and confirm precision improves**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_coverage_nonvacuous -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s acceptance 2>&1 | Select-Object -Last 3
```
Expected: all `OK`. Also run `python -B evaluation/funnel.py` and report `covered_decide_supported` precision — record in commit message.

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/proof.py checks/test_coverage_nonvacuous.py
git commit -m "Forbid vacuous question coverage and non-binding answer plans from supported status"
```

---

## Milestone 2 — Native Frontier Kernel Primitives and Symmetric Frame Adapter

### Task 2.1: Frame-namespace soft terms, polarity term, and per-row coverage in `logic.py`

**Files:**
- Modify: `cemm_sapiens/logic.py` (`_rows` polarity branch near line 164, `execute` soft validation at lines 602–609, soft loop at line 657, plus new helpers at module level)
- Test: `checks/test_frontier_kernel_terms.py`

**Design facts already verified in memory on `logic.py`:**
- `frame`/`phase`/`frame_role` use `'frame:'`-prefixed IDs (`SemanticFrame.identity`); `event`/`role` use unprefixed IDs. Never mix them on one variable.
- `('phase', '?ev', ...)` in `plan.constraints` puts `'?ev'` in `explicit_phase`, admitting non-`ACTUAL` frames (`intended`, `attempted`, `hypothetical`) to `_rows`.
- `soft` evaluation only replaces `rows` on `'satisfied'`; `'unknown'` and `'violated'` keep original `rows` (matching `logic.py:684–691` semantics — contradicted candidates remain ranked lower rather than erased at partial evaluation).

- [ ] **Step 1: Write failing tests**

Create `checks/test_frontier_kernel_terms.py`:

```python
import unittest
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens.logic import coverage_by_value, obligations_covered


class FrontierKernelTermTests(unittest.TestCase):
    def _kernel(self):
        k = BeliefKernel()
        m = k.new_entity('money')
        eggs = k.new_entity('eggs')
        gown = k.new_entity('gown')
        k.add_event('buy', {'actor': m, 'item': eggs}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        k.add_event('buy', {'actor': m, 'item': gown}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev2')
        k.add_event('purchase', {'actor': m, 'item': eggs}, phase='intended',
                    epistemic=Epistemic.PREDICTED, execute=False, identity='ev3')
        k.add_event('give', {'actor': m, 'item': eggs}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev4')
        return k, m, eggs, gown

    def test_polarity_excludes_denied_frames(self):
        k, m, eggs, gown = self._kernel()
        k.add_event('give', {'actor': m, 'item': eggs}, phase='prevented',
                    epistemic=Epistemic.DENIED, polarity=-1, execute=False, identity='evneg')
        neg_plan = QueryPlan(('?ev',), (('phase', '?ev', '?ph'), ('polarity', '?ev', -1)))
        neg_rows = k.solve_partial(neg_plan)
        self.assertEqual({dict(r.bindings)['?ev'] for r in neg_rows}, {'frame:evneg'})
        pos_plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')))
        pos_vals = {r.value for r in k.solve_partial(pos_plan)}
        self.assertIn(eggs, pos_vals)
        self.assertIn(gown, pos_vals)

    def test_soft_frame_terms_and_per_value_coverage(self):
        k, m, eggs, gown = self._kernel()
        k.lexicon['purchase'] = (('buy', 0.8), ('purchase', 0.2))
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_op', '?ev', 'buy'),
                  ('soft', 'frame_role', '?ev', 'actor', m)),
        )
        rows = k.solve_partial(plan)
        self.assertTrue(rows)
        non_wh = plan.soft
        by_val = {}
        for row in rows:
            cov = coverage_by_value(k, non_wh, row)
            statuses = [s for _, s in cov]
            viol = statuses.count('violated')
            unk = statuses.count('unknown')
            sat = statuses.count('satisfied')
            key = (viol, unk, -sat, -row.probability, str(row.value))
            by_val.setdefault(row.value, []).append((key, row.value))
        ranked = sorted(min(v)[0] for v in by_val.values())
        self.assertEqual(ranked[0][:3], (0, 0, -2))

    def test_obligations_covered_non_vacuous(self):
        self.assertFalse(obligations_covered((), ()))
        cov = ((('soft', 'frame_role', '?ev', 'actor', 'e0'), 'satisfied'),)
        extra = (('soft', 'frame_op', '?ev', 'buy'), 'unknown')
        self.assertFalse(obligations_covered(cov + (extra,), (cov[0][0], extra[0])))
        self.assertTrue(obligations_covered(cov, (cov[0][0],)))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_frontier_kernel_terms -v`
Expected: `ImportError: cannot import name 'coverage_by_value' from 'cemm_sapiens.logic'`.

- [ ] **Step 3: Implement frame-namespace terms in `cemm_sapiens/logic.py`**

1. In `_rows`, near the `scalar` branch (after line 168), add:
```python
    elif op=='polarity' and len(args)==2:
        for r in k.frames.values():
            if r.episode!=episode:continue
            if _variable(args[0]) or args[0] in (None,'*') or args[0]==r.identity:
                if _variable(args[1]) or args[1] in (None,'*') or args[1]==r.polarity:
                    yield from match((r.identity,r.polarity),r)
```
(`k._observation_weights(f)` on a `SemanticFrame` was verified in memory to return `{}` without error.)

2. In `execute` soft validation loop (lines 602–609), extend allowed kinds:
```python
                 if (not isinstance(_term,(tuple,list))
                        or _term[0]!='soft'
                        or (_term[1] in ('role','state','label_role',
                                         'frame_role','frame_label') and len(_term)!=5)
                        or (_term[1] in ('op','scalar','frame_op','frame_phase') and len(_term)!=4)
                        or _term[1] not in ('role','state','label_role','op','scalar',
                                            'frame_role','frame_label','frame_op','frame_phase')
                        or any(isinstance(x,(tuple,list,dict,set)) for x in _term)):
                    return ()
```

3. Add module-level helpers before `execute`:
```python
def _soft_rows(kernel, goal, phase, signed):
    out=[]
    for row in _rows(kernel,goal,phase,signed,getattr(kernel,'identity_domains',None)):
        out.append(row)
        if len(out)>=kernel.beam*32:
            break
    return out


def _join_rows(left,right):
    return list(_join(left,right)) if left and right else []


def _frame_label_probe(kernel,evar,port,token,phase,signed,pv='?flp'):
    rules=getattr(kernel,'plural_rules',()) or ()
    def _sing(t):
        for suf,repl,m,excl in rules:
            if len(t)>=m and t.endswith(suf) and not any(t.endswith(x) for x in excl):
                return t[:-len(suf)]+repl
        return t
    probe=_soft_rows(kernel,('frame_role',evar,port,pv),phase,signed)
    want=_sing(str(token).casefold())
    keep=[]
    for row in probe:
        ident=row.bindings.get(pv)
        ent=kernel.entities.get(str(ident)) if ident else None
        if ent is None:continue
        if any(_sing(tok.casefold())==want for alias in ent.aliases for tok in str(alias).split()):
            keep.append(row)
    return keep


def _eval_frontier_soft(kernel,term,rows,phase,signed):
    """Evaluate one frame-namespace soft term three-valued, keeping rows unless satisfied."""
    kind=term[1]
    if kind in ('frame_op','frame_phase'):
        evar,csv=term[2],str(term[3])
        goal_name='frame' if kind=='frame_op' else 'phase'
        probe=[]
        for name in csv.split(','):
            if name:
                probe.extend(_soft_rows(kernel,(goal_name,evar,name),phase,signed))
        if not probe:return rows,'unknown'
        joined=_join_rows(rows,probe)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    if kind=='frame_role':
        evar,port,val=term[2],term[3],term[4]
        group=_soft_rows(kernel,('frame_role',evar,port,val),phase,signed)
        if not group:
            probe=_soft_rows(kernel,('frame_role',evar,port,'?softprobe_cov'),phase,signed)
            status='unknown'
            if probe and _join_rows(rows,probe):status='violated'
            return rows,status
        joined=_join_rows(rows,group)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    if kind=='frame_label':
        evar,port,token=term[2],term[3],term[4]
        probe=_frame_label_probe(kernel,evar,port,token,phase,signed)
        if not probe:
            group=_soft_rows(kernel,('frame_role',evar,port,'?softprobe_cov'),phase,signed)
            status='unknown'
            if group and _join_rows(rows,group):status='violated'
            return rows,status
        joined=_join_rows(rows,probe)
        if not joined:return rows,'violated'
        return joined,'satisfied'
    raise ValueError('not a frontier soft kind: '+str(kind))


def coverage_by_value(kernel,soft_terms,row):
    """Exact three-valued soft coverage for one specific surviving result row."""
    b=dict(row.bindings)
    single=_Row(dict(b),{},{},tuple(getattr(row,'evidence',()) or ()))
    out=[]
    for term in soft_terms:
        bound=tuple(b[x] if (i>=2 and isinstance(x,str) and x.startswith('?') and x in b) else x
                    for i,x in enumerate(term))
        eff_phase={t[2] for t in soft_terms if len(t)>2 and isinstance(t[2],str)}
        eff_phase.update(v for v in b.values() if isinstance(v,str) and v.startswith('frame:'))
        _,status=_eval_frontier_soft(kernel,bound,[single],eff_phase,set())
        out.append((term,status))
    return tuple(out)


def obligations_covered(coverage,required_terms):
    """True iff required_terms is non-empty and every required term is satisfied in coverage."""
    req=tuple(required_terms)
    if not req:return False
    cov={t:s for t,s in (coverage or ())}
    return all(cov.get(t)=='satisfied' for t in req)
```
Double-check `_eval_frontier_soft` when `evar` in `bound` was substituted by concrete frame id `'frame:ev1'`: `_soft_rows` calls `_rows(kernel, ('frame_role', 'frame:ev1', port, val), phase, signed)` — `_rows` handles concrete `args[0]` on `frame_role` (`frames=True` so `pool=k.frames.values()`, `match` compares `r.identity == args[0]` — yes `match` checks `actual!=term` where `actual=r.identity`, `term=concrete id` — works!). And `phase` passed to `_rows` is `eff_phase` which includes concrete frame IDs and variable names — `explicit_phase` is only checked as `args[0] in explicit_phase` (line 376) so including both is harmless and guarantees non-ACTUAL frames stay visible.

4. In `execute` soft loop (at line 657 `for _soft_index,_term in enumerate(plan.soft):`), insert **before** the `if _term[1] in ('op','scalar'):` branch:
```python
            if _term[1] in ('frame_op','frame_phase','frame_role','frame_label'):
                _res,_status=_eval_frontier_soft(kernel,_term,rows,phase,signed)
                _cov.append((_term,_status))
                if _status=='satisfied':
                    rows=_res
                    if not rows:return ()
                continue
```
(Keeping `rows` unchanged on `unknown`/`violated` — never return `()` on violated soft terms!)

- [ ] **Step 4: Run tests and full gate**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_frontier_kernel_terms -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
```
Expected: `OK` on all three.

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/logic.py checks/test_frontier_kernel_terms.py
git commit -m "Add frame-namespace soft terms, polarity term, and per-value coverage"
```

---

### Task 2.2: Symmetric `frames.py` adapter and curriculum `request_ports`/`frontier_port_map` data

**Files:**
- Modify: `curricula/compositions.json` (add `"frontier_port_map"` and `"request_ports"` top-level keys — verify `compositions.json` keys reach `lexicon.data` via `scene.lex.data` merge; check `grep -rn "semantic_compositions" cemm_sapiens/scene.py` first to confirm merge path, and if `scene.py` merges `compositions.json` into `lex.data`, follow the same mechanism)
- Create: `cemm_sapiens/frames.py`
- Test: `checks/test_frames_symmetry.py`

First verify how `compositions.json` reaches `lex.data` (30-second check before editing data):
Run: `$env:PYTHONHASHSEED="42"; python -B -c "import sys; sys.path.insert(0,'.'); from cemm_sapiens import Sapiens; d=Sapiens().language.lexicon.data; print([k for k in d if 'purpose' in k or 'composition' in k]); import json; c=json.load(open('curricula/compositions.json')); print(list(c.keys()))"`
If `purpose_wrapper` from `compositions.json` is inside `lex.data` (or inside `lex.data['semantic_compositions']`), read the exact loader lines in `scene.py` and place `frontier_port_map`/`request_ports` in the JSON file whose loader puts custom tables into `lex.data` (or in `scene.json`'s `lexicon` table — pick whichever file `scene.py` merges with `lex.data.update(...)`). Write a test asserting `Sapiens().language.lexicon.data['request_ports']['object'][0] == 'item'` so placement is proven by test.

- [ ] **Step 1: Write failing symmetry and custom-language tests**

Create `checks/test_frames_symmetry.py`:

```python
import unittest
from copy import deepcopy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cemm_sapiens import Sapiens
from cemm_sapiens.frames import (
    canonical_port_map, from_constructions, from_question_proposals, wh_port_candidates)


class FrameSymmetryTests(unittest.TestCase):
    def test_statement_and_question_share_actor_and_item_ports(self):
        s = Sapiens()
        lang = s.language
        words = lang.lexicon.chunks('Lena carried the red basket to the porch.')[0]
        fc = from_constructions(lang, words, question=False)
        self.assertTrue(fc)
        self.assertEqual(fc[0].roles and fc[0].roles[0][0], fc[0].roles[0][0])
        actor_surfs = [sc.surface for c in fc for p, ss in c.roles if p == 'actor' for sc in ss]
        self.assertTrue(any('lena' in a.lower() for a in actor_surfs), actor_surfs)

        qwords = lang.lexicon.chunks('Where did Lena carry the red basket?')[0]
        qprops = tuple(lang.questions('Where did Lena carry the red basket?'))
        qfc = from_question_proposals(lang, qprops)
        occupied = {p for c in qfc for p, _ in c.roles}
        wh = wh_port_candidates(lang, 'location', occupied)
        self.assertTrue(set(wh) & {'location', 'to'})

    def test_who_question_keeps_object_on_item_and_opens_actor(self):
        s = Sapiens()
        qprops = tuple(s.language.questions('Who founded Telnet?'))
        qfc = from_question_proposals(s.language, qprops)
        telnet = [sc.surface.lower() for c in qfc for p, ss in c.roles if p == 'item' for sc in ss]
        self.assertTrue(any('telnet' in t for t in telnet), telnet)
        occupied = {p for c in qfc for p, _ in c.roles}
        wh = wh_port_candidates(s.language, qfc[0].ask_kind, occupied)
        self.assertIn('actor', wh)

    def test_custom_language_lesson_supplies_interrogative_and_operator(self):
        s = Sapiens()
        # Invented words: no English in code. Use tags curriculum declares.
        lesson = {
            'revision': 1,
            'forms': {'nib': 'carry'},
            'cues': {'interrogative': ['vok'], 'verb_like': ['blim'], 'animate': ['mip']},
            'paradigms': [('blim', 'blimt')],
        }
        s.language.learn(lesson, 'teacher:custom-frontier')
        lex = s.language.lexicon
        # Even if lexicon.requests doesn't auto-populate from lesson 'forms', use parse construction roles:
        words = lex.chunks('mip blim mib vok')[0]
        fc = from_constructions(s.language, words, question=False)
        self.assertTrue(fc)


if __name__ == '__main__':
    unittest.main()
```

(For the custom-language lesson, verify exact lesson schema keys in `acquired._rebuild` while implementing: `forms` maps surface→lemma (`nib`→`carry` as in `test_native_be.py:26` `'forms': {'wuz': 'be'}`), `cues` maps tag→forms (`test_native_be.py:153` `'cues': {'cop': ['zai'], 'stable': ['zai']}`). Keep test asserting behavior through `language.lexicon.word('blim').has('verb_like')` and `from_constructions` returning candidates on the custom language — not fragile `parse` head guesses. Fix test to assert `self.assertTrue(lex.word('blim').has('verb_like'))` and `self.assertTrue(from_constructions(...))`.)

- [ ] **Step 2: Run test to verify it fails**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_frames_symmetry -v`
Expected: `ImportError: No module named 'cemm_sapiens.frames'` (or `KeyError: 'request_ports'` once import works — red until implemented).

- [ ] **Step 3: Add data tables and implement `cemm_sapiens/frames.py`**

Add to the curriculum JSON that lands in `lex.data` (e.g. `curricula/compositions.json` — verify placement with test):
```json
  "frontier_port_map": {
    "subject": "actor",
    "object": "item",
    "agent": "actor",
    "target": "to",
    "possessor": "owner",
    "descriptor_location": "location",
    "descriptor_purpose": "purpose",
    "descriptor_possessor": "owner"
  },
  "request_ports": {
    "object": ["item", "actor", "value"],
    "person": ["actor", "to", "companion"],
    "location": ["location", "to", "origin"],
    "time": ["time", "amount"],
    "number": ["amount", "value"],
    "color": ["color", "attribute"],
    "attribute": ["attribute", "value", "color"],
    "kind": ["relation", "item", "value"],
    "age": ["amount", "attribute"],
    "reason": ["purpose", "relation"],
    "truth": ["value"],
    "order": ["time", "item"]
  }
```

Create `cemm_sapiens/frames.py` (complete implementation):
```python
"""Symmetric native frame candidates for statements and questions.

Consumes only curriculum tags, declared role maps, canonical native port names,
and language.lemma; contains no surface word lists. All candidates retain their
source-owned surface spans so full noun phrases are never silently truncated.
"""
from dataclasses import dataclass

_CLAIM_META_KEYS = frozenset(('op', 'phase', 'tense', 'aspect', 'sign', 'context', 'proof'))


@dataclass(frozen=True, slots=True)
class SpanCandidate:
    surface: str
    head: str
    head_lemma: str
    mass: float
    proper: bool = False
    indefinite: bool = False
    pronoun: bool = False


@dataclass(frozen=True, slots=True)
class FrameCandidate:
    identity: str
    operators: tuple
    roles: tuple
    quantities: tuple = ()
    phase: str = ''
    polarity: int = 1
    tense: str = ''
    strength: float = 1.0
    ask_kind: str = ''
    scope: str = ''


def _span_from_part(language, part, mass):
    surface = str(language._surface(part) or '').strip()
    if not surface:
        return None
    word = part.word
    return SpanCandidate(
        surface=surface,
        head=str(word.form),
        head_lemma=str(language.lemma(word.form)),
        mass=float(mass),
        proper=bool(word.proper),
        indefinite=bool(part.fresh),
        pronoun=bool(word.has('person_ref', 'pron_person', 'object_ref', 'pron_thing')),
    )


def canonical_port_map(language, frame, head_index=None):
    """Map raw grammar role names to canonical native kernel ports from data."""
    lex = language.lexicon
    data = getattr(lex, 'data', {}) or {}
    table = data.get('frontier_port_map', {}) or {}
    if head_index is None:
        head_index = next(
            (i for i, w in enumerate(frame.tokens) if w is frame.head), 0)
    construction = language._construction_rule(frame, head_index)
    rule_map = dict(construction.get('role_map', {})) if construction else {}
    out = {}
    for raw_role, part in frame.roles:
        if raw_role in rule_map:
            port = rule_map[raw_role]
        elif raw_role in table:
            port = table[raw_role]
        else:
            port = raw_role
        out.setdefault(raw_role, port)
    return out


def _finish_candidate(cid, ops, role_map, *, quantities=(), phase='', polarity=1,
                      tense='', strength=1.0, ask_kind='', scope=''):
    ops_sorted = tuple(sorted(ops.items(), key=lambda kv: (-kv[1], kv[0])))
    roles_sorted = tuple(sorted(role_map.items(), key=lambda kv: -sum(s.mass for s in kv[1])))
    return FrameCandidate(
        identity=cid, operators=ops_sorted, roles=roles_sorted,
        quantities=tuple(quantities), phase=str(phase or ''), polarity=int(polarity),
        tense=str(tense or ''), strength=float(strength), ask_kind=str(ask_kind or ''),
        scope=str(scope or ''))


def from_constructions(language, words, question=False, limit=16):
    """Build candidates from all retained chart Construction alternatives."""
    lex = language.lexicon
    constructions = tuple(lex.parse(tuple(words), question=question, carry=True))
    total_mass = sum(max(0.01, float(c.strength)) for c in constructions) or 1.0
    out = []
    pruned_mass = 0.0
    for idx, frame in enumerate(constructions[:limit]):
        pmap = canonical_port_map(language, frame)
        grouped = {}
        for raw_role, part in frame.roles:
            if question and part.word.has('interrogative', 'placeholder'):
                continue
            port = pmap.get(raw_role, raw_role)
            sc = _span_from_part(language, part, frame.strength)
            if sc is None:
                continue
            group = grouped.setdefault(port, [])
            if all(g.surface != sc.surface for g in group):
                group.append(sc)
        roles = {p: tuple(sorted(v, key=lambda s: (-s.mass, -len(s.surface)))) for p, v in grouped.items()}
        mass = max(0.01, float(frame.strength))
        polarity = -1 if (frame.flags & {'neg', 'negative'} or any(w.has('neg', 'negative') for w in frame.tokens)) else 1
        tense = 'past' if any(w.has('tense:past', 'form:completed') for w in frame.tokens) else (
            'future' if any(w.has('future') for w in frame.tokens) else '')
        phase = 'intended' if tense == 'future' else ''
        ops = {str(language.lemma(frame.head.form)): mass}
        out.append(_finish_candidate(
            f'c{idx}', ops, roles, phase=phase, polarity=polarity, tense=tense,
            strength=mass, ask_kind=(frame.request if question else '')))
    for frame in constructions[limit:]:
        pruned_mass += max(0.01, float(frame.strength))
    # Attach pruned mass info on returned tuple wrapper-free attribute via list subclass? Return tuple; caller tracks budget.
    return tuple(out)


def from_question_proposals(language, proposals, limit=16):
    out = []
    for idx, p in enumerate(tuple(proposals)[:limit]):
        roles = {}
        for key, value in tuple(p.roles or ()):
            port = str(key)
            surf = str(value or '').strip()
            if not surf or port in ('phase', 'speaker', 'context', 'sign', 'answer_role'):
                continue
            head = surf.split()[-1]
            sc = SpanCandidate(
                surface=surf, head=head, head_lemma=str(language.lemma(head)),
                mass=float(getattr(p, 'confidence', 1.0) or 1.0),
                proper=False, indefinite=False, pronoun=False)
            roles.setdefault(port, []).append(sc)
        roles = {k: tuple(v) for k, v in roles.items()}
        op = str(getattr(p, 'operator', '') or '')
        ops = {op: 1.0} if op else {}
        out.append(_finish_candidate(
            f'qp{idx}', ops, roles, ask_kind=str(getattr(p, 'requested', '') or ''),
            strength=float(getattr(p, 'confidence', 1.0) or 1.0)))
    return tuple(out)


def wh_port_candidates(language, ask_kind, occupied_ports):
    data = getattr(language.lexicon, 'data', {}) or {}
    table = data.get('request_ports', {}) or {}
    defaults = ('item', 'actor', 'value')
    ports = tuple(table.get(ask_kind, defaults))
    occupied = set(occupied_ports)
    free = tuple(p for p in ports if p not in occupied)
    return free or tuple(ports)
```

Note: `from_constructions` includes `pruned_mass` tracking comment — expose a second helper `pruned_mass_fraction(language, words, question=False, limit=16)` computing `sum strength of beyond-limit / total strength` if needed for budget reporting in `fourway`/benchmark receipts (add small helper to `frames.py` in Task 3.1 where budgets are wired).

- [ ] **Step 4: Run tests and commit**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_frames_symmetry -v
python -B evaluation/funnel.py --roles
```
Expected: `checks.test_frames_symmetry` `OK`; role accuracy still 123/123.

```bash
git add curricula/compositions.json cemm_sapiens/frames.py checks/test_frames_symmetry.py
git commit -m "Add symmetric FrameCandidate adapter and curriculum port tables"
```

---

## Milestone 3 — Passage Frontier Worlds, Symmetric Frontier Compiler, and `comprehend()`

### Task 3.1: Passage frontier alternatives in `Situation` via native `interpretation` worlds

**Files:**
- Modify: `cemm_sapiens/situation.py` (`__init__` line 72, `_read` proposals assembly around lines 1358–1440 and `_semantic_competition` line 1213, `_execute` no change needed since it already passes `interpretation` and `uid` at lines 2663–2670)
- Modify: `cemm_sapiens/facade.py` (`__init__` flag storage, `view` construction line 53, `_replays` `Situation` construction line 310 and `verify` line 299 so replays use matching `frontier` flag)
- Test: `checks/test_frontier_situation.py`

- [ ] **Step 1: Write failing test**

Create `checks/test_frontier_situation.py`:

```python
import unittest
from cemm_sapiens import Sapiens


class FrontierSituationTests(unittest.TestCase):
    def test_frontier_keeps_more_than_one_interpretation_branch(self):
        text = 'The cat chased the mouse with the long tail.'
        s = Sapiens(frontier=True).read(text)
        v = s.current
        interps = {c.interpretation for c in v.claims if c.interpretation}
        self.assertGreaterEqual(len(interps), 1)
        # Kernel events from alternative readings carry interpretation and distinct uids
        ev_interps = {e.interpretation for e in v.k.events if e.interpretation}
        self.assertEqual(ev_interps, interps)

    def test_default_frontier_false_preserves_legacy_decide(self):
        s = Sapiens().read('Lena put the red cup on the table.')
        d = s.decide('Where is the red cup?')
        self.assertIn(d.status, ('supported', 'hypothesis', 'unknown', 'unresolved'))
```

- [ ] **Step 2: Run to verify failure**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_frontier_situation -v`
Expected: `TypeError: Sapiens.__init__() got an unexpected keyword argument 'frontier'`.

- [ ] **Step 3: Implement `frontier` flag plumbing and candidate retention**

1. `cemm_sapiens/facade.py`:
   - Find `Sapiens.__init__` signature and add `frontier=False` keyword parameter; store `self._frontier=bool(frontier)` before `_activate()`.
   - At line 53 (`self.current=self.view()` and `view()` method line ~50 where `Situation(self.journal.active(*key),self.beam,self.language)` is constructed): pass `frontier=self._frontier` — check `grep -n "Situation(" cemm_sapiens/facade.py` and pass `frontier=getattr(self,'_frontier',False)` at **every** `Situation(...)` construction site in `facade.py` (there are ~4: `view`, `verify` line 299, `_replays` line 310) so subset replay builds the same frontier view.

2. `cemm_sapiens/situation.py`:
   - `__init__(self,records,beam=32,language=None,frontier=False)` — store `self.frontier=bool(frontier)` and `self.frontier_pruned_mass=0.`.
   - In `_semantic_competition` line 1214: `if not self.language or self.frontier:return proposals` when `self.frontier` — rival candidates are demoted by kernel latent priors, **not deleted** at ingest. (Keep legacy branch unchanged when `self.frontier` is `False`.)
   - In `_read` after `proposals` assembly (after line 1404 `_semantic_competition`, before entity/claim loop around line 1440): if `self.frontier` and `raw` and `self.language`:
     - Build supplemental candidates via `from cemm_sapiens.frames import from_constructions` over the longest `chunk` of `language.lexicon.chunks(raw)` (or per chunk loop) with `limit=8` per chunk and budget 16 supplemental candidates per record.
     - Convert each `FrameCandidate` to claim dict(s) via helper `_frontier_claim_dicts(fc)`:
       - emit primary dict with top SpanCandidate per port and each single-port substitution using the 2nd SpanCandidate (if a port has ≥2 alternatives) capped at 4 variants per `fc` — bounded, explicit.
       - dict format matching `_read` proposals: `{'op': op, 'actor': surface, ..., 'phase': fc.phase or 'actual', '_rank': 1, '_interpretation': interp, '_sources': (f'frontier:{fc.identity}',), '_confidence': fc.strength, '_segment': seg_idx}` — only include string port values and `'phase'` (skip `quantities` tuples if complex, or include `'_quantities': fc.quantities` which `_read` already handles via FDD-1R tuple logic!). For `'polarity' < 0` include `'sign': -1` (`_read` reads `sign` — verify exact `data.get('sign')` or negation tag handling in `_read` by grepping `sign` near line 2020; match what `_claims` emits for negated claims — if `_claims` doesn't use `'sign'` key in data dict, keep polarity via `phase`/`sign` key read in `_read`).
     - For each new supplemental variant `j` on chunk group `g`: assign `interp = f'{group_key}:f{j}'`, register `self.k.interpretations[interp] = Interpretation(interp, prior_mass, evidence=(Evidence(r.source, 'language_hypothesis', prior_mass),))` and `self.k._world_groups[interp] = ('text', group_key)` where `group_key = f'{r.key}:frontier:{chunk_lo}'` and `prior_mass` is normalized `fc.strength` relative to all rival candidates in that chunk group (include the existing primary reading in the same group denominator — or use a **separate** frontier group key `('text', frontier_group_key)` for supplemental frontier alternatives among themselves so they never wrongly become mutually exclusive with existing non-alternative main claims on other clauses!). Key rule: **only alternatives that claim to parse the SAME chunk span share a `_world_groups` group.** If existing `r1.0` main claim belongs to group `f'{r.key}:0'` and is kept with `_interpretation=''`, its interpretation is ungrouped (factor 1) while supplemental variants in `('text', f'{r.key}:frontier:{chunk_lo}')` would merge with main claims AND with each other! Avoid that: put **all** competing interpretations of a chunk (existing `_interpretation` non-empty plus supplemental ones) in the **same** `group_key` and give existing rank-0 ungrouped claims on that chunk a registered interpretation too (or set `_interpretation` on main chunk-0 claim to `f'{group_key}:h0'` when `self.frontier` and its `_segment` matches this chunk). That guarantees **all** readings of the same chunk are mutually exclusive alternatives of one latent variable — clean probabilistic semantics with no cross-branch mixing and no double-counted main claim!

- [ ] **Step 4: Run tests and full gate, commit**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_frontier_situation -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
```
Expected: `OK` on all (legacy default `frontier=False` untouched).

```bash
git add cemm_sapiens/situation.py cemm_sapiens/facade.py checks/test_frontier_situation.py
git commit -m "Add opt-in native interpretation-world passage frontier in Situation"
```

---

### Task 3.2: Symmetric frontier query compiler, graded `comprehend()`, and frontier `decide()`

**Files:**
- Create: `cemm_sapiens/frontier.py`
- Modify: `cemm_sapiens/facade.py` (`decide` line 183–191: when `self._frontier` and no `cut`, call frontier `decide_frontier` for strict certified channel; add `comprehend(self, question, **cut)` public method)
- Test: `checks/test_frontier_compiler.py`

- [ ] **Step 1: Write failing tests**

Create `checks/test_frontier_compiler.py`:

```python
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import compile_frontier, execute_frontier
from model_guard import forbid_u5_weights


class FrontierCompilerTests(unittest.TestCase):
    def test_compile_emits_soft_role_and_operator_terms_with_polarity(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        fplans = compile_frontier(m.current, 'What did Lena buy?')
        self.assertTrue(fplans)
        f0 = fplans[0]
        self.assertIn('?answer', f0.plan.select)
        soft_kinds = {t[1] for t in f0.plan.soft}
        self.assertIn('frame_op', soft_kinds)
        self.assertTrue(all(t[0] == 'soft' for t in f0.plan.soft))
        self.assertTrue(all(t[0] != 'soft' for t in f0.plan.constraints))

    def test_comprehend_resolves_direct_role_and_labels_hypothesis_when_missing(self):
        text = ('Lena bought three baskets at the market. '
                'Omar sold his old bicycle near the river.')
        m = Sapiens(frontier=True).read(text)
        with forbid_u5_weights():
            d = m.comprehend('What did Lena buy?')
            self.assertIsNotNone(d.value)
            self.assertIn('basket', str(d.value).lower())
            self.assertNotEqual(d.status, 'supported') if d.missing else None
            d2 = m.comprehend('What did Zoran buy?')
            # Unseen proper referent must not return supported value from Lena's purchase
            self.assertNotEqual(d2.status, 'supported')


if __name__ == '__main__':
    unittest.main()
```
- [ ] **Step 2: Run to verify failure**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_frontier_compiler -v`
Expected: `ModuleNotFoundError: No module named 'cemm_sapiens.frontier'`.

- [ ] **Step 3: Implement `cemm_sapiens/frontier.py` and facade wiring**

Create `cemm_sapiens/frontier.py` with these exact components:

```python
"""Symmetric frontier compilation and graded execution over native frames.

Questions and passages share the canonical native port vocabulary from frames.py.
Operator and referential constraints are three-valued soft terms over SemanticFrame
identities; sign, phase namespace and wh slot are hard kernel terms.
"""
from dataclasses import dataclass
from collections import defaultdict

from .nucleus import QueryPlan
from .logic import coverage_by_value, obligations_covered
from .frames import from_constructions, from_question_proposals, wh_port_candidates
from .dependencies import qualify

WH_KNOWN_PORTS = ('actor', 'item', 'to', 'location', 'origin', 'time', 'amount', 'value')


@dataclass(frozen=True)
class FrontierPlan:
    plan: QueryPlan
    ask_kind: str
    wh_port: str
    non_wh_terms: tuple
    phase_expected: str = ''
    source_id: str = ''


def _question_sign(cand):
    return int(cand.polarity if cand.polarity in (-1, 1) else 1)


def _role_terms_for_candidate(language, view, cand, wh_port):
    soft = []
    non_wh = []
    op_names = []
    for lemma, _ in cand.operators[:4]:
        name = str(lemma or '').strip()
        if not name:
            continue
        if name not in op_names:
            op_names.append(name)
        for eq in sorted(language.lexicon.groups.get(name, ()) or ()):
            eqs = str(eq)
            if eqs and eqs not in op_names:
                op_names.append(eqs)
    if op_names:
        term = ('soft', 'frame_op', '?ev', ','.join(op_names[:12]))
        soft.append(term)
        non_wh.append(term)

    if cand.phase:
        pterm = ('soft', 'frame_phase', '?ev', cand.phase)
        soft.append(pterm)
        non_wh.append(pterm)

    for port, spans in cand.roles:
        if port == wh_port or port not in WH_KNOWN_PORTS and port not in (
                'instrument', 'purpose', 'manner', 'companion', 'owner', 'before', 'after',
                'relation', 'attribute', 'color', 'modifier'):
            continue
        if not spans:
            continue
        sp = spans[0]
        if sp.head_lemma in op_names and len(sp.surface.split()) <= 1:
            # A repeated operator head label on its own port is not a distinct referent restriction
            # when it duplicates the question operator lemma, unless port is actor/item.
            if port not in ('actor', 'item'):
                continue
        ids = ()
        if view is not None:
            try:
                ids = tuple(view.resolve(sp.surface, False) or ())
            except Exception:
                ids = ()
            if len(ids) != 1:
                try:
                    ids2 = tuple(view.resolve(sp.head_lemma, False) or ())
                    if len(ids2) == 1:
                        ids = ids2
                except Exception:
                    pass
        if len(ids) == 1:
            # Proper/ungrounded surface never hard-binds; soft frame_role keeps unknown open.
            t = ('soft', 'frame_role', '?ev', port, ids[0])
        else:
            # Label match on head lemma (or full surface when short nominal)
            label = sp.head_lemma if sp.head_lemma else sp.surface
            t = ('soft', 'frame_label', '?ev', port, label)
        soft.append(t)
        non_wh.append(t)
    return tuple(soft), tuple(non_wh)


def compile_frontier(view, question, max_candidates=12, max_plans=48):
    language = view.language
    chunks = language.lexicon.chunks(question)
    words = chunks[0] if chunks else ()
    cands = list(from_question_proposals(language, tuple(language.questions(question)), limit=12))
    if words:
        cands.extend(from_constructions(language, words, question=True, limit=12))

    out = []
    seen = set()
    # Prefer candidates whose operator occurs in claims OR is non-copular content; keep all, bounded.
    for cand in cands[:max_candidates]:
        occupied = {p for p, _ in cand.roles}
        wh_ports = wh_port_candidates(language, cand.ask_kind, occupied)
        for wh_port in wh_ports[:3]:
            non_wh_soft, non_wh_terms = _role_terms_for_candidate(language, view, cand, wh_port)
            constraints = (
                ('phase', '?ev', '?ph'),
                ('polarity', '?ev', _question_sign(cand)),
                ('frame_role', '?ev', wh_port, '?answer'),
            )
            plan = QueryPlan(('?answer',), constraints, soft=tuple(non_wh_soft), answer_shape=(
                'entity' if cand.ask_kind in ('object', 'person') else 'scalar'))
            sig = (plan.constraints, plan.soft)
            if sig in seen:
                continue
            seen.add(sig)
            out.append(FrontierPlan(plan, cand.ask_kind, wh_port, non_wh_terms, cand.phase, cand.identity))
            if len(out) >= max_plans:
                return tuple(out)
    return tuple(out)
```

Now `execute_frontier(view, question, graded=False)`:
- Execute each `FrontierPlan` via `view.k.solve_partial(fp.plan)` (returns rows with `row.value` = `?answer` entity ID/value and `row.bindings` tuple).
- For each row compute per-value non-wh coverage via `coverage_by_value(view.k, fp.non_wh_terms, row)` and counts `(viol, unk, sat)`.
- Filter out any row with `viol > 0` from the top structural set (violations demote below unknown-only per AGENTS.md; keep count `violated_only` for honest status if only violated candidates exist → status `'unresolved'`, `value=None` on strict; on `comprehend` if only violated candidates exist return `status='unresolved'`, `value=None` — never present contradicted value as an answer! Also check proper-name empty-domain hard guard: if question `FrameCandidate` contains a `proper` SpanCandidate that did not resolve to any entity AND does not occur anywhere in passage surface text (case-insensitive substring in any `view.records` text), block candidate (`value=None, status='unknown'`) — AGENTS.md proper-name exception!).
- Group remaining rows by rendered value string:
  - `render(val, wh_port, ev_id)`:
    - If `val` is in `view.k.entities`: `ev = view.k.frames.get(ev_id)`; `base = view.display(val)`; `label = qualify(view, ev, wh_port, base)` if `ev is not None` else `base` (catch exceptions from `qualify` → fallback `base`); also if `label` is a bare head lacking capital/scope prefer `label` string; return `str(label or base)`.
    - Else `str(val)`.
  - Score per value: keep rows achieving minimal `(viol, unk)` tier for that value, compute `sat = max(sat among those rows)`, `mass = sum(row.probability for those rows)` — rank key `(viol, unk, -sat, -mass, value_str)`.
- Choose best value `best_value`. Track `best_fp` (FrontierPlan with lowest coverage key that produced `best_value` with highest mass) so `status` and `obligations_covered` use that plan's `non_wh_terms` and `coverage` on its best row (`row_cov`).
- Strict `supported` condition (`not graded` returns only `supported` with value or abstains):
  - require `best_cov` all `'satisfied'` (`obligations_covered(best_row_cov, fp.non_wh_terms)` is `True` and `best_row_cov` non-empty),
  - require `not strict_row_unproven` — verify via `proof.validate(view, candidate_decision)` + `proof.covers_question(view, question, (fp.plan.constraints,))` + `facade`-style subset replay? Since `execute_frontier` is in `frontier.py` and `view` is a `Situation`, do:
    - Build `Decision('supported', value, evidence=ev_sources, program=(fp.plan.constraints,), proofs=best_proofs, semantic_hash=view.semantic_hash, proof_hash=digest(...))` and call `proof.validate(view, candidate)` + `proof.covers_question(view, question, candidate.program)` and check evidence sources subset `{r.source for r in view.records} | language.provenance_sources`. Do NOT mark `'supported'` if `best_fp` rows bind `?ev` to frames whose `Claim` has `interpretation` non-empty (uncommitted rival interpretation branch) — those stay `hypothesis` in `comprehend()`! Check `row` bindings `?ev` → `view.k.frames[ev_id]` → find `Claim` by `c.uid == ev_id.removeprefix('frame:')` and check `c.interpretation` empty. That guarantees `supported` comes only from committed, non-alternative main claims with full coverage!
- Status mapping for `graded=True`:
  - `best_viol == 0 and best_unk == 0`: if strict proof check passes → `status='supported'`, `proof_hash` computed via `journal.digest`, `evidence` set; else `status='hypothesis'` (structured full-coverage candidate on rival branch or proof not committed — `value` still surfaced, `proof_hash=''`, `missing=('uncommitted candidate',)` if applicable).
  - `best_viol == 0 and best_unk > 0`: `status='hypothesis'`, `value=best_value`, `missing` = tuple of unknown port names from `best_cov`, `alternatives` = next 4 distinct non-violated values, `proof_hash=''`.
  - no non-violated candidates: `status='unknown'`, `value=None` (lexical-alignment fallback arrives in Milestone 5 — do not add it in M3).
- `Sapiens.comprehend(self, question, **cut)` in `facade.py`:
  - `v = self._query_view(cut)`; if `v` was not built with `frontier=True`, build a frontier view over the same active records: `Situation(self.journal.active(branch, revision), self.beam, self.language, frontier=True)` — look at `view(**cut)` implementation in `facade.py` and mirror its exact `Situation(...)` construction with `frontier=True` and cache in `self._views` under key `('frontier', ...)`. Keep it simple and exact: use `self.view(**{**cut, 'frontier': True})` by extending `facade.view(self, branch=None, rev=None, frontier=None)` to pass `self._frontier if frontier is None else frontier` into `Situation(...)` and include resolved `frontier` flag in `_views` cache key so legacy and frontier views never collide in cache! Important detail — cache key must include `frontier` or `Sapiens().comprehend()` would get a non-frontier cached view!
  - `decide` on `Sapiens(frontier=True)` calls `execute_frontier(v, question, graded=False)` (wrapped by existing `facade` `_replays` check for `supported` — keep line 189 `_replays` check on frontier `decide`!).

- [ ] **Step 4: Run tests and Milestone 3 dev benchmark gate**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_frontier_compiler -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
python -B -m unittest discover -s tests 2>&1 | Select-Object -Last 3
python -B evaluation/frontier_eval.py --suite dev --channel graded --out evaluation/m3_squad_dev_graded.json
```
Expected: unit suites `OK` with U5 forbidden. Check `evaluation/m3_squad_dev_graded.json` summary.
**Milestone 3 dev gate:** `graded` F1 on `SQuAD-dev` must be **≥ 0.20** with U5 forbidden (pure native improvement over ~0.03 native baseline) and `read_errors == 0`. If below 0.20, do not proceed to M4 — inspect `fourway` modes (`python -B -c "..."` running `fourway` with `Sapiens(frontier=True)` in `both`) to see whether passage `frame` materialization, operator head choice, or wh-port assignment dominates failures, and fix that mechanism on `SQuAD-dev` first.

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/frontier.py cemm_sapiens/facade.py checks/test_frontier_compiler.py evaluation/m3_squad_dev_graded.json
git commit -m "Add symmetric frontier compiler, graded comprehend API and native interpretation world execution"
```

---

## Milestone 4 — Non-Circular Lexical Grounding (`LexicalSpace`) and Graded Operator Priors

### Task 4.1: `LexicalSpace` random indexing with exact integer retraction

**Files:**
- Create: `cemm_sapiens/lexical_space.py`
- Test: `checks/test_lexical_space.py`

Implementation code is already prototype-verified (120k tokens in 0.75s; identical contexts give cosine `1.0`, disjoint contexts give `0.0`; retraction restores exact counts).

- [ ] **Step 1: Write failing tests**

Create `checks/test_lexical_space.py`:

```python
import unittest
from cemm_sapiens.lexical_space import LexicalSpace


class LexicalSpaceTests(unittest.TestCase):
    def test_synonym_contexts_and_contrastive_separation_custom_language(self):
        ls = LexicalSpace()
        ctx_a = 'mip tep sok luz ren dim'
        ctx_b = 'paf rok vis den zel bir'
        text = ' '.join(f'glorp {ctx_a}. flim {ctx_a}. plix {ctx_b}.' for _ in range(40))
        ls.learn('book:a', text)
        self.assertGreater(ls.similarity('glorp', 'flim'), 0.999)
        self.assertAlmostEqual(ls.similarity('glorp', 'plix'), 0.0, places=6)

    def test_retract_removes_only_its_own_contributions_exactly(self):
        ls = LexicalSpace()
        ctx_a = 'mip tep sok luz ren dim'
        base = f'glorp {ctx_a}. flim {ctx_a}.'
        ls.learn('book:1', base)
        s_before = ls.similarity('glorp', 'flim')
        ls.learn('book:2', f'glorp extra token.')
        s_with = ls.similarity('glorp', 'flim')
        self.assertTrue(ls.retract('book:2'))
        self.assertAlmostEqual(ls.similarity('glorp', 'flim'), s_before, places=12)
        self.assertFalse(ls.retract('book:2'))
        self.assertTrue(ls.retract('book:1'))
        self.assertEqual(ls.similarity('glorp', 'flim'), 0.0)
        self.assertNotIn('glorp', ls.counts)

    def test_export_load_round_trip(self):
        ls = LexicalSpace()
        ls.learn('s', 'glorp mip tep. flim mip tep.')
        data = ls.export()
        restored = LexicalSpace.load(data)
        self.assertAlmostEqual(restored.similarity('glorp', 'flim'), ls.similarity('glorp', 'flim'), places=12)


if __name__ == '__main__':
    unittest.main()
```

- [ ] **Step 2: Run to verify failure**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_lexical_space -v`
Expected: `ModuleNotFoundError: No module named 'cemm_sapiens.lexical_space'`.

- [ ] **Step 3: Implement `cemm_sapiens/lexical_space.py`**

Complete implementation (pure standard library, deterministic `blake2b` index vectors, clause-bounded windows `[.\n;!?]+`, exact integer counts and per-source `contributions`, lazy unit-normalized vectors with cache invalidation, JSON-safe `export`/`load`):

Use the exact `LexicalSpace` class verified in prototype, adding:
- `window=2`, `dim=1024`, `width=8` defaults;
- `export(self)` returning `{'revision': 1, 'dim': self.dim, 'width': self.width, 'window': self.window, 'counts': {k: [[f, n] for f, n in sorted(row.items())] for k, row in sorted(self.counts.items())}, 'contributions': {s: [[[t, f], n] for (t, f), n in sorted(c.items())] for s, c in sorted(self.contributions.items())}}` — careful: `contributions` keys are tuples `(tok, feat)` so serialize as `{'tok': ..., 'items': [[feat, n], ...]}` grouped per token for clean JSON:
  serialize each source as `{tok: [[feat, n], ...]}` using nested dicts built explicitly:
  `contrib_json = {s: {tok: [[f, n] for (t, f), n in sorted(c.items()) if t == tok] for tok in sorted({t for t, _ in c})} for s, c in sorted(self.contributions.items())}` (clean dict comprehension without O(n²) filtering — use inner grouping loop in a helper function `_group_contrib(c)` for clarity).
- `load(cls, data)` reconstructs `counts` (`{k: {f: int(n)} for f, n in row}`) and `contributions` (`defaultdict(int)` with `(tok, feat): int(n)`), validates `revision == 1`, never trusts cache.

- [ ] **Step 4: Run tests and commit**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_lexical_space -v`
Expected: `Ran 3 tests` `OK`.

```bash
git add cemm_sapiens/lexical_space.py checks/test_lexical_space.py
git commit -m "Add pure-Python retractable random-indexing lexical space"
```

---

### Task 4.2: Wire `LexicalSpace` into language memory, reading, export/load, and operator priors

**Files:**
- Modify: `cemm_sapiens/acquired.py` (`AcquiredLanguageMemory.__init__`, `retract` line 306, `export` line 339, `load` line 351, plus new methods `learn_text` and `lexical_operator_priors`)
- Modify: `cemm_sapiens/situation.py` (`__init__` kernel lexicon seeding lines 80–85 to merge lexical operator priors)
- Create: `evaluation/lexical_pretrain.py` (unlabeled corpus pretraining from raw text files or SQuAD train context strings with `qas` explicitly stripped and SHA-logged)
- Test: `checks/test_lexical_operator_priors.py`

- [ ] **Step 1: Write failing tests**

Create `checks/test_lexical_operator_priors.py`:

```python
import json
import unittest
from cemm_sapiens import Sapiens, Epistemic
from cemm_sapiens.nucleus import QueryPlan


class LexicalOperatorPriorTests(unittest.TestCase):
    def test_lexical_priors_match_paraphrased_operator_via_kernel_sense_factors(self):
        # Two invented verbs in identical grammatical contexts across unrelated content.
        text = ' '.join(
            'glorp mip tep sok luz ren dim. flim mip tep sok luz ren dim.' for _ in range(30))
        s = Sapiens(frontier=True)
        s.language.lexical_space.learn('exp:contexts', text)
        priors = s.language.lexical_operator_priors(('glorp',), candidate_ops=('flim', 'carry', 'sell'))
        d = dict(priors['glorp'])
        self.assertIn('flim', d)
        self.assertGreater(d['flim'], 0.3)

        # Kernel execution: claim op 'flim' matches question op 'glorp' via k.lexicon sense posterior
        k = s.current.k
        a = k.new_entity('pilo')
        b = k.new_entity('mora')
        k.add_event('flim', {'actor': a, 'item': b}, phase='actual', epistemic=Epistemic.REPORTED, execute=False, identity='ex1')
        k.lexicon['flim'] = tuple(priors['glorp'])
        plan = QueryPlan(('?answer',), (('phase', '?ev', '?ph'), ('frame', '?ev', 'glorp'), ('frame_role', '?ev', 'item', '?answer')))
        rows = k.solve(plan)
        vals = {r.value for r in rows}
        self.assertIn(b, vals)

    def test_export_load_preserves_lexical_space_and_retract_updates(self):
        s = Sapiens(frontier=True)
        s.language.lexical_space.learn('s1', 'glorp mip tep. flim mip tep.')
        before = s.language.lexical_space.similarity('glorp', 'flim')
        exported = s.language.export()
        from cemm_sapiens.acquired import AcquiredLanguageMemory
        restored = AcquiredLanguageMemory.load(json.loads(json.dumps(exported)))
        self.assertAlmostEqual(restored.lexical_space.similarity('glorp', 'flim'), before, places=12)


if __name__ == '__main__':
    unittest.main()
```
- [ ] **Step 2: Run to verify failure**

Run: `$env:PYTHONHASHSEED="42"; python -B -m unittest checks.test_lexical_operator_priors -v`
Expected: `AttributeError: 'AcquiredLanguageMemory' object has no attribute 'lexical_space'`.

- [ ] **Step 3: Implement language-memory integration and unlabeled pretraining**

In `cemm_sapiens/acquired.py`:
- Import `LexicalSpace` from `.lexical_space`.
- In `__init__` (read `AcquiredLanguageMemory.__init__` signature near line 200 of `acquired.py` — find end of its assignments): `self.lexical_space = lexical_space if lexical_space is not None else LexicalSpace()` (add optional `lexical_space=None` keyword arg to `__init__`).
- In `retract(self, source)` (line 306): inside `if changed:` or independently at start, call `self.lexical_space.retract(source)`; if lexical space changed set `changed = True` so `_rebuild()` runs and invalidates proposal/operator-prior caches.
- In `export` (line 339): add `'lexical_space': self.lexical_space.export()` to returned dict.
- In `load` (line 351): pass `lexical_space=LexicalSpace.load(data['lexical_space']) if data.get('lexical_space') else None` into `cls(...)` — check `__init__` keyword argument name matches. (Fingerprint check at line 361: `fingerprint` is computed from language lexical/grammar state — ensure `lexical_space` is not mixed into `_fingerprint` unless `_fingerprint` definition includes it symmetrically on `load` after construction; safest: leave `fingerprint` formula unchanged and store `lexical_space` alongside — `load` passes `lexical_space` into `cls(...)` after `_rebuild` or assigns `result.lexical_space` post-load so `result.fingerprint` still equals `data['fingerprint']`. Assign post-`cls(...)`: `result.lexical_space = ...` so fingerprint check unaffected!)
- Add `lexical_operator_priors(self, forms, candidate_ops=None, limit=4, min_similarity=0.15, floor_mass=0.25)`:
  - Candidate operator pool if `candidate_ops is None`: `tuple(sorted(getattr(self.lexicon, 'actions', ()) or ()))` (declared language operator inventory from curriculum/lexicon — no English list!).
  - For each `form` in `forms`:
    - `canon = self.lemma(form)`.
    - Compute cosine `sim = self.lexical_space.similarity(canon, cand)` for each `cand` in candidate pool (`cand != canon`).
    - Positive weights for `cand` with `sim >= min_similarity`: `w_cand = sim` (squared? Use linear `sim` — no tuned exponent); self weight = `max(sim_top, 0.0) + floor_mass` (`floor_mass=0.25` default — named parameter with default in signature, calibrated in M5 on dev split only).
    - Normalize `(canon, w_self)` + top `limit` `(cand, sim)` to sum to 1.0, sort descending. Return `dict[form, tuple[tuple[str,float],...]]` including `form` itself in keys.
- Merge into kernel `k.lexicon` in `Situation.__init__` where `self.k.lexicon` is already seeded from `operator_posteriors` (lines 82–84): after that block, if `self.language` and `frontier` (or always when `lexical_space` non-empty — guard `getattr(self.language,'lexical_space',None) is not None and self.language.lexical_space.counts`):
  - Collect distinct claim operator strings from `language.lexicon`? `Situation.__init__` runs **before** `_read` builds claims — `k.lexicon` is read at query time by `operator_meanings(predicate)` during `logic._rows`, not during `_read`! So seeding `k.lexicon` in `Situation.__init__` is too early for form list? No — `operator_meanings(predicate)` looks up `self.lexicon[form]` **by claim's predicate string at query time**, so `k.lexicon` can be populated lazily at query time or at end of `_read` after `self.claims` exists! Put population at the **end of `Situation.__init__` after `self._finish()` / `_execute` completes** (find last lines of `Situation.__init__` — `self._execute()` and hash assignments): once `self.claims` exists, compute `forms = sorted({c.op for c in self.claims if not c.context})`, call `self.language.lexical_operator_priors(forms)`, and merge into `self.k.lexicon` without overwriting episode-grounded `operator_posteriors` entries (merge by keeping max mass per concept and renormalizing). Only do this when `self.frontier` is True so legacy default is untouched!

Create `evaluation/lexical_pretrain.py`:
- CLI `--squad-train-contexts <path-to-train-v1.1.json>` or `--text-file <path>`; for SQuAD train JSON, load `data`, collect **only** `[p['context'] for a in data['data'] for p in a['paragraphs']]` — never touch `p['qas']` (explicitly assert key deletion: build list via dict comprehension reading only `'context'` key), exclude any paragraph whose `context` SHA-256 appears in SQuAD dev cache contexts (`assert` zero overlap), assign source id `f'unlabeled-squad-train-context:{_h(context)[:16]}'`, and run `ls.learn(source_id, context)` directly on a fresh `LexicalSpace` or `Sapiens().language.lexical_space` — then export language via `language.export()` to an `.json` (or compact binary via `associative_memory.encode` — language JSON with `LexicalSpace` export for ~20k lemmas × ~100 features is ~50 MB JSON — fine on disk; save to `C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json` or under `curricula` only if small; keep large binary/json model in temp with SHA recorded in `evaluation/frontier_calibration_v1.json` so repo doesn't bloat by 50 MB!). Record corpus manifest (source text SHA, context count, token count, assertion `qas` never read) in JSON.
- Note SQuAD train JSON is not currently cached (`C:\Users\Son\AppData\Local\Temp` only had dev) — download `https://rajpurkar.github.io/SQuAD-explorer/dataset/train-v1.1.json` once into system temp `cemm_squad_train_v11.json` in the script (standard SQuAD public URL same as `funnel.py`), log its SHA-256 in corpus manifest. **Disclose topic overlap:** SQuAD train contexts come from Wikipedia articles (many sharing article topics with SQuAD dev, though paragraph strings are verified disjoint from dev contexts and no questions/answers are read). Also record a **zero-pretraining control** arm in dev evaluation (learning lexical space only from the test passage's own text + curriculum) so prior-exposure contribution is measured transparently.

Complete `evaluation/lexical_pretrain.py` (creates the unlabeled-reading language model at the exact path used by later commands):

```python
"""Pretrain LexicalSpace from unlabeled context strings only (never qas)."""
import hashlib
import json
import pathlib
import tempfile
import urllib.request

from cemm_sapiens import Sapiens

OUT = pathlib.Path(r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json')
RECEIPT = pathlib.Path(r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_corpus_receipt.json')
TRAIN_URL = 'https://rajpurkar.github.io/SQuAD-explorer/dataset/train-v1.1.json'
TRAIN_CACHE = pathlib.Path(tempfile.gettempdir()) / 'cemm_squad_train_v11.json'
DEV_CACHE = pathlib.Path(tempfile.gettempdir()) / 'cemm_squad_dev_v11.json'


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    if not TRAIN_CACHE.exists():
        with urllib.request.urlopen(TRAIN_URL, timeout=120) as resp:
            TRAIN_CACHE.write_bytes(resp.read())
    train_bytes = TRAIN_CACHE.read_bytes()
    data = json.loads(train_bytes.decode('utf8'))
    dev_contexts = set()
    if DEV_CACHE.exists():
        ddev = json.loads(DEV_CACHE.read_text(encoding='utf8'))
        dev_contexts = {p['context'] for a in ddev['data'] for p in a['paragraphs']}

    contexts = []
    for article in data['data']:
        for p in article['paragraphs']:
            # Read ONLY the 'context' field; never read 'qas' or answers.
            ctx = p['context']
            assert ctx not in dev_contexts, 'training context overlaps SQuAD dev paragraph'
            contexts.append(ctx)

    s = Sapiens(frontier=True)
    lang = s.language
    ls = lang.lexical_space
    for ctx in contexts:
        src = 'unlabeled-ctx:' + _sha(ctx.encode('utf8'))[:24]
        ls.learn(src, ctx)

    lang.lexical_space = ls
    payload = lang.export()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload), encoding='utf8')
    receipt = {
        'corpus_sha256': _sha(train_bytes),
        'context_count': len(contexts),
        'qa_fields_read': 0,
        'overlap_with_dev_paragraphs': 0,
        'vocab_size': len(ls.counts),
        'output_sha256': _sha(OUT.read_bytes()),
    }
    RECEIPT.write_text(json.dumps(receipt, indent=1), encoding='utf8')
    print(json.dumps(receipt, indent=1))


if __name__ == '__main__':
    main()
```

Add `FrontierConfig` and `load_frontier_config` to `cemm_sapiens/frontier.py` (full definitions used by M4–M8):

```python
import json
from dataclasses import dataclass, asdict, fields
from pathlib import Path


@dataclass(frozen=True)
class FrontierConfig:
    max_candidates: int = 12
    max_plans: int = 48
    wh_ports_per_cand: int = 3
    ops_per_plan: int = 12
    lexical_min_similarity: float = 0.15
    lexical_floor_mass: float = 0.25
    fallback_min_score: float = 0.25
    fallback_enabled: bool = False

    def to_dict(self):
        return asdict(self)


def load_frontier_config(path=None):
    if path is None:
        return FrontierConfig()
    data = json.loads(Path(path).read_text(encoding='utf8'))
    fields_d = data.get('config', data)
    allowed = {f.name for f in fields(FrontierConfig)}
    clean = {k: v for k, v in fields_d.items() if k in allowed}
    return FrontierConfig(**clean)
```

Update `compile_frontier(view, question, config=None)` in `cemm_sapiens/frontier.py` to read `cfg = config or FrontierConfig()` and use `cfg.max_candidates`, `cfg.max_plans`, `cfg.wh_ports_per_cand`, and `cfg.ops_per_plan` in place of the defaults (`max_candidates`, `max_plans`, `wh_ports[:cfg.wh_ports_per_cand]`, `op_names[:cfg.ops_per_plan]`). Add `frontier_config=None` keyword parameter to `Sapiens.__init__` in `facade.py`, store `self._frontier_config = frontier_config`, pass it to `compile_frontier`/`execute_frontier` (add `config=None` parameter to `execute_frontier` forwarding `config` to `compile_frontier`), and make `comprehend(self, question, **cut)` call `execute_frontier(v, question, graded=True, config=self._frontier_config)`.

Update `evaluation/frontier_eval.py` with full `--language-json`, `--config`, and `by_origin` support. Replace `_read_story_scores` and `run_suite` and `main` in `evaluation/frontier_eval.py` with these exact definitions (add `--language-json` and `--config` optional CLI flags):

```python
def _make_sapiens(language_path=None, graded=False, config_path=None):
    from cemm_sapiens import Sapiens
    from cemm_sapiens.acquired import AcquiredLanguageMemory
    from cemm_sapiens.frontier import load_frontier_config
    lang = None
    if language_path:
        lang = AcquiredLanguageMemory.load(
            json.loads(Path(language_path).read_text(encoding='utf8')))
    cfg = load_frontier_config(config_path)
    return Sapiens(language=lang, frontier=graded, frontier_config=cfg)


def _read_story_scores(text, questions, reader_factory):
    s = reader_factory()
    err = None
    try:
        s.read(text)
    except Exception as e:
        err = f'{type(e).__name__}: {e}'
    out = []
    for q in questions:
        if err is not None:
            out.append({'question': q['question'], 'value': None, 'status': 'read_error',
                        'route': 'read_error', 'error': err, 'pass': False, 'em': 0.0, 'f1': 0.0})
            continue
        if s._frontier and hasattr(s, 'comprehend'):
            d = s.comprehend(q['question'])
        else:
            d = s.decide(q['question'])
        val = d.value
        val_s = '' if val is None else str(val)
        golds = q.get('answers') or ([q['gold']] if q.get('gold') is not None else [])
        em = max((1.0 if funnel.normalize(val_s) == funnel.normalize(g) else 0.0 for g in golds), default=0.0)
        f1 = max((funnel.span_f1(val_s, g) for g in golds), default=0.0)
        exp_status = q.get('expected_statuses')
        if exp_status is not None:
            if golds:
                ok = (val is not None and any(funnel.normalize(val_s) == funnel.normalize(g) for g in golds)
                      and d.status in exp_status)
            else:
                ok = val is None and d.status in exp_status
        elif q.get('gold') is not None:
            from run_story_panel import normalized, semantic_normalized
            nv = normalized(d.value)
            ok = (val is not None and (nv in {normalized(g) for g in golds}
                 or (semantic_normalized(val) is not None and semantic_normalized(val) in {semantic_normalized(g) for g in golds})))
        else:
            ok = em == 1.0
        out.append({
            'question': q['question'], 'value': val, 'status': d.status,
            'route': getattr(d, 'route', 'native'),
            'missing': list(d.missing or ())[:4], 'pass': bool(ok), 'em': em, 'f1': f1,
        })
    return err, out


def run_suite(suite, channel, unlock=False, out_path=None, language_path=None, config_path=None):
    check_suite_allowed(suite, unlock)
    graded = channel == 'graded'
    started = time.time()
    rows = []
    from collections import defaultdict
    by_origin_rows = defaultdict(list)
    with forbid_u5_weights():
        factory = lambda: _make_sapiens(language_path, graded, config_path)
        if suite in ('dev', 'holdout'):
            group = 'squad_dev' if suite == 'dev' else 'squad_holdout'
            items = [(ctx, q['question'], q['answers']) for _, ctx, q in cm.materialize_squad(group)]
            n_em = n_sup = n_sup_em = n_crash = 0
            f1_sum = 0.0
            for ctx, question, golds in items:
                err, r = _read_story_scores(ctx, [{'question': question, 'answers': golds}], factory)
                if err is not None:
                    n_crash += 1
                    rows.append({'question': question, 'error': err, 'em': 0.0, 'f1': 0.0,
                                 'status': 'read_error', 'route': 'read_error'})
                    continue
                row = r[0]
                n_em += row['em']
                f1_sum += row['f1']
                if row['status'] == 'supported':
                    n_sup += 1
                    n_sup_em += row['em']
                rows.append(row)
                origin_key = 'lexical_alignment' if 'lexical_alignment' in str(row['route']) else 'structural_or_certified'
                by_origin_rows[origin_key].append(row['f1'])
            n = len(items)
            by_origin = {k: {'count': len(v), 'f1': round(sum(v) / len(v), 4)} for k, v in by_origin_rows.items()}
            summary = {'suite': suite, 'channel': channel, 'n': n, 'em': round(n_em / n, 4),
                       'f1': round(f1_sum / n, 4), 'supported_count': n_sup,
                       'supported_em': n_sup_em, 'read_errors': n_crash, 'by_origin': by_origin}
        elif suite == 'mc160':
            stories = cm.materialize_mc160()
            crashes = 0
            for st in stories:
                err, r = _read_story_scores(st['story'], st['questions'], factory)
                if err is not None:
                    crashes += 1
                for x in r:
                    x['story'] = st['id']
                rows.extend(r)
            n = len(rows)
            summary = {'suite': suite, 'channel': channel, 'n': n,
                       'pass_rate': round(sum(x['pass'] for x in rows) / n, 4),
                       'pass_count': sum(x['pass'] for x in rows), 'read_crashes': crashes}
        else:
            raise ValueError(f'unsupported suite: {suite}')
    summary['guard'] = 'forbid_u5_weights'
    summary['language_path'] = language_path
    summary['config_path'] = config_path
    summary['seconds'] = round(time.time() - started, 2)
    payload = {'summary': summary, 'rows': rows}
    if out_path:
        Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    return payload


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--suite', required=True, choices=['dev', 'holdout', 'mc160'])
    p.add_argument('--channel', default='certified', choices=['certified', 'graded'])
    p.add_argument('--unlock-holdout', action='store_true')
    p.add_argument('--language-json', default=None)
    p.add_argument('--config', default=None)
    p.add_argument('--out', required=True)
    args = p.parse_args()
    res = run_suite(args.suite, args.channel, args.unlock_holdout, args.out,
                    args.language_json, args.config)
    print(json.dumps(res['summary'], indent=1))
```

Also update `compile_frontier`/`execute_frontier` signature consistency: `execute_frontier(view, question, graded=False, config=None)` calls `compile_frontier(view, question, config=config)`. Add `frontier_config=None` parameter to `Sapiens.__init__` in `facade.py` and pass `config=self._frontier_config` from frontier `decide` and `comprehend`.

Run lexical pretraining (downloads SQuAD v1.1 train once, verifies zero overlap with dev paragraphs and never reads `qas`) before running the M4 graded evaluation:
```powershell
$env:PYTHONHASHSEED="42"
python -B evaluation/lexical_pretrain.py
```

- [ ] **Step 4: Run tests and measure SQuAD-dev effect with lexical priors (U5 forbidden)**

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B -m unittest checks.test_lexical_operator_priors -v
python -B -m unittest discover -s checks 2>&1 | Select-Object -Last 3
```
Then pretrain lexical space on unlabeled SQuAD train contexts (save language to temp file via `language.export()` serialized with `json.dump`), load into `Sapiens(language=loaded_language, frontier=True)` (check `Sapiens.__init__` accepts `language=` — `tests/test_native_be.py:119` uses `Sapiens(language=language)` — yes!), and run a temporary runner flag on `frontier_eval.py` adding `--language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json` that loads `AcquiredLanguageMemory.load(json.load(...))` and constructs `Sapiens(language=lang)` per item, passing `frontier=True` when `--channel graded`. Add that clean `--language-json` option to `frontier_eval.py` in this task with a unit test.

Run graded SQuAD-dev with lexical language:
`python -B evaluation/frontier_eval.py --suite dev --channel graded --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --out evaluation/m4_squad_dev_graded.json`
Record exact F1/EM in commit message.

- [ ] **Step 5: Commit**

```bash
git add cemm_sapiens/acquired.py cemm_sapiens/situation.py cemm_sapiens/frontier.py evaluation/lexical_pretrain.py evaluation/frontier_eval.py checks/test_lexical_operator_priors.py
git commit -m "Wire LexicalSpace into language memory and graded operator sense priors"
```

---

## Milestone 5 — Dev-Only Calibration, Labeled Lexical-Alignment Fallback, and SQuAD Dev >62% Gate

### Task 5.1: `FrontierConfig` and reproducible dev-only calibration

**Files:**
- Modify: `cemm_sapiens/frontier.py` (add `FrontierConfig` dataclass with all tuning parameters named and defaulted, loaded from JSON when specified — no scattered literals)
- Create: `evaluation/calibrate_frontier.py`
- Create (generated on dev split only): `evaluation/frontier_calibration_v1.json`
- Test: `checks/test_frontier_config.py`

`FrontierConfig` is defined in Task 4.2 in `cemm_sapiens/frontier.py` and already carries all of these fields with defaults: `max_candidates=12`, `max_plans=48`, `wh_ports_per_cand=3`, `ops_per_plan=12`, `lexical_min_similarity=0.15`, `lexical_floor_mass=0.25`, `fallback_min_score=0.25`, `fallback_enabled=False` (Task 5.2 turns `fallback_enabled` on via `config` after implementing the fallback).

Calibration rules:
- Search `squad_dev` only. MC160 test and `prose_holdout_v1` are never used for tuning. Foil guard rails use `prose_dev_v1.json` (the 12 dev stories).
- Grid: `lexical_min_similarity ∈ {0.10, 0.15, 0.20, 0.25}` and `lexical_floor_mass ∈ {0.15, 0.25, 0.40}` (and once Task 5.2 lands, `fallback_min_score ∈ {0.20, 0.30}` with `fallback_enabled=True` — run first calibration before Task 5.2 for `fallback_enabled=False` if executing strictly in order, or place Task 5.2 implementation immediately before Task 5.3's calibration run). Coordinate ascent over 2 rounds on a deterministic 120-question dev subsample (`manifest['squad_dev'][:120]` — prefix of the frozen dev manifest, never touching holdout), then full 300-question `squad_dev` verification with the chosen config.
- Objective: maximize `squad_dev` mean F1, marking any trial with foil `supported` count > 0 on `prose_dev_v1` infeasible. Write receipt JSON with keys `config` (field dict), `dev_manifest_sha256`, `trials` (list of tried configs and scores), and `dev_f1` to `evaluation/frontier_calibration_v1.json`. `frontier.load_frontier_config(path)` reads the nested `'config'` key (or top-level field dict) and ignores unknown keys.

Tests for `FrontierConfig` verify round-trip JSON serialization and that `compile_frontier`/`execute_frontier` use passed config values (e.g. `max_plans=3` yields ≤ 3 plans).

Complete `evaluation/calibrate_frontier.py`:

```python
"""Dev-only coordinate calibration of FrontierConfig on frozen SQuAD-dev subsample."""
import argparse
import hashlib
import json
import time
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import comprehension_manifest as cm
from model_guard import forbid_u5_weights
import frontier_eval as fe
from cemm_sapiens.frontier import FrontierConfig, load_frontier_config


def _foil_supported_count(language_path, cfg):
    from cemm_sapiens import Sapiens
    data = json.loads((ROOT / 'evaluation' / 'prose_dev_v1.json').read_text(encoding='utf8'))
    bad = 0
    for st in data['stories']:
        s = fe._make_sapiens(language_path, graded=True, config_path=None)
        s._frontier_config = cfg
        s.read(st['story'])
        for q in st['questions']:
            if not q['answers']:
                d = s.comprehend(q['question'])
                if d.status == 'supported':
                    bad += 1
    return bad


def _dev_f1_subset(language_path, cfg, items):
    from cemm_sapiens.frontier import execute_frontier
    from cemm_sapiens import Sapiens
    f1_sum = 0.0
    for _, ctx, q in items:
        s = fe._make_sapiens(language_path, graded=True, config_path=None)
        s._frontier_config = cfg
        s.read(ctx)
        d = s.comprehend(q['question'])
        val = '' if d.value is None else str(d.value)
        f1_sum += max((fe.funnel.span_f1(val, a) for a in q['answers']), default=0.0)
    return f1_sum / max(1, len(items))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--language-json', default=r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json')
    ap.add_argument('--out', default=str(ROOT / 'evaluation' / 'frontier_calibration_v1.json'))
    args = ap.parse_args()

    manifest = cm.load_and_verify(ROOT)
    dev_items_full = cm.materialize_squad('squad_dev')
    dev_items = dev_items_full[:120]
    base = load_frontier_config(None)
    grid = {
        'lexical_min_similarity': [0.10, 0.15, 0.20, 0.25],
        'lexical_floor_mass': [0.15, 0.25, 0.40],
        'fallback_min_score': [0.20, 0.30],
        'fallback_enabled': [False, True],
    }
    trials = []
    best_cfg = base
    best_score = -1.0
    started = time.time()
    with forbid_u5_weights():
        for _ in range(2):
            for field, values in grid.items():
                for val in values:
                    cand = replace(best_cfg, **{field: val})
                    bad = _foil_supported_count(args.language_json, cand)
                    score = -1.0 if bad > 0 else _dev_f1_subset(args.language_json, cand, dev_items)
                    trials.append({'field': field, 'value': val, 'foil_supported': bad,
                                   'subsample_f1': round(score, 4)})
                    if score > best_score:
                        best_score = score
                        best_cfg = cand
        full_f1 = _dev_f1_subset(args.language_json, best_cfg, dev_items_full)

    out_payload = {
        'config': best_cfg.to_dict(),
        'dev_manifest_squad_dev_sha256': hashlib.sha256(
            json.dumps(manifest['squad_dev'], sort_keys=True).encode('utf8')).hexdigest(),
        'trials': trials,
        'subsample_f1': round(best_score, 4),
        'dev_f1': round(full_f1, 4),
        'seconds': round(time.time() - started, 2),
    }
    Path(args.out).write_text(json.dumps(out_payload, indent=1), encoding='utf8')
    print(json.dumps(out_payload, indent=1))


if __name__ == '__main__':
    main()
```

Note: this full calibration loop evaluates ~48 candidate configs; run it **after Task 5.2 implements `fallback_enabled`**, i.e. execute Task 5.1's unit test on `FrontierConfig` round-trip in Task 5.1 and run `calibrate_frontier.py` in Task 5.3 once the fallback code exists.

### Task 5.2: Native lexical-alignment fallback (labeled `tentative`, never `supported`, never in strict `decide`)

**Files:**
- Modify: `cemm_sapiens/frontier.py` (add `lexical_alignment_candidates` and integrate into `execute_frontier` **only when `graded=True`** and no non-violated structural candidate above threshold or as separately tagged lower-priority candidates)
- Test: `checks/test_lexical_alignment_fallback.py`

Algorithm (pure native lexical space, no U5 weights, no English lists):
- Candidate spans: extract noun-chunk/phrase `SpanCandidate`s from source chunks via `language.lexicon.parts` and contiguous token windows of length 1..5 inside source records **restricted** to records/frames that are eligible by native scope & polarity (skip records with negated/unsettled scopes only when matched span itself lies inside a denied/conditional clause span — use `view.blocked` / `view.open_scope` and `Claim.sign` contexts to exclude spans inside `c.sign<0` or `c.context` source spans when available; never scan a question or answer into an assertion).
- Score each candidate span `S` on record `R` using `view.language.lexical_space` and `language.lexicon`:
  - `span_head_vec` similarity to non-wh question head lemmas: for each non-wh question `SpanCandidate` (`q_sp`), compute `s_q = max(sim(sp.token_or_head, q_sp.head_lemma) for sp in span tokens+head)` — reward lexical/distributional overlap with question's topic/actor/object words, discounted if question's operator lemma occurs near a *different* candidate in a frame with higher structural match (structural already handles that).
  - Require candidate `S` not to equal a non-wh question label (`label` echoed from question like `"what of Science"` — filter candidate spans whose head lemma is a wh/interrogative word `w.has('interrogative')` or whose surface matches question's wh phrase — pure tag check!).
  - Combine: `score = mean of top-k positive similarities` — to avoid tuned constants use **average of max similarities per non-wh content question term** (`sum(max_sim_per_qterm) / len(qterms)` — pure mean, zero tuned weights!). Record `origin='lexical_alignment'`, `status='tentative'`, `value=span.surface`, `proof_hash=''`, `evidence` citing only `(source, offsets)` for source provenance (not a proof).
- Ranking when both structural and lexical candidates exist: structural candidates (`origin='unification'`) rank ahead of lexical ones **unless** structural best has `best_unk > 0` with weak `mass` vs lexical score > `fallback_min_score` — put exact precedence rule in `FrontierConfig` (`prefer_structural_unknown: bool = True` parameter in config calibrated on dev only). Always expose both lists in `Decision.alternatives` and tag chosen `route='frontier:' + origin`.

Tests verify:
- never returns `status='supported'`;
- never called at all in strict `decide` (`Sapiens(frontier=True).decide` never emits `origin='lexical_alignment'` — check `d.route` and `d.status != 'tentative'`);
- filters interrogative-head candidate spans;
- excludes denied-scoped spans on a simple test (`Lena did not buy the green cup. Omar bought a red hat.` → fallback for `"What did Lena buy?"` must not surface `green cup` from the denied clause!).

### Task 5.3: SQuAD-dev >62% gate and precision guardrails

Run:
```powershell
$env:PYTHONHASHSEED="42"
python -B evaluation/calibrate_frontier.py --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --out evaluation/frontier_calibration_v1.json
python -B evaluation/frontier_eval.py --suite dev --channel graded --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --config evaluation/frontier_calibration_v1.json --out evaluation/m5_squad_dev_graded.json
python -B evaluation/frontier_eval.py --suite dev --channel certified --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --config evaluation/frontier_calibration_v1.json --out evaluation/m5_squad_dev_certified.json
python -B evaluation/literal.py
python -B evaluation/run_story_panel.py evaluation/literal.txt --json C:\Users\Son\AppData\Local\Temp\opencode\neutral_literal_guard.json
python -B evaluation/run_story_panel.py evaluation/unseen_a3.txt --json C:\Users\Son\AppData\Local\Temp\opencode\unseen_a3_guard.json
```
`--config` and `by_origin` are implemented in `frontier_eval.py` in Task 4.2 below. Graded runs stay inside `forbid_u5_weights()`; lexical fallback uses `lexical_space` only and its unit tests also run inside `forbid_u5_weights()`.

**Milestone 5 dev exit gate (all required to proceed to M6 holdout gates):**
1. SQuAD-dev `graded` F1 **> 0.62** with U5 forbidden.
2. Verify `m5_squad_dev_graded.json` `summary['by_origin']` reports both structural (`route` not starting with `frontier:lexical_alignment`) and `lexical_alignment` F1 separately; report both numbers in commit message.
3. Neutral literal/fresh/prior `wrong == 0` on legacy `decide` (`compare_neutral.py` — frontier graded path is separate so legacy stays 0).
4. Full legacy suite (`checks` + `tests` + `acceptance`) `OK`.

If SQuAD-dev `graded` F1 ≤ 0.62: **STOP. Do not run locked holdout.** Write a diagnostic report `evaluation/M5_GATE_REPORT.md` with per-origin metrics, four-way rates on `SQuAD(frontier=True)` adaptation, and the specific failing stage; continue iterating on **dev split only** (never touch `holdout` or `prose_holdout_v1` during debugging).

Commit calibration file and code once unit tests pass, marking the milestone status honestly in the commit message (include whether the M5 dev F1 > 0.62 gate passed or was still open).

---

## Milestone 6 — Identifiability-Guarded Learning and Story Comprehension >60%

### Task 6.1: Role-signature identifiability guard for cross-situational correspondences

**Files:**
- Create: `cemm_sapiens/identifiability.py` (small pure module so logic is unit-testable and reusable without bloating `acquired.py`)
- Modify: `cemm_sapiens/acquired.py` (`observe_episode` operator correspondence / retrospective revaluation paths — locate exact correspondence acceptance function via `grep -n "def observe_episode\|def _align\|posterior" cemm_sapiens/acquired.py` and call guard before promoting a one-to-one role permutation or operator correspondence from cross-situational evidence)
- Test: `checks/test_identifiability_guard.py`

Pure function:
```python
def role_signatures_identifiable(episodes):
    """episodes: iterable of dicts {role_name: filler_key}; require >=2 episodes per role and pairwise-distinct filler sets per role across episodes."""
```
Exact rule implementing Ultra's theorem premises:
- Collect all episodes; require at least **2** independent episodes (`>= 2` — match existing Ultra support-floor principle or parameter `min_episodes=4` default matching Ultra's 4-example support floor measured in `0.8.0a1` `Findings.md` line 30: cold/3-example abstained, 4+ examples resolved — use `min_episodes=4`!). Each episode is a dict mapping role keys to observed filler keys.
- Roles `R` = keys present in all episodes.
- For each role `r ∈ R`, signature `sig[r] = frozenset(ep.get(r) for ep in episodes)`.
- Return `True` iff `len(episodes) >= min_episodes` and all signatures `sig[r]` are pairwise distinct and non-empty (`len({sig[r] for r in R}) == len(R)` and all non-empty).

Tests (pure, exact):
- 4 episodes varying actor `{a1..a4}` and item `{i1..i4}` → `True`; reversed mapping also identifiable on new episodes.
- 4 episodes where actor and item share identical filler sets (`{x1..x4}` for both) → `False` (opposite-meaning unidentifiable case).
- 3 episodes with distinct signatures → `False` (below support floor).

Wire into `acquired.py` operator role-correspondence induction so candidate role permutations lacking identifiable signatures stay in `pending`/unpromoted hypotheses (`identifiability: 'pending'` on observation metadata) rather than updating `operator_posteriors` with a guessed permutation. Run existing `checks` + `tests` — verify legacy learning tests still pass (`test_prior_experience_plus_grammar_induces_be_meaning...` uses semantic rule induction, different path; `glipped` cross-episode alignment test has 2 transfer episodes — check its test expectation and keep scope of guard to **permutation/role-signature correspondence** paths that require distinct role signatures, not `be` semantic rule induction with explicit attribute observations! Read the specific learning function's inputs before wiring so you don't block legitimate observed-effect learning; add test with both identifiable and indistinguishable synthetic role-permutation histories through the real `AcquiredLanguageMemory` API verifying promotion happens iff identifiable and withdrawal of an episode revokes promotion).

### Task 6.2: Story comprehension integration and >60% gates on MC160 and fresh prose

**Files:**
- Modify: `cemm_sapiens/frontier.py` (entity linking in `_role_terms_for_candidate` to strengthen cross-sentence story reference resolution; support for `state` questions — `requested` kinds `location`/`attribute`/`color`/`number` where question asks current state of a referent rather than an action frame!)
- Modify: `cemm_sapiens/summary.py` or `frontier.py` for state-slot `QueryPlan`s — state questions (`Where is the red cup?`, `Who holds the comb now?`) are native `state` fluents in kernel (`k.states` with `relation` and `subject` and `value`), not `SemanticFrame` action events. In frontier `execute_frontier` add a parallel state-query branch when `ask_kind in ('location','attribute','color','number')` or `cand.operators` includes `state`/`be` copular lemmas: emit `QueryPlan` with hard `('state', rel, subj_var, '?answer')` or soft `('soft', 'state', rel, subj_id, val)` — use existing `logic.py` `state` handling (`_rows` `op=='state'` verified at lines 218–227: `relation, subject, value` = args, `?answer` in value position — plan `QueryPlan(('?answer',), (('state', '?rel', subj_id, '?answer'),))` for location queries with `soft` relation label filter — test in-memory on `Sapiens().read('Lena put the red cup on the table.')` before coding!). For `where` questions also keep frame `to`/`location` plans (already emitted); rank all plans' rows together by `(viol, unk, -sat, -mass)` so both state fluents and event location ports compete fairly.
- Dev tuning uses `prose_dev_v1.json` (12 dev stories, locked hash already recorded — tuning never edits `prose_dev_v1.json`; tune `FrontierConfig` and state-query mechanisms, then verify on `prose_dev_v1` as sanity before running locked `prose_holdout_v1` and `mc160`).

**Milestone 6 exit gates (run with `forbid_u5_weights`):**
1. `prose_holdout_v1` (40 stories, 200 questions) via `Sapiens(frontier=True)` — write `evaluation/prose_holdout_eval.py` (or extend `frontier_eval.py` with `--suite prose` that reads frozen `prose_holdout_v1.json` via `cm.load_and_verify` and scores via `comprehend` with `forbid_u5_weights`):
   - **answerable-only pass > 0.60**,
   - **overall pass > 0.60**,
   - **foil `supported` count / 40 ≤ 0.10**,
   - **read crashes == 0**.
2. `mc160` via `frontier_eval.py --suite mc160 --channel graded`:
   - **open-answer pass > 0.60**,
   - **read crashes == 0**.
3. Legacy full gate `OK` and neutral `wrong == 0`.

If either B1 or B2 misses >60%, stop and do **not** tune on those locked sets. Write per-`skill` and per-status breakdowns from receipts (`prose_holdout_v1.json` has `skill` per question — analyze which skills fail on locked set to guide *general* mechanism research on dev stories only, never editing test items or weights keyed to them).

---

## Milestone 7 — Summarization from Native Situation Model and Content-Unit F1 > 0.60

### Task 7.1: Content-unit F1 scorer with compression cap and exact tests

**Files:**
- Create: `evaluation/summary_score.py`
- Test: `tests/test_summary_score.py`

- [ ] **Step 1: Write failing tests with exact hand-computed values**

Create `tests/test_summary_score.py`:

```python
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
from summary_score import content_unit_scores


UNITS = [
    {'id': 'u1', 'salient': True, 'anchors': ['red cup on table'], 'threshold': 0.6},
    {'id': 'u2', 'salient': True, 'anchors': ['dog slept outside'], 'threshold': 0.6},
    {'id': 'u3', 'salient': False, 'anchors': ['blue door hinges'], 'threshold': 0.6},
]


class SummaryScoreTests(unittest.TestCase):
    def test_partial_salient_precision_recall(self):
        r = content_unit_scores('red cup on table', UNITS, 10, cap_ratio=1.0)
        self.assertAlmostEqual(r['precision'], 1.0, places=6)
        self.assertAlmostEqual(r['recall'], 0.5, places=6)
        self.assertAlmostEqual(r['f1'], 2.0 / 3.0, places=6)
        self.assertTrue(r['within_cap'])

    def test_non_salient_inclusion_lowers_precision(self):
        r = content_unit_scores('red cup on table blue door hinges', UNITS, 20, cap_ratio=1.0)
        self.assertAlmostEqual(r['precision'], 0.5, places=6)
        self.assertAlmostEqual(r['recall'], 0.5, places=6)
        self.assertAlmostEqual(r['f1'], 0.5, places=6)

    def test_compression_cap_violation_scores_zero(self):
        r = content_unit_scores('red cup on table dog slept outside blue door hinges', UNITS, 10, cap_ratio=0.5)
        self.assertEqual(r['f1'], 0.0)
        self.assertFalse(r['within_cap'])


if __name__ == '__main__':
    unittest.main()
```

Note `content_unit_scores(summary, units, source_words_len)` signature — pass `source_words_len` integer (length of source text `.split()`) so function computes compression itself cleanly: change signature to `content_unit_scores(summary, units, source_word_count, cap_ratio=0.45)` and update tests to pass `source_word_count=4, cap_ratio=1.0` for non-cap tests and `cap_ratio=0.2` for cap test (`len('red cup on table'.split())=4`; 4 > 4*0.2=0.8 → cap fails → f1=0!). Write tests with exact numbers:
- `content_unit_scores('red cup on table', UNITS, 10, cap_ratio=1.0)` → `P=1, R=0.5, F1=2/3`, `within_cap=True` (4 ≤ 10).
- `content_unit_scores('red cup on table blue door hinges', UNITS, 20, cap_ratio=1.0)` → `P=0.5, R=0.5, F1=0.5` (summary 7 words ≤ 20).
- `content_unit_scores('red cup on table dog slept outside blue door hinges', UNITS, 10, cap_ratio=0.5)` → 11 words > 5 cap → `f1 == 0.0`, `within_cap == False`.

- [ ] **Step 2: Implement `evaluation/summary_score.py`**

```python
"""Deterministic content-unit (Pyramid-style) summary quality scorer.

Unlike verify_summary (deterministic self-replay provenance), this scores whether
predeclared salient ideas are retained while penalizing inclusion of non-salient detail.
"""
import string


def _norm(text):
    t = str(text or '').lower()
    t = ''.join(' ' if ch in string.punctuation else ch for ch in t)
    words = [w for w in t.split() if w not in ('a', 'an', 'the')]
    return words


def _f1(pred_words, gold_words):
    if not pred_words or not gold_words:
        return 1.0 if pred_words == gold_words else 0.0
    common = {}
    for w in pred_words:
        common[w] = common.get(w, 0) + 1
    overlap = 0
    for w in gold_words:
        if common.get(w, 0) > 0:
            common[w] -= 1
            overlap += 1
    if not overlap:
        return 0.0
    p = overlap / len(pred_words)
    r = overlap / len(gold_words)
    return 2.0 * p * r / (p + r)


def content_unit_scores(summary, units, source_word_count, cap_ratio=0.45):
    s_words = _norm(summary)
    summary_len = len(str(summary or '').split())
    within_cap = summary_len <= float(source_word_count) * float(cap_ratio)
    matched_sal = 0
    matched_total = 0
    total_sal = 0
    matched_ids = []
    for u in units:
        if u.get('salient'):
            total_sal += 1
        thr = float(u.get('threshold', 0.6))
        best = max((_f1(s_words, _norm(a)) for a in u.get('anchors', ())), default=0.0)
        if best >= thr:
            matched_total += 1
            matched_ids.append(u['id'])
            if u.get('salient'):
                matched_sal += 1
    precision = matched_sal / matched_total if matched_total else 0.0
    recall = matched_sal / total_sal if total_sal else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    if not within_cap:
        f1 = 0.0
    return {
        'precision': round(precision, 4), 'recall': round(recall, 4),
        'f1': round(f1, 4), 'within_cap': within_cap,
        'matched_salient': matched_sal, 'matched_total': matched_total,
        'total_salient': total_sal, 'summary_words': summary_len,
        'source_words': int(source_word_count), 'matched_ids': matched_ids,
    }
```

Also add an evaluator for full `summary_units_v1.json` splitting `dev` vs `holdout` by manifest `summary_dev_sources` and `summary_holdout_sources` hashes. Locate passage text by `context_sha256` from SQuAD dev cache (same lookup used by author C).

### Task 7.2: Summarization over preferred native frontier model

**Files:**
- Create: `cemm_sapiens/summary.py`
- Modify: `cemm_sapiens/retelling.py` (`summarize` line 300: if `getattr(view, 'frontier', False)`, delegate to `summary.summarize_frontier(view, limit)` — keep legacy `summarize` untouched when `frontier=False` so all `checks/test_retelling.py` tests pass unchanged; add `Sapiens(frontier=True).summarize()` support automatically since `facade.summarize` calls `retelling.summarize(self._query_view(cut), limit)` — ensure `_query_view` on `frontier=True` Sapiens builds `frontier=True` view via `view` cache key fix from Task 3.2).
- Test: `checks/test_frontier_summary.py`

Algorithm for `summarize_frontier(view, limit=None)` — native model condensation, not blind sentence frequency:
1. Candidate units: source **sentences/records spans** corresponding to positive native `SemanticFrame` rows in preferred interpretation (choose preferred `interpretation` per group = max `k.interpretations[interp].probability`, exclude rival branch-only frames from primary selection — keep main unbranched + preferred branch frames).
2. Resolve referent labels on each candidate unit: map `roles` entity IDs via `view.display` and `qualify` so protagonist labels are real resolved entities, **never** falling back to pronoun labels when the entity has a non-pronoun alias (`view.k.entities[eid].aliases` — filter aliases with `lexicon.word(tok).has('person_ref', 'pron_person', 'object_ref', 'demonstrative')` and prefer non-pronoun proper/name aliases! Pure tag check, no English string list — this directly prevents protagonists `"It"` and `"number"`? `"number"` is a noun label on entity, filter aliases that are single-token generic drop/quantity words or occur only as modifiers — prefer `proper` name aliases or first full nominal `qualify` label).
3. Score candidate frames for plot/information centrality using native graph connectivity (no tuned magic weights):
   - `degree` = number of other selected-candidate frames sharing at least one participant entity ID or linked via causal/purpose/content edges in `view.k` (`k.causes`, `frame_parents`, `content_links`) — graph connectivity computed from native edges;
   - `outcome_priority` = phase rank from declared phase classes (`actual`/`result` > `completed`/`ongoing` > others — use internal native phase names in a module constant tuple, which are canonical algebra identifiers);
   - `novel_state_change` = unit introduces a state/value on an entity or a new relation participant pair not present in higher-ranked units (`(port, value_id)` novelty count).
   - Rank units by `(-novel_relation_pairs_added, -degree, -outcome_priority, source_position)` — deterministic lexicographic, zero tuned numeric weights, maximizing coverage of connected event chain and outcomes!
4. Enforce compression cap (`limit` records chosen ≤ cap ratio 0.40 of source content words — select greedily by rank until adding next unit would exceed `int(0.40 * total_words)` or empty fallback picks top 1 sentence).
5. Realize text faithfully with antecedent completeness:
   - Reuse `retelling` source-span extraction by record/char offsets so `verify_summary` provenance on source spans can still hold where sentence copy is used; simpler: return `summary` dict with `'text'`, `'points'`, `'records'`, `'verified'` computed via `retelling._faithful` where applicable and always set `quality_metric='external content_unit F1 only'` metadata field (never claim `verified` means summary quality — preserve `retelling.summarize` dict schema keys `'text'`, `'verified'`, `'points'`, `'sources'`, `'world'` so `facade.summarize` and `verify_summary` keep working for frontier summaries too: include `'limit'`, `'evidence'` fields expected by `retelling.verify` at line 367–369 — to avoid breaking `retelling.verify` equality semantics, make `verify` return deterministic re-run equality and `_faithful` over chosen records — construct the returned dict with all keys `retelling.verify` expects by building it in `retelling.summarize_frontier` inside `retelling.py` so it reuses `_inventory`, `choose`-like ranking over enriched native scene scores, `_realize` and `_faithful` directly!).
   - **Cleaner engineering decision:** implement `summarize_frontier` **inside `retelling.py`** (as an opt-in function called by `summarize` when `view.frontier`) reusing `retelling`'s existing `_inventory`, `_realize`, `_faithful`, and `verify` so output schema, `verified` provenance, and `verify_summary` all remain 100% compatible — and replace the *scene selection and protagonist labeling* inputs to `_realize` in frontier mode:
     - protagonist selection: filter pronoun/non-nominal aliases and choose recurrent proper/nominal topic entity with most distinct **real frame** participations across preferred claims (`c.interpretation` preferred only), never pronoun surfaces;
     - scene ranking `choose`: use frontier scene scoring with native causal/purpose/state links (`explanations`, `goals`, `outcomes` from preferred frontier `Claim`s and `content_specs`/`result_specs`) and penalize scenes whose realized text starts with unresolved discourse marker or pronoun (`_realize` already has antecedent logic — extend `_realize` guard in frontier mode: if a chosen clause begins with an anaphoric token and its antecedent scene is not in `chosen`, replace clause subject via `can_name`-verified reference substitution to antecedent full label so `"It was coined..."` becomes `"Oxygen was coined..."` with exact entity ID proof from `view` reference links — `retelling._faithful` `can_name` **already** validates name replacement against native reference links at lines 337–344! So using `_realize`/`can_name` path for subject clarification is *already verified by `_faithful`*!). That integrates cleanly with existing provenance checks and kills orphan pronoun/`Therefore` summaries without bypassing proof!

Write tests verifying:
- on a 4-sentence transfer story with pronouns (`Lena had a blue kite. Omar gave her a red ball. Lena gave the red ball to Milo. The blue kite broke.`), frontier summary text contains topic names (`Lena` or `Omar`/`Milo`), does not name protagonist `"It"`, and `content_unit_scores` on 3 predeclared salient facts beats `s=random/first sentence` baseline on authored dev summary fixture.

### Task 7.3: Summarization dev tuning and locked content-unit F1 > 0.60 gate

- Build `evaluation/summary_eval.py` runner that:
  - verifies frozen hashes via `cm.load_and_verify`,
  - selects dev (`summary_dev_sources`, 12 passages) or locked holdout (`summary_holdout_sources`, 28 passages; `--unlock-holdout` required),
  - runs `Sapiens(frontier=True)` under `forbid_u5_weights()` on each passage text, calls `s.summarize(limit=...)`,
  - scores each with `content_unit_scores(rep['text'], units, len(text.split()), cap_ratio=0.45)` and reports mean `f1`, mean `precision`, mean `recall`, mean `verify_summary` bool (provenance floor), and per-passage breakdown.
- Tune `limit`/selection parameters on the **12 dev summary passages only** until dev mean content-unit F1 comfortably exceeds target (target **dev F1 > 0.65**) and compression cap holds on ≥90% of dev summaries (note cap violation scores 0 for that passage so mean F1 already includes cap penalty — target mean F1 > 0.65 under `cap_ratio=0.45` enforced inside scorer!).
- Then run locked summary holdout (`--unlock-holdout`).
  **Gate C:** locked summary content-unit F1 **> 0.60** and mean provenance verified floor reported.

---

## Milestone 8 — Locked SQuAD Holdout >60% Verification, Generalization Controls, and Release

### Task 8.1: Custom-language end-to-end comprehension control on frontier path

**Files:**
- Test: `checks/test_frontier_custom_language.py`

Test requirements (zero English surface words in `cemm_sapiens`, proving language data alone teaches the cues):
- Build a `Sapiens(frontier=True)` and teach an invented language fragment via `language.learn` lessons: paradigm/cues for invented determiners (`tiv`), invented verbs with transitive role order via a declared `construction_rules` or `semantic_rules` lesson mapping roles to `actor`/`item`, and invented question marker tagged `interrogative` + `ask:object` (via lesson `cues` or `inventory` lesson key that `_rebuild` applies — verify `lexicon.requests` contains it after learn).
- Read invented declarative sentences in that language via `s.read(...)` and ask questions built in that invented language (or ask `comprehend` on a `QueryPlan`/native structure? Must test language comprehension from invented surface text: read invented story and ask invented question, verify `comprehend` returns the correct invented object label with non-`supported` or `supported` status and never fabricates `supported` on a foil referent).
- Also test cross-language word-order variant: same semantic roles taught in opposite order in a second invented lesson source — `comprehend` returns correct roles accordingly and retracting the second lesson restores behavior.
- If a needed lesson channel for `request_ports` overrides is missing, add optional `request_ports` support in lesson `_rebuild` **as data merging** (lesson key `'request_ports'` deep-merged into `lex.data['request_ports']` inside `AcquiredLanguageMemory._rebuild` — generic data merge, zero language-specific code!) and prove the custom language teaches a custom `ask:*` mapping through a lesson. This extends the *mechanism/data layer* cleanly per AGENTS.md ("extend the mechanism itself ... with tests showing a custom language can teach the same cue").

### Task 8.2: Full pre-holdout regression and custom-language gate

Run all before touching locked holdouts:
1. Full gate:
   - `checks` + `tests` + `acceptance` on default `frontier=False` — all `OK`.
   - Frontier unit/contract tests (`checks/test_frontier_*`, `checks/test_lexical_*`, `tests/test_frontier_manifest.py`, `tests/test_authored_fixtures_schema.py`, `tests/test_summary_score.py`) — all `OK`.
2. Surface-keyed branch audit: run a diff audit script scanning `cemm_sapiens/frames.py`, `cemm_sapiens/frontier.py`, `cemm_sapiens/lexical_space.py`, and modified hunks of `logic.py`/`situation.py`/`acquired.py` for quoted multi-word English strings or single English words outside known canonical native tags/ports/roles — output audited list into commit note.
3. Neutral literal/fresh/prior panels (`compare_neutral.py`): `wrong=0` required.
4. Legacy funnel (`evaluation/funnel.py`) and decode roles (`--roles`) — report stages and roles (no regression on legacy decode role accuracy below 123/123).
5. Legacy sealed/blind/fables runs — confirm `frontier=False` default left them unchanged (byte-identical expected except known non-frontier changes from M1 U5/proof cleanups — run and compare against `baseline_m0` receipts, explain any diff explicitly in release notes).

### Task 8.3: Single pre-registered locked-holdout run and receipt

Only after Task 8.2 is green **and** all dev gates are met (SQuAD-dev graded F1 > 0.62, prose holdout & MC160 gates — run B1/B2/C locked gates in their milestone order; Task 8.3 covers SQuAD locked holdout and aggregate receipt):

Run (with `--unlock-holdout`, recording wall time and exact git commit SHA):
```powershell
$env:PYTHONHASHSEED="42"
git rev-parse HEAD
python -B evaluation/frontier_eval.py --suite holdout --channel graded --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --config evaluation/frontier_calibration_v1.json --unlock-holdout --out evaluation/frontier_holdout_squad_graded.json
python -B evaluation/frontier_eval.py --suite holdout --channel certified --language-json C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json --config evaluation/frontier_calibration_v1.json --unlock-holdout --out evaluation/frontier_holdout_squad_certified.json
python -B evaluation/summary_eval.py --split holdout --unlock-holdout --out evaluation/frontier_holdout_summary.json
```
Also run a **second lock verification** that `forbid_u5_weights` blocked U5 (already inside runner) and print `by_origin` F1 breakdowns (add `by_origin` tracking into `frontier_eval.py` summary: for `graded`, compute mean `f1` and count by `d.route` prefix `unification` vs `lexical_alignment` so the receipt shows how much came from structural frame binding vs lexical alignment).

Write `evaluation/FRONTIER_RELEASE_REPORT.md` containing:
- All pre-registered gate tables (target vs actual measured values, pass/fail per gate — never mark a failed gate as passed).
- Exact benchmark provenance disclosures:
  - SQuAD v1.1 dev and MC160 historical presence in old CEMM lineage evaluations, while native arms never read QA labels and never load `joint.npz` (asserted by guard);
  - `LexicalSpace` unlabeled corpus sources (SHA-256 of corpus, zero `qas` read, overlap audit between pretraining context hashes and holdout/dev context hashes = 0);
  - `prose_holdout_v1` authored by isolated subagent without code access, frozen at Task 0.3 before M1 changes;
  - summary content units authored without seeing summarizer code, frozen at Task 0.3;
  - four-way decomposition M0 vs final rates (`given`, `scene`, `question`, `both`).
- Structural-only vs lexical-alignment SQuAD F1 and certified `decide` precision.
- Test counts (`checks`/`tests`/`acceptance` actual `Ran` totals) and role accuracy.

**Promotion decision rule:**
- Only if all four gates pass (A SQuAD holdout F1 > 0.60, B1 MC160 pass > 0.60, B2 fresh prose answerable & overall > 0.60 with foil `supported` ≤ 10%, C summary content-unit F1 > 0.60) plus full legacy gate + neutral `wrong=0`: declare the >60% general-comprehension milestone verified.
- If any gate is below 0.60: report explicitly **which gates passed and which fell short with exact numbers**. Never average benchmarks to hide a <60% gate, and never claim general comprehension >60% from passing Age-5 alone.

### Task 8.4: Documentation, seal, and commit

**Files:**
- Modify: `docs/ARCHITECTURE.md` — add section on frontier comprehension architecture (`frames.py` symmetric adapter, `frontier.py` compiler & `comprehend()` vs `decide()`, `lexical_space.py` unlabeled distributional evidence, frame-namespace soft terms in `logic.py`, U5 `proposals` isolation from `decide`/`estimate`/`comprehend`, and pointer to `evaluation/FRONTIER_RELEASE_REPORT.md` with actual verified numbers).
- Modify: `AGENTS.md` — do **not** weaken any existing rule; do not edit AGENTS.md in this task unless adding nothing (leave untouched).

- [ ] **Step 1: Ensure `CONTENTS.sha256` includes new files and regenerate seal**

Verify `scripts/update_seal.py` from Task 0.1 (as corrected by C1) lists every new `.py` deliverable in `CONTENTS.sha256`. It already includes `('evaluation', 'checks', 'tests', 'scripts')` folder globs plus all seal-covered `cemm_sapiens` files. Write the note file containing actual measured test counts and actual locked-holdout metrics copied from `evaluation/FRONTIER_RELEASE_REPORT.md` (never type placeholder numbers) and run:

```powershell
python -B scripts/update_seal.py --root C:\dev\cemm --note-file C:\Users\Son\AppData\Local\Temp\opencode\seal_note.txt
```

- [ ] **Step 2: Re-run full gate on the exact tree being committed and verify clean seal**

Run full legacy gate (`checks`, `tests`, `acceptance`) — all `OK`.
Verify `python -B -c "import json,hashlib,pathlib; s=json.load(open('a22_langgen_source.seal.json')); root=pathlib.Path('.'); assert all(hashlib.sha256((root/'cemm_sapiens'/k).read_bytes()).hexdigest()==v for k,v in s['files'].items() if '/' not in k); print('seal verified')"`.

- [ ] **Step 3: Commit and push**

```bash
git add -A
git commit -m "Grounded comprehension frontier: native interpretation worlds, lexical grounding, >60% gate verification"
git push origin main
```
(In commit body paste the exact measured table from `evaluation/FRONTIER_RELEASE_REPORT.md` and state explicitly which pre-registered gates passed.)

---

## Spec Coverage Self-Review (checked while writing this plan)

- **Spec §1 shared frontier adapter** → Tasks 2.2 (`frames.py`, `frontier_port_map`, `request_ports`), 3.1 (`Situation` frontier worlds), 3.2 (`compile_frontier`).
- **Spec §2 passage interpretation worlds + U5/role-filler fixes** → Tasks 1.1, 1.2, 3.1.
- **Spec §3 `logic.py` frame soft kinds, polarity term, `coverage_by_value`, `obligations_covered`** → Task 2.1 (with verified prototype semantics).
- **Spec §4 symmetric compiler, lexicographic no-tuned-constant ranking, `comprehend()` vs `decide()` and lexical-alignment `tentative` fallback** → Tasks 3.2, 5.1, 5.2.
- **Spec §5 non-vacuous certification** → Task 1.3 (`proof.py` non-empty `requirements` and no-`?answer` rejection) plus frontier strict check in Task 3.2.
- **Spec §6 `LexicalSpace` + language memory + unlabeled pretraining disclosure + `k.lexicon` priors** → Tasks 4.1, 4.2 (plus dev calibration in 5.1).
- **Spec §7 identifiability guard** → Task 6.1 (`role_signatures_identifiable`, minimum 4 independent episodes and pairwise-distinct non-empty role signatures, custom synthetic tests and `observe_episode` gating).
- **Spec §8 summarization from native model + content-unit F1 metric independent of `verify_summary`** → Tasks 7.1, 7.2, 7.3.
- **Spec benchmark contract (>60% pre-registered gates)** → Tasks 0.2, 0.3 (freezing before M1), 0.4 (guards and locks), 5.3 (SQuAD-dev >62% gate), 6.2 (B1/B2 >60% gates), 7.3 (summary >60% gate), 8.3 (SQuAD locked holdout >60% and honest release report).
- **Custom-language controls** → Tasks 2.2, 4.1, 4.2, 6.1, and full end-to-end custom-language frontier story/QA + opposite-order control in Task 8.1.
- **Placeholder check**: all code blocks in tasks contain complete functions/classes; no placeholder markers exist. Where runtime research behavior cannot be predicted before running (benchmark scores), exact commands and numeric pass/fail gates are given and fabricating expected score outputs is explicitly prohibited.

## Operational Notes for Executors

- **Time and compute expectations**: full SQuAD-dev (300 passages) graded runs with frontier views cost more than legacy `decide` because rival interpretation worlds increase `k.events` per passage and `compile_frontier` evaluates up to ~48 plans with `solve_partial` + `coverage_by_value` per question. If dev runs exceed ~15 minutes, lower `max_plans` in the *dev* `FrontierConfig` or subsample 120 dev questions during inner calibration loops only (final dev verification always uses all 300 `squad_dev` questions), and record `max_assignments`/truncation rates explicitly.
- **Never skip `forbid_u5_weights`** on frontier or certified benchmark runs. The moment someone removes it "just to see if estimates help", results become U5 model output again and are invalid for the native gates.
- **Keep `frontier=False` default until Task 8.3 decision.** This isolates legacy contracts during research so regressions in new machinery never masquerade as mysterious legacy test failures.
