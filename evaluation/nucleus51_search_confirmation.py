"""A further disjoint terminal-question sample for the literal-proof search change."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import time

if __package__:
    from . import nucleus51_confirmation as source
    from .nucleus51_confirmation_proofs import audit
else:
    import nucleus51_confirmation as source
    from nucleus51_confirmation_proofs import audit


MANIFEST = Path(__file__).with_name('nucleus51_search_confirmation_inputs.json')
SALT = b'CEMM held out literal proof search comparison 3\0'


def select(raw):
    earlier, _ = source.select(raw['en-10k/train'], [raw['en/train'], raw['en/test']])
    previous = json.loads(source.MANIFEST.read_bytes())
    if source.digest(source.canonical(earlier)) != previous['cases_sha256']:
        raise ValueError('The reference 48 changed.')
    held_ids = {r['story'] for r in earlier}
    protected = set()
    def prefixes(questions):
        return {'\n'.join(source.normalize(text) for _,text in question['facts'])
                for question in questions}
    for name in ('en/train','en/test'):
        for questions in source.episodes(raw[name]):
            protected.update(prefixes(questions))
    all_stories = source.episodes(raw['en-10k/train'])
    for story_id in held_ids:
        protected.update(prefixes(all_stories[story_id-1]))
    eligible = []
    for story_id, questions in enumerate(all_stories, 1):
        keys = prefixes(questions)
        if protected & keys:
            continue
        last = questions[-1]
        entry = '\n'.join([source.normalize(text) for _,text in last['facts']]
                          + [source.normalize(last['question'])])
        eligible.append((source.digest(SALT + entry.encode()), story_id, keys, last))
    used = set()
    cases = []
    for rank, story_id, keys, last in sorted(eligible, key=lambda x: (x[0], x[1])):
        if keys.isdisjoint(used):
            cases.append(dict(story=story_id, rank=rank, **last))
            used.update(keys)
        if len(cases) == 20:
            break
    if len(cases) != 20:
        raise ValueError('Too few disjoint stories.')
    return cases, len(eligible)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_bytes())
    raw = source.read_data(args.archive)
    if {k:source.digest(v) for k,v in raw.items()} != manifest['source_sha256']:
        parser.error('Unexpected corpus contents.')
    cases, eligible = select(raw)
    if (source.digest(source.canonical(cases)) != manifest['cases_sha256']
            or eligible != manifest['eligible'] or [c['story'] for c in cases] != manifest['story_ids']):
        parser.error('Unexpected held-out sample.')
    started = time.perf_counter()
    runtime = source.runtime_hashes()
    jobs = [(c, arm) for c in cases for arm in source.ARMS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(source.score_job, jobs))
        matched = {r['story']: r for r in rows if r['arm'] == 'matched'}
        audit_jobs = [(c,matched[c['story']]) for c in cases if any('journeyed' in text.casefold().split()
                        for i,text in c['facts'] if i in c['support'])]
        audit_rows = list(pool.map(audit, audit_jobs))
    if runtime != source.runtime_hashes():
        raise RuntimeError('Runtime changed during scoring.')
    result = dict(runtime_sha256=runtime, case_sha256=manifest['cases_sha256'],
                  protocol_sha256=source.digest(MANIFEST.read_bytes()), cases=cases, rows=rows,
                  scorer_sha256=source.digest(Path(__file__).read_bytes()),
                  shared_scorer_sha256=source.digest(Path(source.__file__).read_bytes()),
                  summary=source.summary(rows), lesson_audit=audit_rows,
                  seconds=round(time.perf_counter()-started,3))
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(result['summary']))


if __name__ == '__main__':
    main()
