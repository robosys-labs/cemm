"""Nucleus regressions: candidate choice, operand scope and decode evidence.

These assert retained meaning and safety properties. They do not reward a
specific error string for prose whose full semantics is still unsupported.
"""
import copy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine, Form, Gap, Ref, atom
from cemm_grounded.grounding import atoms, constraints, select_interpretation
from cemm_grounded.inspection import source_coverage
from cemm_grounded.reasoning import semantic_key


K = lambda label: Ref(label, 'kind')


def source_claims(engine):
    return [n for trace, (n, _) in engine.w.claims.items()
            if engine.w.traces[trace].rule == 'source_meaning']


def sound_support(engine, meaning):
    answer = engine.ask_meaning(meaning)
    return answer['status'] in {'supported', 'conflict'} and answer['proof_verified']


class NucleusMeaning(unittest.TestCase):
    def assert_source_meaning(self, engine, meaning):
        self.assertIn(semantic_key(meaning),
                      {semantic_key(n) for n in source_claims(engine)})
        self.assertTrue(engine.verify(engine.ask_meaning(meaning)))

    def test_failed_command_candidate_does_not_block_noun_statement(self):
        with Engine() as engine:
            engine.read('Heat is energy.')
            self.assert_source_meaning(engine, atom('isa', subject=K('heat'), kind=K('energy')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)
            self.assertFalse(any(isinstance(n, Form) and n.op == 'request'
                                 for n in source_claims(engine)))

    def test_generic_arguments_do_not_create_concrete_witnesses(self):
        with Engine() as engine:
            engine.read('A person opens a door.')
            self.assertTrue(any(a.predicate == 'open'
                                for n in source_claims(engine) for a in atoms(n)))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)
            self.assertFalse(engine.w.gaps)

    def test_valid_command_keeps_request_force_without_execution(self):
        with Engine() as engine:
            engine.read('Heat water.', addressee='Ada')
            self.assertTrue(any(isinstance(n, Form) and n.op == 'request'
                                and any(a.predicate == 'heat' for a in atoms(n))
                                for n in source_claims(engine)))
            self.assertFalse(engine.w.gaps)
            self.assertFalse(engine.w.events)
            self.assertFalse(sound_support(engine, atom('state', subject=K('water'), dimension='hot', value=True)))

    def test_generic_negative_keeps_scope_without_concrete_witnesses(self):
        with Engine() as engine:
            engine.read('A person does not open a door.')
            meanings = source_claims(engine)
            self.assertTrue(meanings)
            self.assertTrue(any(isinstance(n, Form) and n.op == 'not' for n in meanings))
            opening = [a for n in meanings for a in atoms(n) if a.predicate == 'open']
            self.assertTrue(opening)
            self.assertTrue(all(dict(a.roles)['subject'] == K('person') for a in opening))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)
            self.assertFalse(sound_support(engine, atom('open', subject=K('person'), object=K('door'))))

    def test_generic_relation_reuses_explicit_named_or_definite_identity(self):
        for target in ('Gate', 'the door'):
            with self.subTest(target=target), Engine() as engine:
                door = engine.introduce('Gate', 'door')
                engine.read(f'A person opens {target}.')
                self.assert_source_meaning(engine, atom('open', subject=K('person'), object=door))
                self.assertEqual(set(engine.w.entities), {door})
                self.assertFalse(engine.w.events)

    def test_modifier_is_owned_by_structured_subject(self):
        with Engine() as engine:
            text = 'Cold air travels through space.'
            self.assertEqual(source_coverage(engine.w, text)['available_pct'], 100)
            engine.read(text)
            bearer = atom('state_restriction', subject=K('air'),
                          condition=atom('state', subject=K('air'), dimension='cold', value=True))
            self.assert_source_meaning(engine, atom('motion', subject=bearer, route=K('space')))
            self.assertFalse(sound_support(engine, atom('state', subject=K('air'), dimension='cold', value=True)))
            self.assertFalse(any(q['kind'] == 'action' and q.get('surface') == 'air'
                                 for q in engine.clarifications()))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_phase_descriptor_is_owned_by_structured_subject(self):
        with Engine() as engine:
            engine.read('Water vapor travels through space.')
            bearer = atom('physical_form', subject=K('water'), form=Ref('gas', 'phase'))
            self.assert_source_meaning(engine, atom('motion', subject=bearer, route=K('space')))
            self.assertFalse(sound_support(engine, atom('state', subject=K('water'), dimension='phase', value=Ref('gas', 'phase'))))
            self.assertFalse(any(q['kind'] == 'action' and q.get('surface') == 'vapor'
                                 for q in engine.clarifications()))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_scope_guards_do_not_promote_bare_relations(self):
        cold = atom('state', subject=K('water'), dimension='cold', value=True)
        hot = atom('state', subject=K('ice'), dimension='hot', value=True)
        for text in ('Water is cold or ice is hot.',
                     'If water is cold, ice is hot.'):
            with self.subTest(text=text), Engine() as engine:
                engine.read(text)
                self.assertFalse(sound_support(engine, cold))
                self.assertFalse(sound_support(engine, hot))
                self.assertFalse(engine.w.events)
        with Engine() as engine:
            engine.read('A person might open a door.')
            self.assertFalse(sound_support(engine, atom('open', subject=K('person'), object=K('door'))))
            self.assertFalse(engine.w.events)
            self.assertFalse(engine.w.entities)

    def test_real_ordered_event_keeps_concrete_arguments(self):
        with Engine(chronological=True) as engine:
            engine.read('A person opened a door.')
            self.assertEqual(len(engine.w.events), 1)
            self.assertEqual({e.kind for e in engine.w.entities.values()}, {'person', 'door'})
            self.assertTrue(engine.verify(engine.ask('Is the door open?')))


