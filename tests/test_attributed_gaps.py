import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref, atom, verify_transitions
from cemm_grounded.world import Gap


UNRESOLVED = 'The emerald is near the.'


class AttributedGaps(unittest.TestCase):
    def test_failed_proposition_retains_source_participants_and_previous_discourse(self):
        for diagnostics in (False, True):
            with self.subTest(diagnostics=diagnostics), Engine(chronological=True, diagnostics=diagnostics) as e:
                e.read('I am online.', speaker='Ari', addressee='Taylor')
                fields = ('focus', 'discourse_participants', 'discourse_focus', 'discourse_input', 'discourse_step')
                discourse = [getattr(e.w, name) for name in fields]
                e.read_transcript([{'text': UNRESOLVED, 'speaker': 'Bea', 'addressee': 'Sol'}])
                self.assertEqual(e.w.gaps[-1]['reason'], 'nominal_scope_unresolved:near the')
                self.assertEqual([e.w.entities[r].display for r in (e.w.speaker, e.w.addressee)], ['Bea', 'Sol'])
                self.assertEqual([getattr(e.w, name) for name in fields], discourse)
                self.assertEqual({v.display for v in e.w.entities.values()}, {'Ari', 'Taylor', 'Bea', 'Sol'})
                self.assertFalse(e.w.events)
                self.assertFalse(any(row.rule == 'source_meaning' and row.step == 2 for row in e.w.traces.values()))
                self.assertEqual(e.grounding_report()['sources'][-1]['status'], 'unresolved')
                for ref in (e.w.speaker, e.w.addressee):
                    person = atom('isa', subject=ref, kind=Ref('person','kind'))
                    proof = e.ask_meaning(person)
                    self.assertTrue(e.verify_support(proof))
                    evidence = proof['trace'][e.w.entities[ref].introduction]
                    self.assertEqual((evidence['rule'], evidence['input'], evidence['text']),
                                     ('introduce_entity', e.records[1]['id'], UNRESOLVED))
                    self.assertFalse(e.verify_support(e.ask_meaning(person, at=1)))
                self.assertEqual(e.ask('Am I online?')['status'], 'unknown')
                self.assertFalse(e.verify_support(e.ask('Are you online?')))
                self.assertTrue(e.verify(e.ask('Am I online?', at=1)))
                self.assertTrue(verify_transitions(e.w)['valid'])

    def test_role_changes_and_unattributed_units_cannot_reuse_a_previous_actor(self):
        with Engine(chronological=True) as e:
            e.read('I am online.', speaker='Ari', addressee='Taylor')
            ari, taylor = e.w.speaker, e.w.addressee
            e.read(UNRESOLVED, speaker='Taylor', addressee='Ari')
            self.assertEqual((e.w.speaker, e.w.addressee), (taylor, ari))
            self.assertFalse(e.verify_support(e.ask('Am I online?')))
            self.assertTrue(e.verify_support(e.ask('Are you online?')))
            e.read(UNRESOLVED, speaker='Taylor')
            self.assertEqual((e.w.speaker, e.w.addressee), (taylor, None))
            e.read(UNRESOLVED)
            self.assertEqual((e.w.speaker, e.w.addressee), (None, None))
            self.assertFalse(e.verify_support(e.ask('Are you online?')))

    def test_reopen_prefix_replacement_and_withdrawal_rebuild_attribution(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'episode.db'
            with Engine(database, chronological=True) as e:
                e.read(UNRESOLVED, speaker='Bea', addressee='Sol')
                bea, sol = e.w.speaker, e.w.addressee
                self.assertIsNotNone(bea)
                self.assertIsNotNone(sol)
                proof = e.ask_meaning(atom('isa', subject=bea, kind=Ref('person','kind')))
                self.assertTrue(e.verify_support(proof))
            with Engine(database) as e:
                self.assertEqual((e.w.speaker, e.w.addressee), (bea, sol))
                self.assertTrue(e.verify_support(proof))
                e.replace(1, UNRESOLVED, addressee='Uma', max_units=0)
                self.assertFalse(e.w.entities)
                e.resume()
                self.assertEqual([e.w.entities[r].display for r in (e.w.speaker, e.w.addressee)], ['Bea', 'Uma'])
                self.assertNotIn(sol, e.w.entities)
                self.assertNotIn(bea, e.w.entities)
                self.assertFalse(e.verify_support(proof))
                e.withdraw(1)
                self.assertFalse(e.w.entities or e.w.gaps)
                self.assertEqual((e.w.speaker, e.w.addressee), (None, None))
                self.assertTrue(verify_transitions(e.w)['valid'])

    def test_invalid_participant_pair_produces_no_partial_identity(self):
        with Engine(chronological=True) as e:
            e.read('I am online.', speaker='Ari', addressee='Taylor')
            previous = dict(e.w.entities)
            with self.assertRaisesRegex(Gap, 'invalid_transcript_participant'):
                e.read_transcript([{'text': UNRESOLVED, 'speaker': 'Kai', 'addressee': 7}])
            self.assertEqual(len(e.records), 1)
            self.assertEqual(e.w.entities, previous)
            e.introduce('Rowan', 'person')
            e.introduce('Rowan', 'person')
            e.read(UNRESOLVED, speaker='Kai', addressee='Rowan')
            self.assertEqual(e.w.gaps[-1]['reason'], 'name_collision:rowan')
            self.assertNotIn('Kai', [v.display for v in e.w.entities.values()])
            self.assertEqual((e.w.speaker, e.w.addressee), (None, None))
            self.assertTrue(verify_transitions(e.w)['valid'])

    def test_processing_an_invalid_attribution_stops_before_decoding(self):
        with Engine(chronological=True) as e:
            e.read('I am online.', speaker='Ari')
            e.read('I am online.', speaker='Kai', addressee=7)
            self.assertEqual(e.w.gaps[-1]['reason'], 'invalid_transcript_participant')
            self.assertEqual((e.w.speaker, e.w.addressee), (None, None))
            self.assertEqual({v.display for v in e.w.entities.values()}, {'Ari'})
            self.assertTrue(verify_transitions(e.w)['valid'])

    def test_a_provisional_or_nonperson_namesake_does_not_become_the_speaker(self):
        for prior, name in [('Bea flisked the prism.', 'Bea'), ('A door is locked.', 'Door')]:
            with self.subTest(prior=prior), Engine(chronological=True) as e:
                e.read(prior)
                namesake, = [r for r, v in e.w.entities.items() if v.label == name.casefold()]
                e.read(UNRESOLVED, speaker=name)
                actor = e.w.speaker
                self.assertNotEqual(actor, namesake)
                self.assertEqual(e.w.entities[actor].display, name)
                self.assertFalse(e.w.entities[actor].provisional)
                for ref, expected in ((actor, True), (namesake, False)):
                    person = atom('isa', subject=ref, kind=Ref('person','kind'))
                    self.assertEqual(e.verify_support(e.ask_meaning(person)), expected)
                e.read(UNRESOLVED, addressee=name)
                self.assertEqual((e.w.speaker, e.w.addressee), (None, actor))
                self.assertTrue(verify_transitions(e.w)['valid'])

    def test_a_unique_named_actor_keeps_prior_facts_and_gets_a_sourced_person_type(self):
        with Engine(chronological=True) as e:
            e.read('Bea is online.')
            bea, = e.w.entities
            person = atom('isa', subject=bea, kind=Ref('person','kind'))
            self.assertFalse(e.verify_support(e.ask_meaning(person)))
            e.read(UNRESOLVED, speaker='Bea')
            self.assertEqual(e.w.speaker, bea)
            self.assertTrue(e.verify_support(e.ask('Am I online?')))
            identity = e.ask_meaning(person)
            self.assertTrue(e.verify_support(identity))
            self.assertEqual({tr['step'] for tr in identity['trace'].values()}, {2})
            self.assertEqual(e.grounding_report()['sources'][-1]['status'], 'unresolved')
            e.withdraw(2)
            self.assertFalse(e.verify_support(e.ask_meaning(person)))
