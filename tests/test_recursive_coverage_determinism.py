from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from cemm.acquisition import acquire_reviewed
from cemm.atomic_graph import UnitView
from cemm.composition import RecursiveCompositionChart
from cemm.propositions import PropositionCoverage, PropositionGraph
from cemm.runtime import Runtime
from cemm.store import Store


ROOT = Path(__file__).resolve().parents[1]
LANGUAGE = ROOT / "cemm" / "language_packs" / "en.json"


def _capture(db_path):
    store = Store(db_path)
    try:
        runtime = Runtime(store, LANGUAGE)
        revisions = store.revisions()
        outcomes = []
        for text in ("What does blorf mean?", "What does zib mean?"):
            result = runtime.process(text, mode="read_only")
            outcomes.append({
                "coverage": result["interpretation"]["coverage"],
                "packet": result["interpretation"]["stable_packet"],
                "response": result["response"],
            })
        assert store.revisions() == revisions
    finally:
        store.db.close()

    # These are typed form units with English and Spanish surfaces, not a
    # claim that an active Spanish form pack exists.
    typed = []
    for surfaces in (("Ana", "is", "calm"), ("Ana", "es", "calma")):
        units = tuple(
            UnitView(f"u:{i}", "anchor", word, word, i, i + 1, i, i + 1,
                     "entity:x", "entity", "designation", 0.0, {})
            for i, word in enumerate(surfaces)
        )
        hypothesis = SimpleNamespace(hypothesis_ref="h:multilingual", units=units)
        coverage = PropositionCoverage.create(
            hypothesis.hypothesis_ref,
            direct_unit_refs=[unit.unit_ref for unit in units],
            role_by_source_unit_ref={unit.unit_ref: "argument" for unit in units},
        )
        graph = PropositionGraph.from_packet({
            "force": "claim",
            "apps": [{"operator": "op:type", "args": {
                "role:instance": "entity:ana", "role:class": "concept:person"}}],
        }, coverage=coverage)
        chart = object.__new__(RecursiveCompositionChart)
        candidate = chart._standalone_final(
            hypothesis, SimpleNamespace(proposition=graph, score=1.0)
        )
        typed.append(candidate.trace["coverage"])
    return {"outcomes": outcomes, "typed": typed}


def test_recursive_coverage_is_stable_across_process_hash_seeds(tmp_path):
    base = tmp_path / "base.sqlite"
    store = Store(base)
    try:
        store.import_bundle((
            ROOT / "cemm" / "data" / "base.json",
            ROOT / "cemm" / "data" / "conversation_foundation.json",
            ROOT / "cemm" / "data" / "family_knowledge.json",
        ))
        runtime = Runtime(store, LANGUAGE)
        acquire_reviewed(store, runtime, {
            "document_ref": "test:unseen-synonym",
            "mentions": [{"surface": "zib", "ref": "event:greeting", "kind": "event_type"}],
        })
    finally:
        store.db.close()

    captures = []
    for seed in ("0", "1"):
        database = tmp_path / f"seed-{seed}.sqlite"
        shutil.copyfile(base, database)
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONUTF8": "1"}
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT), env.get("PYTHONPATH"))))
        result = subprocess.run(
            [sys.executable, __file__, str(database)], cwd=ROOT, env=env,
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        captures.append(json.loads(result.stdout))

    assert captures[0] == captures[1]
    assert captures[0]["typed"][0] == captures[0]["typed"][1]


if __name__ == "__main__":
    print(json.dumps(_capture(Path(sys.argv[1])), sort_keys=True, ensure_ascii=False))
