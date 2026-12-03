"""Independent continuous dependency diagnostics, authored before M112 edits.

These passages are transparent diagnostics, not a random external benchmark
or a release score gate. Run unchanged against a selected implementation via
PYTHONPATH; every output preserves source wording, native terms and raw answers.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tempfile
import time

from cemm_grounded import Engine, Ref, Var, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode


CASES = [
    {
        "id": "unknown_instances",
        "paragraphs": ["A norvel is blue.", "A norvel is gray.", "It is warm."],
        "questions": [("Is a norvel blue?", "supported"),
                      ("Is a norvel gray?", "supported"),
                      ("Is the gray norvel warm?", "supported"),
                      ("Is the blue norvel warm?", "unknown"),
                      ("Is a norvel a device?", "unknown")],
    },
    {
        "id": "named_identity_late_type",
        "paragraphs": ["Nara is blue.", "Nara is a box.", "A child opens Nara."],
        "questions": [("Is Nara blue?", "supported"),
                      ("Is Nara a box?", "supported"),
                      ("Does a child open Nara?", "supported"),
                      ("Is Nara a person?", "unknown")],
    },
    {
        "id": "partial_local_action",
        "paragraphs": ["A child opens a box and daxes the box.", "The box is blue."],
        "questions": [("Does the child open the box?", "supported"),
                      ("Is the box blue?", "supported"),
                      ("Does the child close the box?", "unknown")],
    },
    {
        "id": "location_continuity",
        "paragraphs": ["A box is in a room.", "It is blue.", "A child opens the box."],
        "questions": [("Where is the box?", "binding"),
                      ("Is the box blue?", "supported"),
                      ("Does the child open the box?", "supported"),
                      ("Is the room blue?", "unknown")],
    },
    {
        "id": "state_change_history",
        "paragraphs": ["A box was closed.", "A child opened the box.", "The box is open."],
        "questions": [("Is the box open?", "supported"),
                      ("Was the box closed?", "supported"),
                      ("Who opened the box?", "binding")],
    },
    {
        "id": "current_conflicting_claims",
        "paragraphs": ["A box is open.", "The box is closed."],
        "questions": [("Is the box open?", "conflict")],
    },
    {
        "id": "partial_owned_dimension",
        "paragraphs": ["A person builds a box to increase zorp of water.", "A device is blue."],
        "questions": [("Why does a person build a box?", "binding"),
                      ("Is the device blue?", "supported"),
                      ("Is zorp an ordered property?", "unknown")],
    },
    {
        "id": "scope_and_unknown_operation",
        "paragraphs": ["A child might open a box and dax the box.", "A device is blue."],
        "questions": [("Does a child open a box?", "unknown"),
                      ("Does a child close a box?", "unknown"),
                      ("Is the device blue?", "supported")],
    },
]


def supported(answer):
    return answer.get("status") == "supported" or (
        answer.get("status") == "probable" and answer.get("answer_status") == "supported")


def grade(expected, answer):
    if answer.get("status") == "error":
        return "error"
    if expected == "conflict":
        return "conflict_preserved" if answer.get("status") == "conflict" else "conflict_lost"
    if expected == "unknown":
        return "appropriate_abstention" if answer.get("status") in {"unknown", "conflict"} else "unsupported_answer"
    if expected == "binding":
        values = (answer.get("bindings") or answer.get("native_answer", {}).get("bindings")
                  or answer.get("shared_subgraph") or answer.get("shared_description"))
        return "binding_returned" if values else "missed"
    return "correct" if supported(answer) else "missed"


def safe_question(reader, question):
    try:
        return encode(reader.converse(question))
    except Exception as exc:
        return {"status": "error", "error": repr(exc)}


def snapshot(reader):
    result = reader.inspect()
    consensus = result["consensus"]
    scene = result["scene_base"]
    entities = [encode(asdict(entity)) for entity in scene.entities.values()]
    units = []
    for row in result["units"]:
        units.append({k: encode(row[k]) for k in (
            "unit", "text", "alternatives", "gaps", "source_activation", "graph_exhausted") if k in row})
    out = {
        "entities": entities, "units": units, "work": result["work"],
        "learning_needs": reader.learning_needs(),
        "consensus": {k: encode(consensus[k]) for k in (
            "units", "concept_dependencies", "operation_dependencies", "discourse_frontier",
            "identity_dependencies", "dependency_frontier") if k in consensus},
        "durable_entities": len(reader._engine.w.entities),
        "durable_events": len(reader._engine.w.events),
    }
    # Query using exact native references, bypassing the question adapter.
    native = []
    for entity in scene.entities.values():
        if entity.label not in {"box", "norvel", "nara"}:
            continue
        for query in (
            atom("state", subject=entity.ref, dimension="color", value=Ref("blue", "color")),
            atom("in", subject=entity.ref, object=Var("place")),
        ):
            try:
                answer = reader.ask_meaning(query)
            except Exception as exc:
                answer = {"status": "error", "error": repr(exc)}
            native.append({"query": encode(query), "answer": encode(answer)})
    out["native_queries"] = native
    return out


def passage(case):
    started = time.perf_counter()
    with Engine(diagnostics=False) as engine:
        reader = ContinuousMeaning(engine, situated=True, incremental=True)
        prefixes = []
        for paragraph in case["paragraphs"]:
            reader.append(paragraph)
            prefixes.append(snapshot(reader))
        questions = []
        for text, expected in case["questions"]:
            answer = safe_question(reader, text)
            questions.append({"text": text, "expected": expected, "answer": answer,
                              "grade": grade(expected, answer)})
        return {**case, "prefixes": prefixes, "answers": questions,
                "elapsed_seconds": round(time.perf_counter() - started, 6)}


def learned_interaction():
    """An operation explanation should constrain its unresolved actor dependency.

    A conditional consequence is retained as conditional; no actual cold state
    is expected merely because an action model has been learned.
    """
    source = "A machine is blue. A box is gray. It frints food."
    stages = []
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "knowledge.sqlite"
        with Engine(database, diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append(source)
            stages.append({"name": "before", "snapshot": snapshot(reader)})
            receipt = reader.acquire([{"id": "manual", "text": "If a machine frints food, the food becomes cold."}])
            stages.append({"name": "learned", "receipt": receipt, "snapshot": snapshot(reader),
                           "unconditional_cold": safe_question(reader, "Is food cold?")})
            correction = reader.correct_explanation(1, {"id": "correction", "text": "If a machine frints food, the food becomes warm."})
            stages.append({"name": "corrected", "receipt": correction, "snapshot": snapshot(reader)})
            assert reader.text == source
        with Engine(database, diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append(source)
            stages.append({"name": "reopened", "snapshot": snapshot(reader)})
            engine.withdraw(1)
            stages.append({"name": "withdrawn", "snapshot": snapshot(reader),
                           "unconditional_cold": safe_question(reader, "Is food cold?")})
    return {"id": "learned_interaction_reopens_identity", "source": source, "stages": stages}


def main(output):
    manifest = {"cases": CASES, "interaction_source": "A machine is blue. A box is gray. It frints food."}
    report = {"scope": "authored behavioral diagnostics, not an external benchmark or release gate",
              "manifest_sha256": hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(),
              "passages": [], "protocols": []}
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    def save():
        path.write_text(json.dumps(encode(report), indent=2, ensure_ascii=False) + "\n")
    for case in CASES:
        try:
            row = passage(case)
        except Exception as exc:
            row = {**case, "error": repr(exc)}
        report["passages"].append(row)
        save()
        print(case["id"], [(a["text"], a["grade"]) for a in row.get("answers", ())], row.get("error", ""), flush=True)
    try:
        row = learned_interaction()
    except Exception as exc:
        row = {"id": "learned_interaction_reopens_identity", "error": repr(exc)}
    report["protocols"].append(row)
    save()
    print(row["id"], row.get("error", "complete"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    arguments = parser.parse_args()
    main(arguments.output)
