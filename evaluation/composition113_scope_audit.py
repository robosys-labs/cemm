"""Independent, repair-time scope audit; separate from the frozen breadth set.

Native propositions and returned bindings are checked directly. Source traces
cannot count as returned values, and partial descriptions cannot count as
grounded assertions. This is an authored diagnostic, not a blind benchmark.
"""
import argparse
import hashlib
import json
from pathlib import Path

import cemm_grounded
from cemm_grounded import Engine, Ref, Var, Number, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode, decode


def supported(answer):
    return answer.get('status') == 'supported' or (
        answer.get('status') == 'probable' and answer.get('answer_status') == 'supported')


def returned_values(answer):
    rows = answer.get('bindings') or answer.get('native_answer', {}).get('bindings') or []
    return [decode(value) for row in rows for key, value in row.items()
            if not key.startswith('@')]


def native_nodes(value):
    if isinstance(value, dict):
        if value.get('type') in {'Atom', 'Form'}:
            yield decode(value)
        for child in value.values():
            yield from native_nodes(child)
    elif isinstance(value, (tuple, list)):
        for child in value:
            yield from native_nodes(child)


def positive_parts(node):
    if isinstance(node, Form) and node.op == 'and':
        for child in node.args:
            yield from positive_parts(child)
    elif getattr(node, 'predicate', None) == 'qualified' and dict(node.roles).get('occurrence') is False:
        yield from positive_parts(dict(node.roles)['content'])
    else:
        yield node


def source_ref(result, label):
    exact = [r for r, e in result['scene_base'].entities.items() if e.label == label]
    if len(exact) != 1:
        raise ValueError('audit_identity_unresolved:' + label)
    return exact[0]