class CandidateCommitment(unittest.TestCase):
    def select(self, world, candidates, errors=()):
        return select_interpretation(world, candidates, errors,
                                     missing='no_interpretation', ambiguous='ambiguous_interpretation')

    def test_distinct_viable_meanings_remain_ambiguous_in_both_orders(self):
        meanings = [atom(predicate, subject=K('person'), object=K('door'))
                    for predicate in ('open', 'close')]
        for order in (meanings, list(reversed(meanings))):
            with self.subTest(order=[n.predicate for n in order]), Engine() as engine:
                self.assertTrue(all(constraints(engine.w, n) for n in order))
                before = copy.deepcopy(engine.w.__dict__)
                with self.assertRaises(Gap) as raised:
                    self.select(engine.w, [(n, False, engine.w.fork()) for n in order])
                self.assertEqual(raised.exception.detail.get('resolution_status'), 'ambiguous')
                self.assertEqual(before, engine.w.__dict__)

    def test_same_meaning_with_different_commitments_is_not_equivalent(self):
        meaning = atom('state', subject=K('water'), dimension='cold', value=True)
        for difference in ('entity', 'state', 'trace_phase'):
            for reverse in (False, True):
                with self.subTest(difference=difference, reverse=reverse), Engine() as engine:
                    door = engine.introduce('Gate', 'door')
                    first, second = engine.w.fork(), engine.w.fork()
                    if difference == 'entity':
                        second.introduce('extra', 'box', text='speculative identity')
                    elif difference == 'state':
                        trace = second.trace('speculative state', 'source_meaning')
                        second.set_slot(door, 'open', True, trace)
                    else:
                        trace = second.entities[door].introduction
                        second.traces[trace] = replace(second.traces[trace], phase=second.traces[trace].phase+1)
                    candidates = [(meaning, False, first), (meaning, False, second)]
                    if reverse:
                        candidates.reverse()
                    before = copy.deepcopy(engine.w.__dict__)
                    with self.assertRaises(Gap) as raised:
                        self.select(engine.w, candidates)
                    self.assertFalse(raised.exception.detail['commitments_equivalent'])
                    self.assertEqual(before, engine.w.__dict__)

    def test_nested_unresolved_search_cannot_be_discarded_for_one_success(self):
        meaning = atom('state', subject=K('water'), dimension='cold', value=True)
        for status in ('ambiguous', 'exhausted'):
            with self.subTest(status=status), Engine() as engine:
                blocked = Gap('nested_resolution', {'resolution_status': status})
                before = copy.deepcopy(engine.w.__dict__)
                with self.assertRaises(Gap) as raised:
                    self.select(engine.w, [(meaning, False, engine.w.fork())], [blocked])
                self.assertIs(raised.exception, blocked)
                self.assertEqual(before, engine.w.__dict__)


