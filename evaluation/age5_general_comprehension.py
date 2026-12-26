"""Sealed, open-answer, parallel-form oral-comprehension diagnostic.

This runner localizes the first visible failure layer.  It does not claim that
its unnormed panel proves an age equivalence.  The panel and this runner must
match evaluation/age5_general_comprehension_v1.seal.json before execution.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re

from cemm_sapiens import Sapiens


ROOT = Path(__file__).resolve().parent
PANEL = ROOT / "age5_general_comprehension_v1.json"
SEAL = ROOT / "age5_general_comprehension_v1.seal.json"


def file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def verify_seal() -> dict:
    seal = json.loads(SEAL.read_text(encoding="utf-8"))
    observed = {
        "panel_sha256": file_hash(PANEL),
        "runner_sha256": file_hash(Path(__file__).resolve()),
    }
    expected = {key: seal[key] for key in observed}
    if observed != expected:
        raise SystemExit(f"diagnostic seal mismatch: expected={expected}, observed={observed}")
    return seal


def canonical(value):
    if value is None or isinstance(value, (bool, int, float)):
        return value
    words = re.findall(r"[a-z0-9]+", str(value).casefold().replace("'s", ""))
    while words and words[0] in {"a", "an", "the"}:
        words.pop(0)
    return " ".join(words)


def value_matches(value, answers) -> bool:
    got = canonical(value)
    return any(got == canonical(answer) for answer in answers)


def first_visible_layer(domain: str, expected_statuses, decision, content_ok, warrant_ok) -> str:
    if content_ok and warrant_ok:
        return "pass"
    if decision.truncated or decision.status == "incomplete":
        return "search_budget"
    if any(x in expected_statuses for x in ("unresolved", "unknown")) and decision.value is not None:
        return "epistemic_overcommitment"
    if content_ok and not warrant_ok:
        return "evidence_warrant"
    missing = " ".join(map(str, decision.missing)).casefold()
    if decision.status == "unknown" and ("construction" in missing or not decision.program):
        return "language_decode"
    if decision.status == "unresolved":
        return "reference_or_binding"
    if domain in {"goal_cause", "belief_reality", "quantity_negation"}:
        return "native_inference"
    if domain in {"lexical_learning", "role_learning"}:
        return "learning_or_transfer"
    if domain == "temporal_state":
        return "temporal_world_model"
    if domain == "reference_tracking":
        return "discourse_reference"
    if domain == "grammar_composition":
        return "clause_or_voice_composition"
    return "query_or_world_binding"


def rate(rows, key="passed"):
    total = len(rows)
    passed = sum(bool(row[key]) for row in rows)
    return {"passed": passed, "total": total, "rate": round(passed / total, 4) if total else None}


def run() -> dict:
    seal = verify_seal()
    panel = json.loads(PANEL.read_text(encoding="utf-8"))
    rows = []
    stories = []
    for story in panel["stories"]:
        child = Sapiens()
        for repetition in range(story.get("repetitions", 1)):
            child.read(story["story"], source=f"{story['id']}:reading:{repetition + 1}")
        stories.append({
            "id": story["id"],
            "form": story["form"],
            "domain": story["domain"],
            "language_fingerprint": child.language.fingerprint,
            "claim_count": len(child.current.claims),
            "blocked": list(child.current.blocked),
        })
        for item in story["questions"]:
            decision = child.decide(item["question"])
            content_ok = value_matches(decision.value, item["answers"])
            warrant_ok = decision.status in item["statuses"]
            passed = content_ok and warrant_ok
            rows.append({
                "id": item["id"],
                "story": story["id"],
                "form": story["form"],
                "pair": story["pair"],
                "domain": story["domain"],
                "skill": item["skill"],
                "question": item["question"],
                "expected_answers": item["answers"],
                "expected_statuses": item["statuses"],
                "decision": asdict(decision),
                "content_correct": content_ok,
                "warrant_correct": warrant_ok,
                "passed": passed,
                "first_visible_layer": first_visible_layer(
                    story["domain"], item["statuses"], decision, content_ok, warrant_ok
                ),
            })

    forms = {form: rate([row for row in rows if row["form"] == form]) for form in panel["administration"]["forms"]}
    domains = {}
    for domain in sorted({row["domain"] for row in rows}):
        subset = [row for row in rows if row["domain"] == domain]
        by_form = {form: rate([row for row in subset if row["form"] == form]) for form in forms}
        domains[domain] = {
            "combined": rate(subset),
            "content": rate(subset, "content_correct"),
            "warrant": rate(subset, "warrant_correct"),
            "forms": by_form,
            "parallel_gap": round(abs(by_form["A"]["rate"] - by_form["B"]["rate"]), 4),
        }
    layers = Counter(row["first_visible_layer"] for row in rows if not row["passed"])
    skills = defaultdict(list)
    for row in rows:
        skills[row["skill"]].append(row)
    return {
        "diagnostic": {key: panel[key] for key in ("title", "version", "interpretation")},
        "seal": seal,
        "summary": {
            "overall": rate(rows),
            "content": rate(rows, "content_correct"),
            "warrant": rate(rows, "warrant_correct"),
            "forms": forms,
            "domains": domains,
            "failed_layers": dict(sorted(layers.items(), key=lambda item: (-item[1], item[0]))),
            "skills": {key: rate(value) for key, value in sorted(skills.items())},
        },
        "stories": stories,
        "results": rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = run()
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
