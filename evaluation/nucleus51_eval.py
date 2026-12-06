"""Evaluate new public excerpts, lexical evidence controls and disjoint bAbI stories.

Run from the repository root with python -m evaluation.nucleus51_eval DATA OUTPUT.
To compare another runtime, set PYTHONPATH to its root and run this file by path.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import time

import cemm_grounded
from cemm_grounded import Engine, Form, Ref, atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import decode, encode


INPUTS = Path(__file__).with_name('nucleus51_inputs.json')
FROZEN_INPUTS = '5573a7e82a8ee0d9e68e2ea371d3cc74013a5aff3579a32287da4130b3a4389f'
WORD = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)*")


def digest(data):
    return sha256(data).hexdigest()


def runtime_hashes():
    source_dir = Path(cemm_grounded.__file__).resolve().parent
    return {p.name: digest(p.read_bytes()) for p in sorted(source_dir.iterdir())
            if p.suffix in {'.py', '.json'}}


def masked_text(case, substitutions):
    def replace(match):
        surface = match.group()
        value = substitutions.get(surface.casefold())
        if value is None:
            return surface
        return value.capitalize() if surface[0].isupper() else value

    return WORD.sub(replace, case['text'])


def label(engine, value):
    if isinstance(value, str):
        return value.casefold()
    if not isinstance(value, dict) or value.get('type') != 'Ref':
        return None
    ref = Ref(value['name'], value['sort'])
    ent = engine.w.entities.get(ref)
    return ((ent.display or ent.label) if ent else ref.name).casefold()


def positive_atoms(meaning):
    if meaning.get('type') == 'Atom':
        yield meaning
    elif meaning.get('op') in {'past', 'and', 'before', 'after', 'while', 'during'}:
        for argument in meaning['args']:
            yield from positive_atoms(argument)


def target(engine, meaning, case):
    return [item for item in positive_atoms(meaning)
            if item['predicate'] in case['predicates']
            and label(engine, dict(item['roles']).get('subject')) == case['subject']]


def object_match(engine, atoms, options):
    return any(label(engine, dict(item['roles']).get('object')) in options for item in atoms)


def proof(engine, answer):
    trace = answer.get('trace', {}).values()
    return {
        'status': answer['status'],
        'verified': bool(engine.verify(answer)),
        'fragment_verified': bool(engine.verify_support(answer)),
        'trace_steps': sorted({t['step'] for t in trace}),
        'trace_inputs': sorted({t['input'] for t in trace}),
    }


def scored_source(engine, case, source_ids):
    matches = []
    gaps = []
    statuses = []
    for source in engine.grounding_report()['sources']:
        if source['input'] not in source_ids:
            continue
        statuses.append(source['status'])
        gaps.extend(g['reason'] for g in source['gaps'])
        for claim in source['claims'] + source['recovered_claims']:
            meaning = claim['meaning']
            atoms = target(engine, meaning, case)
            if not atoms:
                continue
            answer = engine.ask_meaning(decode(meaning))
            cert = proof(engine, answer)
            proved = (cert['status'] == 'supported' and cert['verified']
                      and source['input'] in cert['trace_inputs'])
            matches.append(dict(meaning=meaning, proof=cert, proved=proved,
                                object_match=object_match(engine, atoms, case.get('object', []))))
    return dict(proved=any(m['proved'] for m in matches),
                object_proved=any(m['proved'] and m['object_match'] for m in matches),
                matches=matches, source_status=statuses, gap_reasons=gaps)


def scored_name(engine, case, question):
    answer = engine.ask(question)
    rows = answer.get('candidate_definitions', [])
    unbound = not answer.get('bindings') and not engine.verify(answer)
    options = []
    for row in rows:
        atoms = target(engine, row['meaning'], case)
        options.append(dict(meaning=row['meaning'], matches=bool(atoms),
                            object_match=object_match(engine, atoms, case.get('object', []))))
    return dict(candidate=unbound and any(o['matches'] for o in options),
                object_candidate=unbound and any(o['object_match'] for o in options),
                confirmed=answer['status'] == 'supported' and engine.verify(answer),
                status=answer['status'], options=options)


def glossary(engine, defined, gloss):
    text = f'To {defined} means to {gloss}.'
    receipt = engine.acquire_support([{'id': 'dictionary', 'text': text}])
    return dict(text=text, action_attempts=receipt['action_attempts'])


def prose_condition(case, substitutions, evidence, protocol):
    text = masked_text(case, substitutions)
    defined = case['opaque_lemma'] if evidence == 'matched' else protocol['distractor_lemma']
    with Engine(diagnostics=False) as e:
        coverage = source_coverage(e.w, text)
        e.read(text)
        source_ids = {r['id'] for r in e.records}
        source_gloss = glossary(e, defined, case['lemma']) if evidence != 'none' else None
        source = scored_source(e, case, source_ids)

    # The unmodified naming cue immediately follows the passage, even when a
    # later gloss is supplied. It cannot change the independent source score.
    with Engine(diagnostics=False) as e:
        e.read(text)
        e.read(protocol['naming_prompt'])
        name_gloss = glossary(e, defined, case['lemma']) if evidence != 'none' else None
        name = scored_name(e, case, protocol['naming_question'])
    return dict(input=text, masked=len(substitutions), content=len(case['content']),
                seed_coverage={k: v for k, v in coverage.items() if k != 'words'},
                source=source, naming=name, source_gloss=source_gloss, naming_gloss=name_gloss)


def score_prose(data):
    groups = [('clean', {}, 'none'), ('visible', 'visible', 'none'),
              ('hidden', 'hidden', 'none'), ('matched', 'hidden', 'matched'),
              ('unrelated', 'hidden', 'unrelated')]
    rows = []
    for case in data['prose']:
        content = set(case['content'])
        for variant in ('visible', 'hidden'):
            mask = case[variant]
            valid = (mask.keys() <= content and case['subject'] not in mask
                     and .5 <= len(mask) / len(content) <= .8
                     and (case['verb'] in mask) == (variant == 'hidden'))
            if not valid:
                raise ValueError(f'Invalid mask in {case["id"]}: {variant}')
        conditions = {}
        for group, mask, evidence in groups:
            substitutions = case[mask] if mask else {}
            conditions[group] = prose_condition(case, substitutions, evidence, data['protocol'])
        rows.append(dict(case=case['id'], source_url=case['url'], conditions=conditions))
    summary = {}
    for group, _, _ in groups:
        values = [r['conditions'][group] for r in rows]
        seed_known = sum(r['seed_coverage']['available_nonfunction_words'] for r in values)
        seed_total = sum(r['seed_coverage']['nonfunction_words'] for r in values)
        summary[group] = dict(sentences=len(values), proved=sum(v['source']['proved'] for v in values),
                              tentative=sum(v['naming']['candidate'] for v in values),
                              named_confirmed=sum(v['naming']['confirmed'] for v in values),
                              subject_relation_object_proved=sum(v['source']['object_proved'] for v in values),
                              subject_relation_object_candidate=sum(v['naming']['object_candidate'] for v in values),
                              transitive_targets=sum('object' in case for case in data['prose']),
                              seed_available_nonfunction=seed_known, seed_nonfunction=seed_total)
    return dict(summary=summary, rows=rows)


def role_ref(engine, name):
    found = [r for r, entity in engine.w.entities.items()
             if name in {entity.label.casefold(), (entity.display or '').casefold()}
             and not entity.provisional]
    if len(found) != 1:
        raise ValueError(f'Control setup did not establish the named participant {name}.')
    return found[0]


def control_probe(engine, query, original):
    cert = proof(engine, engine.ask_meaning(query))
    source = original in cert['trace_inputs']
    return dict(query=encode(query), **cert, original_in_proof=source,
                proved=cert['status'] == 'supported' and cert['verified'] and source,
                supported_positive=cert['status'] in {'supported', 'conflict'} and cert['fragment_verified'])


def score_controls(data):
    case = data['controls']
    experiments = [
        ('stated', 'factual', None, None, 'open'),
        ('conditional', 'conditional', None, None, 'conditional'),
        ('opaque_none', 'opaque', None, None, None),
        ('opaque_unrelated', 'opaque', data['protocol']['distractor_lemma'], 'open', None),
        ('opaque_open', 'opaque', case['opaque_lemma'], 'open', 'open'),
        ('opaque_close', 'opaque', case['opaque_lemma'], 'close', 'close'),
    ]
    rows = []
    for name, field, word, gloss, expected in experiments:
        with Engine(diagnostics=False) as e:
            for sentence in case['context']:
                e.read(sentence)
            actor = role_ref(e, case['actor'])
            other = role_ref(e, case['alternate'])
            obj = role_ref(e, case['object'])
            e.read(case[field])
            original = e.records[-1]['id']
            receipt = glossary(e, word, gloss) if word else None
            opened = atom('open', subject=actor, object=obj)
            state = atom('state', subject=obj, dimension='open', value=True)
            queries = dict(open=opened, close=atom('close', subject=actor, object=obj),
                           wrong_actor_open=atom('open', subject=other, object=obj),
                           wrong_actor_close=atom('close', subject=other, object=obj))
            if field == 'conditional':
                queries.update(conditional=Form('if', (opened, state)), consequent=state)
            scores = {key: control_probe(e, q, original) for key, q in queries.items()}
            false_keys = [k for k in queries if k != expected]
            unsupported = [k for k in false_keys if scores[k]['supported_positive']]
            passed = (expected is None or scores[expected]['proved']) and not unsupported
            rows.append(dict(arm=name, expected=expected, text=case[field], gloss=receipt,
                             queries=scores, false_probes=len(false_keys), false_positive=unsupported,
                             events=len(e.w.events), passed=passed))
    return dict(summary=dict(arms=len(rows), passed=sum(r['passed'] for r in rows),
                             expected_proofs=sum(r['expected'] is not None for r in rows),
                             positive_proved=sum(r['queries'][r['expected']]['proved']
                                                 for r in rows if r['expected'] is not None),
                             false_probes=sum(r['false_probes'] for r in rows),
                             false_confirmed=sum(len(r['false_positive']) for r in rows)), rows=rows)


def read_stories(data):
    stories = []
    for line in data.decode('utf-8').splitlines():
        raw_id, text = line.split(' ', 1)
        line_id = int(raw_id)
        if line_id == 1:
            stories.append([])
        stories[-1].append((line_id, text))
    if len(stories) != 200 or any(sum('\t' in t for _, t in s) != 5 for s in stories):
        raise ValueError('Unexpected bAbI story counts.')
    return stories


def score_location(story_id, records):
    ordinal = 2 + ((story_id - 1) % 4)
    prior_questions = 0
    facts = []
    for line_id, text in records:
        if '\t' not in text:
            facts.append((line_id, text))
            continue
        prior_questions += 1
        if prior_questions == ordinal:
            question, expected, support = text.split('\t')
            break
    support = [int(i) for i in support.split()]
    actor = question.strip().removeprefix('Where is ').removesuffix('?')
    mentions = [(line_id, text.rstrip('.').rsplit(' ', 1)[-1]) for line_id, text in facts
                if text.startswith(actor + ' ')]
    if not mentions or mentions[-1] != (support[-1], expected):
        raise ValueError(f'Unrecognized location annotation for story {story_id}.')
    previous = [place for _, place in mentions[:-1]]
    steps = {}
    with Engine(chronological=True, diagnostics=False) as e:
        for line_id, text in facts:
            e.read(text)
            steps[line_id] = e.w.step
        answer = e.ask(question)
        cert = proof(e, answer)
        bindings = answer.get('bindings', [])
        labels = [label(e, next(iter(b.values()))) if len(b) == 1 else None for b in bindings]
        verified = cert['status'] == 'supported' and cert['verified']
        annotation_in_proof = all(steps[i] in cert['trace_steps'] for i in support)
        exact = labels == [expected]
        wrong = any(lab is not None and lab != expected for lab in labels)
        passed = exact and verified and annotation_in_proof
        if passed:
            result = 'proved_exact'
        elif wrong and verified:
            result = 'proved_wrong'
        elif exact:
            result = 'exact_without_required_proof'
        elif wrong:
            result = 'wrong_without_complete_proof'
        elif not labels:
            result = 'no_binding'
        else:
            result = 'other_bindings'
        return dict(story=story_id, question_ordinal=ordinal, question=question.strip(),
                    facts=dict(facts), expected=expected, support=support, expected_steps=[steps[i] for i in support],
                    prior_places=previous, changed=any(p != expected for p in previous), labels=labels,
                    **cert, annotation_in_proof=annotation_in_proof, outcome=result,
                    stale_proved=verified and any(p in previous and p != expected for p in labels),
                    query_gap=answer.get('query_gap'), read_gaps=[g['reason'] for g in e.w.gaps])


def score_locations(data):
    stories = read_stories(data)
    old_ids = sorted(random.Random(44017).sample(range(1, 201), 32))
    rows = [score_location(story_id, episode) for story_id, episode in enumerate(stories, 1)
            if story_id not in old_ids]
    changed = [r for r in rows if r['changed']]
    return dict(summary=dict(population=len(stories), tested=len(rows),
                             outcomes=dict(Counter(r['outcome'] for r in rows)),
                             changed=len(changed), changed_outcomes=dict(Counter(r['outcome'] for r in changed)),
                             stale_proved=sum(r['stale_proved'] for r in rows),
                             ordinals=dict(Counter(r['question_ordinal'] for r in rows))),
                excluded_story_ids=old_ids, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--suite', choices=['all', 'prose', 'controls', 'locations'], default='all')
    args = parser.parse_args()
    frozen = INPUTS.read_bytes()
    if digest(frozen) != FROZEN_INPUTS:
        parser.error('Frozen probe inputs changed.')
    cases = json.loads(frozen)
    b_abi = args.dataset.read_bytes()
    data_sha = digest(b_abi)
    if data_sha != cases['protocol']['dataset_sha256']:
        parser.error('The bAbI input does not match the pinned English 1k Task 1 test file.')
    runtime = runtime_hashes()
    result = dict(profile=Engine.PROFILE, runtime_sha256=runtime, inputs_sha256=digest(frozen),
                  evaluator_sha256=digest(Path(__file__).read_bytes()), dataset_sha256=data_sha)
    for name, run, inputs in [('prose', score_prose, cases), ('controls', score_controls, cases),
                              ('locations', score_locations, b_abi)]:
        if args.suite in ('all', name):
            start = time.perf_counter()
            result[name] = run(inputs)
            result[name]['elapsed_seconds'] = round(time.perf_counter() - start, 3)
            print(name, json.dumps(result[name]['summary']), flush=True)
    if runtime_hashes() != runtime:
        raise RuntimeError('Runtime changed during the evaluation.')
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