def execute(output):
    runtime = Path(cemm_grounded.__file__).parent
    def hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(runtime.glob('*.py'))}
    report = {'scope': __doc__, 'runtime_directory': str(runtime),
              'runtime_before': hashes(), 'observations': []}
    rows = report['observations']

    def record(label, passed, **data):
        rows.append({'id': label, 'passed': bool(passed), **encode(data)})

    def reading(engine, text):
        source = ContinuousMeaning(engine, situated=True, incremental=True)
        result = source.append(text)
        return source, result

    with Engine(diagnostics=False) as engine:
        initial_claims = len(engine.w.claims)
        for name, text in (
            ('or', 'Examples of a device include a lorbit or a velpin.'),
            ('mixed', 'Examples of a device include a lorbit and a velpin or a torlun.'),
        ):
            source, result = reading(engine, text)
            answers = [source.ask_meaning(atom('isa', subject=Ref(member, 'kind'),
                                                kind=Ref('device', 'kind')))
                       for member in ('lorbit', 'velpin', 'torlun')]
            record('example_' + name + '_no_branch_assertion',
                   all(not supported(a) for a in answers), text=text, answers=answers)
            if name == 'or':
                roots = [item['content'] for unit in result['units'] for item in unit['alternatives']
                         if item['provider'] == 'native_graph']
                record('example_or_retained', any(isinstance(n, Form) and n.op == 'or'
                                                 for n in native_nodes(roots)), roots=roots)

        # Measure readout is source-relative even when a property/unit has no
        # ground meaning. Each owning scope must survive the readout boundary.
        query = atom('unresolved_property', subject=Var('owner', 'any'),
                     surface='zorp', value=Var('answer', 'any'))
        for name, statement in (
            ('past', 'The zorp of the box was 9 quarns.'),
            ('negative', 'The zorp of the box is not 9 quarns.'),
            ('possible', 'The zorp of the box might be 9 quarns.'),
            ('conditional', 'If the zorp of the box is 9 quarns, water is warm.'),
            ('quoted', 'Mira says, "The zorp of the box is 9 quarns."'),
        ):
            source, _ = reading(engine, 'A box is blue. ' + statement)
            answer = source.ask_meaning(query)
            record('measurement_' + name + '_no_naked_value',
                   answer['status'] == 'unknown' and not returned_values(answer),
                   text=statement, answer=answer)

        source, result = reading(engine,
            'A box is blue. The zorp of the box is 9 quarns. The zorp of the box is 11 quarns.')
        box = source_ref(result, 'box')
        owned = atom('unresolved_property', subject=box, surface='zorp', value=Var('answer', 'any'))
        answer = source.ask_meaning(owned)
        record('measurements_competing_values_remain_partial',
               answer.get('status') in {'partial_description', 'conflict'} and
               set(returned_values(answer)) == {Number(9, 'quarns'), Number(11, 'quarns')} and
               not answer.get('support_verified') and not answer.get('committed') and
               answer.get('ambiguous'), answer=answer)

        source, result = reading(engine,
            'A box is blue. The zorp of the box is 9 quarns. The zorp of the box is not 9 quarns.')
        owned = atom('unresolved_property', subject=source_ref(result, 'box'),
                     surface='zorp', value=Var('answer', 'any'))
        answer = source.ask_meaning(owned)
        record('measurement_opposition_visible', answer.get('status') == 'conflict' and
               answer.get('conflicting_descriptions') and not answer.get('support_verified'), answer=answer)

        source, result = reading(engine,
            'A box is blue. The zorp of the box is 9 quarns (4 meters).')
        owned = atom('unresolved_property', subject=source_ref(result, 'box'),
                     surface='zorp', value=Var('answer', 'any'))
        answer = source.ask_meaning(owned)
        conversion = source.ask_meaning(atom('equal', left=Number(9, 'quarns'), right=Number(4, 'm')))
        record('alternate_measure_not_conversion',
               returned_values(answer) == [Number(9, 'quarns')] and
               conversion['status'] == 'unknown' and 'quarns' not in engine.w.seed['quantity_surfaces'],
               answer=answer, conversion=conversion)

        source, result = reading(engine,
            'A box is 7 kilograms in mass. The box is 11 zelts in mass.')
        box = source_ref(result, 'box')
        answer = source.converse('What is the mass of the box?')
        raw = source.ask_meaning(atom('unresolved_property', subject=box,
                                     surface='mass', value=Var('answer', 'any')))
        converted = source.ask_meaning(atom('state', subject=box, dimension='mass',
                                           value=Number(11, 'kg')))
        record('typed_and_raw_measurement_both_remain_addressable',
               Number(7, 'kg') in returned_values(answer) and
               returned_values(raw) == [Number(11, 'zelts')] and
               raw['status'] == 'partial_description' and not supported(converted) and
               'zelts' not in engine.w.seed['quantity_surfaces'],
               answer=answer, raw=raw, converted=converted)

        source, result = reading(engine,
            'A norvel is blue. A sensor is cold. The norvel calibrates the sensor.')
        norvel, sensor = source_ref(result, 'norvel'), source_ref(result, 'sensor')
        action = atom('unresolved_action', surface='calibrate', subject=norvel, object=sensor)
        answer = source.ask_meaning(action)
        strict = source.ask_meaning(action, mode='strict')
        guessed = source.ask_meaning(atom('check', subject=norvel, object=sensor))
        record('regular_inflection_stays_partial',
               answer['status'] == 'partial_description' and answer.get('matches_description') is True and
               not answer.get('support_verified') and strict['status'] == 'unknown' and
               guessed['status'] == 'unknown', answer=answer, strict=strict, guessed=guessed)

        source, result = reading(engine,
            'A norvel is blue. A sensor is cold. The norvel does not calibrate the sensor.')
        norvel, sensor = source_ref(result, 'norvel'), source_ref(result, 'sensor')
        answer = source.ask_meaning(atom('unresolved_action', surface='calibrate', subject=norvel, object=sensor))
        record('opaque_negative_not_positive_description',
               not supported(answer) and not (answer.get('status') == 'partial_description' and
                                              answer.get('matches_description') is True), answer=answer)

        # Review-time counterexamples: nominal adjectives remain asserted
        # while the numeric predicate is negated, including an opaque numeric
        # annotation. Inspect native ownership, not merely an abstention.
        for label, text, predicate, value in (
            ('opaque', 'The blue, metal container is not 9 quarns in zorp.',
             'unresolved_property', Number(9, 'quarns')),
            ('typed_annotation', 'The blue, metal container is not 7 kilograms (11 zelts) in mass.',
             'state', Number(7, 'kg')),
        ):
            source, result = reading(engine, text)
            roots = [decode(item['content']) for unit in result['units'] for item in unit['alternatives']
                     if item['provider'] == 'native_graph']
            parts = [part for root in roots for part in positive_parts(root)]
            blues = [dict(n.roles) for n in parts if getattr(n, 'predicate', None) == 'state' and
                     dict(n.roles).get('value') == Ref('blue', 'color')]
            negatives = [dict(n.args[0].roles) for n in parts if isinstance(n, Form) and n.op == 'not' and
                         len(n.args) == 1 and getattr(n.args[0], 'predicate', None) == predicate and
                         dict(n.args[0].roles).get('value') == value]
            leaked = [n for n in parts if getattr(n, 'predicate', None) == predicate and
                      dict(n.roles).get('value') == value]
            record('negative_measurement_keeps_nominal_' + label,
                   any(b.get('subject') == n.get('subject') for b in blues for n in negatives) and not leaked,
                   text=text, native_roots=roots)

        for connector in ('When', 'While', 'As'):
            text = connector + ' a door is closed, water is warm.'
            source, _ = reading(engine, text)
            condition = source.ask_meaning(Form('not', (atom('state', subject=Ref('door', 'kind'),
                                                             dimension='open', value=True),)))
            matrix = source.converse('Is water warm?')
            record('present_temporal_' + connector.lower() + '_not_past_fact',
                   condition['status'] == 'unknown' and matrix['status'] == 'unknown',
                   text=text, condition=condition, matrix=matrix)

        first, first_result = reading(engine, 'A box is blue. The zorp of the box is 9 quarns.')
        second, second_result = reading(engine, 'A box is blue.')
        first_ref, second_ref = source_ref(first_result, 'box'), source_ref(second_result, 'box')
        local = second.ask_meaning(atom('unresolved_property', subject=second_ref,
                                       surface='zorp', value=Var('answer', 'any')))
        record('independent_source_isolation', first_ref != second_ref and local['status'] == 'unknown',
               first_ref=first_ref, second_ref=second_ref, answer=local)
        record('no_external_truth_or_event_promotion', len(engine.w.claims) == initial_claims and
               not engine.w.entities and not engine.w.events,
               claim_delta=len(engine.w.claims) - initial_claims,
               entities=len(engine.w.entities), events=len(engine.w.events))

    report['runtime_after'] = hashes()
    report['runtime_stable'] = report['runtime_before'] == report['runtime_after']
    report['summary'] = {'passed': sum(row['passed'] for row in rows), 'total': len(rows)}
    Path(output).write_text(json.dumps(encode(report), indent=2, ensure_ascii=False) + '\n')
    for row in rows:
        print(row['id'], 'PASS' if row['passed'] else 'FAIL')
    print(report['summary'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    execute(parser.parse_args().output)
