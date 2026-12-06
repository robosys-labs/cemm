"""Score frozen terminal bAbI questions before and after a one-line process glossary.

Run python -m evaluation.nucleus51_confirmation babi_tasks_1-20_v1-2.tar.gz results.json.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
import time

from cemm_grounded import Engine
if __package__:
    from .nucleus51_eval import label, proof, runtime_hashes
else:
    from nucleus51_eval import label, proof, runtime_hashes


MANIFEST = Path(__file__).with_name('nucleus51_confirmation_inputs.json')
RANK_SALT = b'CEMM independent terminal location confirmation 2\0'
MEMBER = 'tasks_1-20_v1-2/{}/qa1_single-supporting-fact_{}.txt'
ARMS = {'unassisted': None, 'matched': 'To journey means to travel.',
        'unrelated': 'To brindel means to travel.'}


def digest(data):
    return sha256(data).hexdigest()


def normalize(text):
    return ' '.join(re.findall(r'[a-z0-9]+', text.casefold()))


def episodes(raw):
    stories = []
    facts = []
    questions = []
    for raw_line in raw.decode('utf8').splitlines():
        index, text = raw_line.split(' ', 1)
        if index == '1':
            if questions:
                stories.append(questions)
            facts, questions = [], []
        if '\t' not in text:
            facts.append((int(index), text))
        else:
            q, gold, support = text.split('\t')
            questions.append(dict(question=q, expected=gold, support=[int(s) for s in support.split()],
                                  facts=facts.copy()))
    if questions:
        stories.append(questions)
    if any(len(qs) != 5 for qs in stories):
        raise ValueError('Unexpected number of bAbI questions per story.')
    return stories


def query_prefix(q):
    return '\n'.join(normalize(text) for _, text in q['facts'])


def select(raw, excluded_splits, limit=48):
    blocked = {query_prefix(q) for split in excluded_splits for story in episodes(split) for q in story}
    candidates = []
    for story_id, questions in enumerate(episodes(raw), 1):
        prefixes = {query_prefix(q) for q in questions}
        if prefixes & blocked:
            continue
        last = questions[-1]
        terminal = (query_prefix(last) + '\n' + normalize(last['question'])).encode()
        rank = digest(RANK_SALT + terminal)
        candidates.append((rank, story_id, prefixes, last))
    selected = []
    used_prefixes = set()
    for rank, story_id, prefixes, query in sorted(candidates, key=lambda r: (r[0], r[1])):
        if used_prefixes.isdisjoint(prefixes):
            selected.append(dict(story=story_id, rank=rank, **query))
            used_prefixes.update(prefixes)
            if len(selected) == limit:
                break
    if len(selected) != limit:
        raise ValueError('Insufficient disjoint stories.')
    return selected, len(candidates)


def canonical(rows):
    return json.dumps(rows, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()


def read_data(archive):
    with tarfile.open(archive, 'r:gz') as src:
        return {s + '/' + part: src.extractfile(MEMBER.format(s, part)).read()
                for s in ('en', 'en-10k') for part in ('test', 'train')}


def answer(engine, question, at=None):
    observed = engine.ask(question, at=at)
    bindings = observed.get('bindings', [])
    return dict(labels=[label(engine, next(iter(b.values()))) if len(b) == 1 else None for b in bindings],
                **proof(engine, observed), query_gap=observed.get('query_gap'))


def location_outcome(receipt, expected, gold_steps, earlier):
    labels = receipt['labels']
    complete = receipt['status'] == 'supported' and receipt['verified']
    fragment = receipt['status'] in {'supported', 'conflict'} and receipt['fragment_verified']
    exact = labels == [expected]
    wrong = any(lab is not None and lab != expected for lab in labels)
    stale = any(lab in earlier and lab != expected for lab in labels)
    gold = set(gold_steps) <= set(receipt['trace_steps'])
    return dict(exact=exact, gold_in_trace=gold, exact_full=exact and complete and gold,
                exact_fragment=exact and fragment and gold, wrong_binding=wrong,
                wrong_complete=wrong and complete, wrong_fragment=wrong and fragment,
                stale_fragment=stale and fragment, no_binding=not labels)


def score_job(job):
    case, arm = job
    with Engine(chronological=True, diagnostics=False) as engine:
        steps = {}
        for line_id, text in case['facts']:
            engine.read(text)
            steps[line_id] = engine.w.step
        # Only open comprehension gaps govern document retrieval. The bAbI
        # answer, supporting line and occurrence of any particular word do not.
        open_reasons = sorted({g['reason'] for s in engine.grounding_report()['sources'] for g in s['gaps']})
        gloss = ARMS[arm]
        attempts = []
        consulted = bool(gloss and open_reasons)
        if consulted:
            acquire = engine.acquire_support([{'id': 'dictionary', 'text': gloss}])
            attempts = acquire['action_attempts']
        observed = answer(engine, case['question'])
        actor = case['question'].strip().removeprefix('Where is ').removesuffix('?')
        mentions = [(line_id, text.rstrip('.').rsplit(' ', 1)[-1]) for line_id, text in case['facts']
                    if text.startswith(actor + ' ')]
        if mentions[-1] != (case['support'][-1], case['expected']):
            raise ValueError(f'Unexpected supporting movement in story {case["story"]}.')
        gold_steps = [steps[i] for i in case['support']]
        earlier = [place for _, place in mentions[:-1]]
        verdict = location_outcome(observed, case['expected'], gold_steps, earlier)
        return dict(story=case['story'], arm=arm, expected=case['expected'], gold_steps=gold_steps,
                    changed=any(p != case['expected'] for p in earlier), consulted=consulted,
                    action_attempts=attempts, prior_gaps=open_reasons, **observed, **verdict)


def score_unknown(case):
    with Engine(chronological=True, diagnostics=False) as engine:
        engine.read(case['first'])
        original_step = engine.w.step
        known = answer(engine, case['question'])
        engine.read(case['other'])
        other_step = engine.w.step
        engine.read(case['opaque_turn'])
        unknown = answer(engine, case['question'])
        history = answer(engine, case['question'], at=original_step)
        other = answer(engine, case['other_question'])
        open_reasons = [g['reason'] for s in engine.grounding_report()['sources'] for g in s['gaps']]
        engine.read(case['resolution'])
        settled_step = engine.w.step
        settled = answer(engine, case['question'])
        probes = [(known, case['first_place'], original_step), (history, case['first_place'], original_step),
                  (other, case['other_place'], other_step), (settled, case['final_place'], settled_step)]
        for result, expected, step in probes:
            result.update(location_outcome(result, expected, [step], []))
        abstained = not unknown['labels'] and not unknown['fragment_verified'] and not unknown['verified']
        return dict(case=case['id'], known=known, current=unknown, historical=history, unaffected=other,
                    resolved=settled, open_reasons=open_reasons, abstained=abstained)


def summary(rows):
    metrics = ['exact', 'exact_full', 'exact_fragment', 'wrong_binding', 'wrong_complete',
               'wrong_fragment', 'stale_fragment', 'no_binding', 'consulted']
    result = {}
    for arm in ARMS:
        selected = [r for r in rows if r['arm'] == arm]
        changed = [r for r in selected if r['changed']]
        result[arm] = dict(total=len(selected), **{k: sum(r[k] for r in selected) for k in metrics},
                           changed=len(changed), changed_exact_full=sum(r['exact_full'] for r in changed),
                           admitted=sum(any(a.get('result') == 'admitted_action_definition'
                                            for a in r['action_attempts']) for r in selected),
                           statuses=dict(Counter(r['status'] for r in selected)))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_bytes())
    datasets = read_data(args.archive)
    if {k: digest(v) for k, v in datasets.items()} != manifest['source_sha256']:
        ap.error('Unexpected bAbI source bytes.')
    selected, eligible = select(datasets['en-10k/train'], [datasets['en/test'], datasets['en/train']])
    if (digest(canonical(selected)) != manifest['cases_sha256']
            or [r['story'] for r in selected] != manifest['story_ids'] or eligible != manifest['eligible']):
        ap.error('Held-out case selection differs from the frozen sample.')
    if ARMS != manifest['arms']:
        ap.error('Evidence arms differ from the frozen design.')
    begin = time.perf_counter()
    runtime = runtime_hashes()
    controls = [score_unknown(case) for case in manifest['unknown_controls']]
    jobs = [(case, arm) for case in selected for arm in ARMS]
    if args.workers == 1:
        rows = [score_job(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(score_job, jobs))
    if runtime != runtime_hashes():
        raise RuntimeError('Runtime changed during scoring.')
    result = dict(profile=Engine.PROFILE, runtime_sha256=runtime, protocol_sha256=digest(MANIFEST.read_bytes()),
                  evaluator_sha256=digest(Path(__file__).read_bytes()), case_sha256=manifest['cases_sha256'],
                  summary=summary(rows), unknown_controls=controls, cases=selected, rows=rows,
                  seconds=round(time.perf_counter() - begin, 3))
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    print(json.dumps(result['summary']), flush=True)


if __name__ == '__main__':
    main()
