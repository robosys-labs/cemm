"""Print development traces at each exposure and after intervention."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from cemm_lightsaber.facade import Reader

DATA = json.loads(Path(__file__).with_name("episodes.json").read_text())


def probe(reader, question):
    result = reader.ask(DATA["Q"] + "\n" + DATA[question])
    record = result.validation
    return dict(path=record.answer_path, owner=result.request.owner, answer=result.best,
                weights={b.value: b.weight for b in result.solution.bindings},
                evidence=sorted(record.active_roots), conflicts=sorted(record.opposing_roots),
                addresses=[asdict(a) for _, a in record.obligations_with_witnesses],
                gaps=record.open_dependencies, bounds=record.component_bounds)


def run(noise):
    r = Reader(seed=DATA["SEED"], observation_noise=noise)
    snap = r.snapshot()
    before = snap.analyze(DATA["Q"])
    yield dict(step="prior", noise=noise, revision=snap.revision,
               spans=[(asdict(a), role, t) for a, role, t in before.fragment.spans],
               proposals=[dict(relation=s.relation, manifest=p.manifest, digest=p.digest,
                               projected=[(op.code, row) for op, row in zip(p.programs,p.predictions)])
                          for s, p in before.pages])
    for step in ("empty","D1","ALT","D2","REVERSED","withdraw"):
        if step in ("D1","ALT"):
            r.ingest(DATA[step],root=step,family=step)
        if step == "D2":
            r.correct("ALT", DATA[step], new_root=step)
        if step == "REVERSED":
            r.correct("D2", DATA[step],new_root=step)
        if step == "withdraw":
            r.retract("REVERSED")
        snapshot = r.snapshot()
        yield dict(step=step, revision=snapshot.revision, noise=noise,
                   holder=probe(r,"QUESTION"), owner=probe(r,"OWNER_QUERY"),
                   live_updates=[dict(root=e.target_root, family=e.target_family,
                                      prior=e.prior, after=e.updated,
                                      excluded=sorted(e.excluded_roots),
                                      trial=e.score) for e in r.learning_events()],
                   replay_equal=Reader.replay(r.journal()).semantic_snapshot()==r.semantic_snapshot())
        assert snapshot == r.snapshot()


def diagnostic():
    data = json.loads(Path(__file__).with_name("additional.json").read_text())
    r = Reader(seed=data["seed"])
    for i, lesson in enumerate(data["lessons"]):
        r.ingest(lesson, root=str(i), family=str(i))
        for question in data["questions"]:
            result = r.ask(data["prefix"] + "\n" + question)
            yield dict(question=question, revision=result.revision, answer=result.best,
                       roots=sorted(result.observation_roots), gaps=result.validation.open_dependencies)
    for text in data["ordinary"]:
        result = r.ask(text)
        yield dict(text=text, revision=result.revision, answer=result.best,
                   roots=sorted(result.observation_roots), gaps=result.validation.open_dependencies)


if __name__ == '__main__':
    experiment = dict(episodes_sha256=sha256(Path(__file__).with_name("episodes.json").read_bytes()).hexdigest(),
                      calibrated=False, diagnostic=list(diagnostic()), records=[row for n in (0,.1) for row in run(n)])
    print(json.dumps(experiment, sort_keys=True, indent=2, allow_nan=False))
