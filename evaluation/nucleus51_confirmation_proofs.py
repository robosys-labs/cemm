"""Independently replay the matched arm when its annotated supporting move uses journeyed."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from cemm_grounded import Engine
if __package__:
    from . import nucleus51_confirmation as study
else:
    import nucleus51_confirmation as study


def audit(job):
    case, prior = job
    with Engine(chronological=True, diagnostics=False) as engine:
        for _, text in case['facts']:
            engine.read(text)
        if any(s['gaps'] for s in engine.grounding_report()['sources']):
            received = engine.acquire_support([{'id': 'dictionary', 'text': study.ARMS['matched']}])
        else:
            received = {'action_attempts': []}
        current = engine.ask(case['question'])
        cert = study.proof(engine, current)
        for key in ('status', 'verified', 'fragment_verified', 'trace_inputs', 'trace_steps'):
            if cert[key] != prior[key]:
                raise ValueError(f'Paired proof differs for story {case["story"]}, {key}')
        lessons = list(current.get('learning_evidence', {}).values())
        source_sha = study.digest(study.ARMS['matched'].encode())
        admitted = any(a.get('result') == 'admitted_action_definition'
                       and a.get('source', {}).get('sha256') == source_sha
                       and a['source'].get('document') == 'dictionary' for a in received['action_attempts'])
        cited = any(lesson.get('frame') == 'motion' and lesson.get('surface') in {'journey', 'journeyed'}
                    and lesson.get('evidence') == study.ARMS['matched'] for lesson in lessons)
        return dict(story=case['story'], gold_steps=prior['gold_steps'], trace_steps=cert['trace_steps'],
                    source_verified=admitted, cited_lesson=cited, learned_exact_full=bool(
                        prior['exact_full'] and admitted and cited), learned_exact_fragment=bool(
                        prior['exact_fragment'] and admitted and cited), lessons=lessons)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('raw_confirmation', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--workers', type=int, default=2)
    args = p.parse_args()
    raw = json.loads(args.raw_confirmation.read_text(encoding='utf8'))
    if raw['runtime_sha256'] != study.runtime_hashes():
        p.error('Load the same runtime that produced the paired confirmation.')
    data = study.read_data(args.archive)
    selected, _ = study.select(data['en-10k/train'], [data['en/test'], data['en/train']])
    if study.digest(study.canonical(selected)) != raw['case_sha256']:
        p.error('Confirmation cases differ.')
    matched = {r['story']: r for r in raw['rows'] if r['arm'] == 'matched'}
    jobs = [(c, matched[c['story']]) for c in selected if any(
        'journeyed' in t.casefold().split() for index, t in c['facts'] if index in c['support'])]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(audit, jobs))
    result = dict(stories=len(rows), complete=sum(r['learned_exact_full'] for r in rows),
                  fragment=sum(r['learned_exact_fragment'] for r in rows), rows=rows,
                  audit_sha256=study.digest(Path(__file__).read_bytes()))
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
    print(result['stories'], result['complete'], result['fragment'])


if __name__ == '__main__':
    main()
