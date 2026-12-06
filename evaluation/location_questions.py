"""Score held-out English bAbI Task 1 questions and their supporting sentences."""
import argparse
import hashlib
import json
import random
from pathlib import Path

from cemm_grounded import Engine, Ref


DATA_SHA256 = '55acf66cef2f6d798e2aa1d056e1ec8f24e910ea9215b639450574321132959b'
SAMPLE_SEED = 44017


def first_questions(data):
    stories = []
    facts = []
    answered = False
    for line in data.decode('utf-8').splitlines():
        number, text = line.split(' ', 1)
        if number == '1':
            facts = []
            answered = False
        if answered:
            continue
        if '\t' not in text:
            facts.append((int(number), text))
            continue
        question, expected, support = text.split('\t')
        stories.append((len(stories) + 1, facts, question, expected, [int(i) for i in support.split()]))
        answered = True
    return stories


def answer_label(engine, answer):
    rows = answer.get('bindings', [])
    if len(rows) != 1 or len(rows[0]) != 1:
        return None
    value, = rows[0].values()
    if isinstance(value, str):
        return value.casefold()
    if isinstance(value, dict) and value.get('type') == 'Ref':
        ref = Ref(value['name'], value['sort'])
        entity = engine.w.entities.get(ref)
        return (entity.label if entity else ref.name).casefold()
    return None


def score(story):
    number, facts, question, expected, support = story
    row = dict(story=number, facts=dict(facts), question=question, expected=expected, support=support)
    with Engine(chronological=True) as engine:
        steps = {}
        for line_id, sentence in facts:
            engine.read(sentence)
            steps[line_id] = engine.w.step
        answer = engine.ask(question)
        label = answer_label(engine, answer)
        trace_steps = sorted({entry['step'] for entry in answer.get('trace', {}).values()})
        verified = engine.verify(answer)
        row.update(actual=engine.render(answer), label=label, status=answer['status'],
                   verified=verified, trace_steps=trace_steps, query_gap=answer.get('query_gap'),
                   passed=(label == expected and answer['status'] == 'supported' and verified
                           and all(steps[i] in trace_steps for i in support)))
        row['gaps'] = []
        for gap in engine.w.gaps:
            trace = engine.decoding_trace(gap['input']) or {}
            event = next((ev for ev in reversed(trace.get('events', []))
                          if ev.get('reason') == gap['reason'] and ev.get('origin')), {})
            row['gaps'].append(dict(text=gap['text'], reason=gap['reason'],
                                    span=event.get('span'), origin=event.get('origin')))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = args.dataset.read_bytes()
    if hashlib.sha256(data).hexdigest() != DATA_SHA256:
        parser.error('Expected the English 1k bAbI v1.2 Task 1 test file.')
    stories = first_questions(data)
    sample = random.Random(SAMPLE_SEED).sample(stories, 32)
    rows = [score(story) for story in sorted(sample)]
    result = dict(profile=Engine.PROFILE, dataset_sha256=DATA_SHA256, seed=SAMPLE_SEED,
                  population=len(stories), passed=sum(row['passed'] for row in rows), rows=rows)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(f"{result['passed']}/{len(rows)} verified locations")


if __name__ == '__main__':
    main()
