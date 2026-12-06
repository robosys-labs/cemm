"""Read frozen masked excerpts, then supply one verb definition in a fresh episode per arm."""
import argparse
import json
from pathlib import Path

from cemm_grounded import Engine, Ref


def assess(engine, predicates, subjects):
    answer = engine.ask('What is vema?')
    candidates = answer.get('candidate_definitions', [])

    def matches(meaning):
        subject = dict(meaning.get('roles', [])).get('subject', {})
        if meaning.get('predicate') not in predicates or subject.get('type') != 'Ref':
            return False
        entity = engine.w.entities.get(Ref(subject['name'], subject['sort']))
        return (entity.label if entity else subject['name']) in subjects

    verified = engine.verify(answer)
    return dict(passed=any(matches(row['meaning']) for row in candidates)
                and not answer.get('bindings') and not verified,
                answer=engine.render(answer), verified=verified, candidates=candidates,
                gaps=[g['reason'] for g in engine.w.gaps])


def trial(case, variant, defined_word=None):
    replacements = variant['substitutions']
    subjects = [' '.join(replacements.get(w,w) for w in s.split()) for s in case['subjects']]
    with Engine(diagnostics=False) as engine:
        engine.read(variant['input'])
        engine.read('This norp is called vema.')
        before = assess(engine, case['predicates'], subjects)
        if defined_word is None:
            return before
        gloss = f"To {defined_word} means to {case['lemma']}."
        receipt = engine.acquire_support([{'id':'gloss', 'text':gloss}])
        return dict(before=before, gloss=gloss, attempts=receipt['action_attempts'],
                    after=assess(engine, case['predicates'], subjects))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    cases = json.loads(Path(__file__).with_name('masked_meanings.json').read_text(encoding='utf-8'))
    rows = []
    for case in cases:
        for variant in case['variants']:
            word = variant['substitutions'].get(case['verb'])
            row = dict(input=variant['input'], source=case['source'], verb_visible=word is None)
            if word is None:
                row['before'] = trial(case, variant)
            else:
                matched = trial(case, variant, word)
                unrelated = trial(case, variant, 'brasken')
                if matched['before'] != unrelated['before']:
                    raise ValueError('Paired episodes disagree before the glossary.')
                row['before'] = matched.pop('before')
                unrelated.pop('before')
                row.update(matched=matched, unrelated=unrelated)
            rows.append(row)
    hidden = [r for r in rows if not r['verb_visible']]
    summary = dict(before=sum(r['before']['passed'] for r in rows), total=len(rows),
                   hidden_before=sum(r['before']['passed'] for r in hidden), hidden=len(hidden),
                   matched=sum(r['matched']['after']['passed'] for r in hidden),
                   unrelated=sum(r['unrelated']['after']['passed'] for r in hidden))
    result = dict(profile=Engine.PROFILE, summary=summary, rows=rows)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(summary)


if __name__ == '__main__':
    main()
