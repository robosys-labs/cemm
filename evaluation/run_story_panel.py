#!/usr/bin/env python3
"""Run a pipe-delimited ordinary-prose panel without training on its answers."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from cemm_sapiens import Sapiens, __version__


def normalized(value):
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"[^\w\s-]", "", str(value).casefold()).strip()


_FUNCTION_WORDS = frozenset({
    "a", "an", "the", "in", "on", "at", "under", "beside", "inside",
    "across", "through", "from", "to",
})


def semantic_normalized(value):
    """Evaluator-only equivalence for optional articles/spatial wrappers.

    This deliberately retains all content nouns, so a malformed reconstruction
    such as ``bread aunt`` cannot be credited as ``bread``.
    """
    value = normalized(value)
    if value is None:
        return None
    return " ".join(word for word in value.split() if word not in _FUNCTION_WORDS)


def read_panel(path: Path):
    stories = []
    current = None
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split("|", 2)
        if len(parts) != 3:
            raise ValueError(f"{path}:{number}: expected three pipe-delimited fields")
        left, middle, right = (item.strip() for item in parts)
        if "?" not in middle:
            current = {"title": left, "tags": middle.split(), "text": right, "questions": []}
            stories.append(current)
        elif current is None:
            raise ValueError(f"{path}:{number}: question precedes a story")
        else:
            current["questions"].append((left.split(), middle,
                                         tuple(x.strip() for x in right.split("/") if x.strip())))
    return stories


def run(panel: Path):
    results = []
    totals = Counter()
    for index, story in enumerate(read_panel(panel), 1):
        reader = Sapiens(learning=False).read(story["text"], source=f"panel-{index}")
        answers = []
        complete = True
        for groups, question, keys in story["questions"]:
            decision = reader.decide(question)
            accepted = {normalized(x) for x in keys}
            actual = normalized(decision.value)
            semantic_accepted = {semantic_normalized(x) for x in keys}
            grade = ("pass" if actual in accepted or
                     semantic_normalized(decision.value) in semantic_accepted
                     else "miss" if actual is None else "wrong")
            totals[grade] += 1
            complete &= grade == "pass"
            answers.append({
                "group": groups,
                "question": question,
                "keys": list(keys),
                "grade": grade,
                "decision": {
                    "status": decision.status,
                    "value": decision.value,
                    "route": decision.route,
                    "missing": list(decision.missing),
                    "probabilities": [list(x) for x in decision.probabilities],
                    "verified": bool(decision.value is not None and reader.verify(question, decision)),
                },
            })
        results.append({"title": story["title"], "tags": story["tags"],
                        "text": story["text"], "complete": complete,
                        "answers": answers})
    payload = {
        "version": __version__,
        "panel": panel.name,
        "panel_sha256": hashlib.sha256(panel.read_bytes()).hexdigest(),
        "summary": {name: totals.get(name, 0) for name in ("pass", "miss", "wrong")},
        "complete": sum(row["complete"] for row in results),
        "story_count": len(results),
        "question_count": sum(len(row["answers"]) for row in results),
        "stories": results,
    }
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("panel", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    payload = run(args.panel)
    if args.json:
        args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.csv:
        rows = [{"story": story["title"], "complete": story["complete"],
                 "group": ",".join(answer["group"]), "question": answer["question"],
                 "expected": "/".join(answer["keys"]), "grade": answer["grade"],
                 **answer["decision"]}
                for story in payload["stories"] for answer in story["answers"]]
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0])
            writer.writeheader(); writer.writerows(rows)
    print(json.dumps({key: payload[key] for key in
                      ("version", "panel", "panel_sha256", "summary", "complete",
                       "story_count", "question_count")}, indent=2))


if __name__ == "__main__":
    main()
