"""Run one frozen runtime per process: python transfer55.py RUNTIME OUTPUT.json."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ask(engine, question):
    try:
        answer = engine.ask(question)
        trace = answer.get('trace', {}).values()
        source_hashes = {row['external_source']['sha256'] for row in answer.get('learning_evidence', {}).values()
                         if row.get('external_source')}
        return {'status': answer['status'], 'verified': engine.verify(answer),
                'support_verified': engine.verify_support(answer), 'rendered': engine.render(answer),
                'steps': sorted({row['step'] for row in trace if row['step']}),
                'inputs': sorted({row['input'] for row in trace if row['step']}),
                'gloss_sha256': sorted(source_hashes),
                **({'query_gap': answer['query_gap']} if answer.get('query_gap') else {})}
    except Exception as exc:
        return {'status': 'error', 'verified': False, 'support_verified': False,
                'error': f'{type(exc).__name__}: {exc}'}


def supported(answer):
    return answer['status'] == 'supported' and answer['support_verified']


def run_arm(engine_type, case, matched):
    head = case['word'] if matched else case['wrong_word']
    doc = {'id': 'gloss-' + case['id'], 'text': f"To {head} means {case['definition']}."}
    digest = sha(doc['text'].encode())
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / 'source.sqlite'
        with engine_type(db, chronological=case['chronological'], diagnostics=False) as engine:
            engine.read(case['initial'])
            initial_gaps = [g['reason'] for g in engine.w.gaps]
            admission = engine.acquire_support([doc])
            engine.read(case['transfer'])
            assertion = engine.records[-1]['id']
            target = ask(engine, case['target'])
            other = ask(engine, case['other_subject'])
            limits = [{'question': q, 'test': intent, 'answer': ask(engine, q)} for q, intent in case['limits']]
            gaps = [g['reason'] for g in engine.w.gaps]
            events = [ev.meaning.predicate for ev in engine.w.events]
        with engine_type(db, diagnostics=False) as engine:
            reopened = ask(engine, case['target'])
            removal = None
            after = None
            if matched:
                try:
                    engine.withdraw_lesson(case['word'])
                    removal = 'withdrawn'
                except ValueError as exc:
                    removal = str(exc)
                after = ask(engine, case['target'])
        def sourced(answer):
            return (supported(answer) and answer['verified'] and digest in answer.get('gloss_sha256', ())
                    and assertion in answer.get('inputs', ()))
        return {'document': doc, 'sha256': digest, 'initial_gaps': initial_gaps,
                'admissions': len(admission['action_definitions']),
                'attempts': [a['result'] for a in admission['action_attempts']],
                'fresh_assertion': assertion, 'target': target, 'wrong_subject': other, 'limits': limits,
                'gaps': gaps, 'event_types': events, 'reopened': reopened, 'withdrawal': removal, 'after_withdrawal': after,
                'sourced_transfer': sourced(target) and sourced(reopened),
                'positive_target': supported(target), 'positive_wrong_subject': supported(other),
                'positive_limits': sum(supported(r['answer']) for r in limits)}


def main(runtime, output):
    sys.dont_write_bytecode = True
    runtime = Path(runtime).resolve()
    sys.path.insert(0, str(runtime))
    import cemm_grounded
    package = Path(cemm_grounded.__file__).resolve().parent
    assert package == runtime / 'cemm_grounded'
    files = sorted(p for p in package.rglob('*') if p.suffix in {'.py', '.json'})
    manifest = ''.join(f'{p.relative_to(package).as_posix()} {sha(p.read_bytes())}\n' for p in files)
    fixture = Path(__file__).with_name('transfer55_cases.json')
    inputs = json.loads(fixture.read_bytes())
    rows = []
    for case in inputs['cases']:
        row = {'case': case['id']}
        for matched, label in [(False, 'wrong_source'), (True, 'matched')]:
            try:
                row[label] = run_arm(cemm_grounded.Engine, case, matched)
            except Exception as exc:
                row[label] = {'error': f'{type(exc).__name__}: {exc}'}
        if 'independent_question' in case:
            with cemm_grounded.Engine(chronological=case['chronological'], diagnostics=False) as engine:
                answer = ask(engine, case['independent_question'])
            row['independent'] = {'question': case['independent_question'], 'expected': case['independent_answer'],
                                  'answer': answer, 'correct': supported(answer) and answer['verified']
                                  and answer['rendered'].strip() == case['independent_answer']}
        rows.append(row)
    controlled = [r['case'] for r in rows if r['matched'].get('sourced_transfer')
                  and r['wrong_source'].get('admissions') == 0 and not r['wrong_source']['positive_target']
                  and not any(r[a]['positive_wrong_subject'] or r[a]['positive_limits'] for a in ('matched', 'wrong_source'))
                  and r['matched']['withdrawal'] == 'withdrawn' and not supported(r['matched']['after_withdrawal'])]
    receipt = {'runtime': runtime.name, 'profile': cemm_grounded.Engine.PROFILE,
               'runtime_files_sha256': sha(manifest.encode()), 'runtime_file_count': len(files),
               'fixture_sha256': sha(fixture.read_bytes()), 'runner_sha256': sha(Path(__file__).read_bytes()),
               'controlled_transfers': controlled, 'cases': rows}
    Path(output).write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(runtime.name, len(controlled), '/', len(rows), controlled)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