class DecodingEvidence(unittest.TestCase):
    def test_trace_links_exact_source_and_survives_read_only_queries(self):
        with Engine() as engine:
            text = 'Water is very blarpy, and ice is cold.'
            engine.read(text)
            input_id = engine.records[0]['id']
            before = engine.decoding_trace(input_id)
            self.assertEqual(before['input'], input_id)
            self.assertEqual(before['text'], text)
            self.assertTrue(before['events'])
            ids = {event['id'] for event in before['events']}
            for event in before['events']:
                if event['parent'] is not None:
                    self.assertIn(event['parent'], ids)
                for dependency in event.get('caused_by', []):
                    self.assertIn(dependency, ids)
                for span in event.get('spans', []):
                    self.assertEqual(len(span), 2)
                    self.assertTrue(0 <= span[0] < span[1] <= len(text), span)
                if event['span_origin'] == 'exact':
                    self.assertTrue(event['spans'])
            alignment = before['word_integration']
            self.assertFalse(alignment['certifies_contextual_correctness'])
            self.assertEqual(alignment['word_count'], len(alignment['words']))
            self.assertEqual(alignment['integrated_words'], sum(w['integrated'] for w in alignment['words']))
            for word in alignment['words']:
                self.assertEqual(text[word['span'][0]:word['span'][1]], word['word'])
                if word['integrated']:
                    self.assertTrue(word['available'])
                    self.assertTrue(word['events'])
                    self.assertTrue(set(word['events']) <= ids)
            self.assertFalse(next(w for w in alignment['words'] if w['word'] == 'blarpy')['integrated'])
            revision = engine.seq
            engine.grounding_report()
            engine.ask_meaning(atom('state', subject=K('ice'), dimension='cold', value=True))
            self.assertEqual(revision, engine.seq)
            self.assertEqual(before, engine.decoding_trace(input_id))
            changed = copy.deepcopy(before)
            changed['events'].clear()
            self.assertNotEqual(changed, engine.decoding_trace(input_id))

    def test_trace_reopen_and_unknown_verb_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'episode.sqlite'
            with Engine(db) as engine:
                engine.read('Water glazzes toward the shore.')
                input_id = engine.records[0]['id']
                initial = engine.decoding_trace(input_id)
                self.assertFalse(source_claims(engine))
            with Engine(db) as engine:
                self.assertEqual(initial, engine.decoding_trace(input_id))
                question = next(q for q in engine.clarifications() if q['kind'] == 'action')
                engine.respond(question, {'definition': 'glazzes means travels'})
                meaning = atom('motion', subject=K('water'), toward=K('shore'))
                self.assertTrue(engine.verify(engine.ask_meaning(meaning)))
                after = engine.decoding_trace(input_id)
                self.assertNotEqual(initial, after)
                self.assertTrue(after['source_claims'])
                engine.withdraw_lesson('glazzes')
                self.assertFalse(source_claims(engine))
                self.assertFalse(sound_support(engine, meaning))


if __name__ == '__main__':
    unittest.main()
