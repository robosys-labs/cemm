import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cemm_grounded import Engine, Form, Number, Ref, atom, verify_transitions
from cemm_grounded.collections import balance_slot
from cemm_grounded.measurements import constraint, measured
from cemm_grounded.situations import qualified


class CountEvidenceHistory(unittest.TestCase):
    def test_competing_reports_and_retraction(self):
        with Engine(chronological=True) as engine:
            engine.read('Ina has 4 shells. Ora has 2 shells. Ina has 7 shells.')
            query = 'How many shells does Ina have?'
            result = engine.ask(query)
            self.assertEqual(result['status'], 'unknown')
            self.assertFalse(result.get('bindings') or engine.verify_support(result))
            self.assertEqual({engine.w.traces[tr].step for tr in result['measurement']['evidence']},{1,3})
            self.assertTrue(engine.verify(engine.ask(query,at=2)))
            engine.withdraw(3)
            self.assertTrue(engine.verify(engine.ask(query)))
            self.assertEqual(engine.render(engine.ask(query)),'4')

    def test_disputed_opening_balance_prevents_both_sides_of_a_transfer(self):
        for speaker, role in [('Ina', 'source'), ('Ora', 'destination')]:
            with self.subTest(role=role), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'balance.sqlite'
                with Engine(path, chronological=True) as engine:
                    engine.read(f'Ina has 4 shells. Ora has 2 shells. {speaker} has 7 shells. Ina gives Ora 1 shell.')
                    self.assertIn('unresolved_effect_input:disputed_count:' + role, [g['reason'] for g in engine.w.gaps])
                    self.assertFalse(any(t.rule == 'frame_effect:count_transfer' for t in engine.w.traces.values()))
                    self.assertTrue(verify_transitions(engine.w)['valid'])
                with Engine(path) as engine:
                    engine.withdraw(3)
                    for name in ('Ina', 'Ora'):
                        answer = engine.ask(f'How many shells does {name} have?')
                        self.assertTrue(engine.verify(answer))
                        self.assertEqual(engine.render(answer), '3')
                        self.assertEqual({t['step'] for t in answer['trace'].values()}, {1, 2, 4})

    def test_agreeing_reports_survive_as_dependencies_until_a_real_change(self):
        with Engine(chronological=True) as engine:
            engine.read('Ina has 4 shells. Ina has 4 shells. Ina gets 2 more shells.')
            answer=engine.ask('How many shells does Ina have?')
            self.assertTrue(engine.verify(answer))
            self.assertEqual(engine.render(answer),'6')
            self.assertEqual({t['step'] for t in answer['trace'].values()},{1,2,3})
            forged = engine.w.fork()
            (proof, effect), = [(key, t) for key, t in forged.traces.items() if t.rule.startswith('frame_effect:')]
            forged.traces[proof] = replace(effect, dependencies=effect.dependencies[:-1])
            self.assertFalse(verify_transitions(forged)['valid'])
            engine.read('Ina has 8 shells.')
            self.assertFalse(engine.verify_support(engine.ask('How many shells does Ina have?')))
            engine.read('Ina flisked the cog. Ina has 5 shells.')
            answer=engine.ask('How many shells does Ina have?')
            self.assertTrue(engine.verify(answer))
            self.assertEqual({t['step'] for t in answer['trace'].values()},{6})

    def test_ambiguous_relative_input_never_becomes_a_missing_opening_balance(self):
        with Engine(chronological=True) as engine:
            left=engine.introduce('owner','person'); right=engine.introduce('recipient','person')
            third=engine.introduce('reference','person'); item=Ref('tokens','kind')
            def count(owner,number):
                engine.observe(atom('count',subject=owner,object=item,count=Number(number)))
            count(right,2); count(third,5); count(left,3)
            engine.observe(constraint(measured(left,item,counted=True),'eq',measured(third,item,counted=True)))
            engine.observe(atom('count_transfer', source=left, destination=right, item=item, quantity=Number(1)),occurrence=True)
            self.assertEqual(engine.w.values(right,balance_slot(item)),[])
            self.assertTrue(any(g['reason'].startswith('unresolved_effect_input:disputed_count') for g in engine.w.gaps))
            self.assertTrue(verify_transitions(engine.w)['valid'])

    def test_explicit_offset_shares_the_epoch_of_its_count_evidence(self):
        with Engine(chronological=True) as engine:
            engine.read('Lio has 2 more pins than Ina. Ina has 8 pins. Ina has 5 pins.')
            query='How many pins does Lio have?'
            result=engine.ask(query)
            self.assertEqual(result['status'],'unknown')
            self.assertEqual({engine.w.traces[tr].step for tr in result['measurement']['evidence']},{1,2,3})
            engine.withdraw(2)
            answer=engine.ask(query)
            self.assertTrue(engine.verify(answer))
            self.assertEqual(engine.render(answer),'7')

    def test_an_event_on_another_owner_does_not_split_competing_reports(self):
        with Engine(chronological=True) as engine:
            engine.read('Ina has 4 shells. Ora has 1 shell. Ora flisked the cog. Ina has 6 shells.')
            answer=engine.ask('How many shells does Ina have?')
            self.assertFalse(engine.verify_support(answer))

    def test_a_lesson_that_settles_an_action_revises_the_count_boundary(self):
        with Engine(chronological=True) as engine:
            query = 'How many shells does Ina have?'
            engine.read('Ina has 4 shells. Ina flisked the door. Ina has 6 shells.')
            self.assertTrue(engine.verify(engine.ask(query)))
            engine.learn_definition('Flisked means opened.')
            disputed = engine.ask(query)
            self.assertEqual(disputed['status'], 'unknown')
            self.assertEqual({engine.w.traces[tr].step for tr in disputed['measurement']['evidence']}, {1, 3})
            engine.withdraw_lesson('flisked')
            answer = engine.ask(query)
            self.assertTrue(engine.verify(answer))
            self.assertEqual(engine.render(answer), '6')
            self.assertEqual({t['step'] for t in answer['trace'].values()}, {3})

    def test_a_scoped_or_negated_action_keeps_competing_reports_together(self):
        for line in ('Did Ina flisk the door?', 'Ina did not flisk the door.',
                     'Ina might flisk the door.', 'If Ina flisked the door, Ina is happy.'):
            with self.subTest(line=line), Engine(chronological=True) as engine:
                engine.read('Ina has 4 shells. Ina has a door. ' + line + ' Ina has 6 shells.')
                answer = engine.ask('How many shells does Ina have?')
                self.assertEqual(answer['status'], 'unknown')
                evidence = answer['measurement']['evidence']
                self.assertEqual({engine.w.traces[tr].step for tr in evidence}, {1, 4})

    def test_compound_transfers_resolve_only_prior_phases(self):
        for left_count, reference_first in ((None, True), (3, True), (None, False)):
            with self.subTest(left_count=left_count, reference_first=reference_first), Engine(chronological=True) as engine:
                source = engine.introduce('sender', 'person')
                destination = engine.introduce('recipient', 'person')
                reference = engine.introduce('witness', 'person')
                item = Ref('tokens', 'kind')

                def balance(owner, n):
                    return atom('count', subject=owner, object=item, count=Number(n))

                engine.observe(balance(destination, 2))
                engine.observe(constraint(measured(source, item, counted=True), 'eq',
                                          measured(reference, item, counted=True)))
                if left_count is not None:
                    engine.observe(balance(source, left_count))
                give = atom('count_transfer', source=source, destination=destination,
                            item=item, quantity=Number(1))
                clauses = (qualified(give, True), qualified(balance(reference, 5)))
                engine.observe(Form('after', clauses if reference_first else clauses[::-1]))
                self.assertTrue(verify_transitions(engine.w)['valid'])
                if not reference_first:
                    self.assertEqual(engine.w.values(source, balance_slot(item)), [])
                    self.assertEqual([v for v, _ in engine.w.values(destination, balance_slot(item))], [Number(3)])
                    effect, = [t for t in engine.w.traces.values() if t.rule == 'frame_effect:count_transfer']
                    self.assertEqual({(engine.w.traces[tr].step, engine.w.traces[tr].phase)
                                      for tr in effect.dependencies}, {(4, 0), (6, 0)})
                elif left_count is None:
                    self.assertEqual([v for v, _ in engine.w.values(source, balance_slot(item))], [Number(4)])
                    self.assertEqual([v for v, _ in engine.w.values(destination, balance_slot(item))], [Number(3)])
                    proof = engine.ask_meaning(balance(source, 4))
                    self.assertTrue(engine.verify(proof))
                    self.assertEqual({t['step'] for t in proof['trace'].values()}, {4, 5, 6})
                else:
                    self.assertEqual(engine.w.values(destination, balance_slot(item)), [])
                    self.assertTrue(any(g['reason'].startswith('unresolved_effect_input:disputed_count')
                                        for g in engine.w.gaps))
