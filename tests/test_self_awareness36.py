"""Independent semantic checks for the bounded uncertainty lifecycle."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom, Gap

K=lambda s:Ref(s,'kind')

def verified(e,node):
    a=e.ask_meaning(node)
    return a['status']=='supported' and e.verify(a)

class SemanticAwareness(unittest.TestCase):
    def test_role_mismatch_is_not_accepted_as_policy(self):
        with Engine(diagnostics=False) as e:
            e.read('A password is required to access an account.')
            r=e.assess_turn();self.assertEqual(r['status'],'incompatible')
            self.assertIn('password',r['questions'][0]['question'])
            self.assertIn('access',r['questions'][0]['question'])
            wrong=Form('obligatory',(atom('access',subject=K('password'),object=K('account')),))
            self.assertFalse(verified(e,wrong));self.assertFalse(e.w.claims or e.w.events)
            e.respond(r['questions'][0],'A user is required to provide a password.')
            q=Form('obligatory',(atom('provide',subject=K('user'),object=K('password')),))
            self.assertTrue(verified(e,q));self.assertEqual(e.assess_turn()['status'],'no_detected_gap')

    def test_type_contract_generalizes_to_other_interactions(self):
        for invalid,valid in [('A code receives a message.','A person receives a message.'),
                              ('A password sends an email.','A company sends an email.')]:
            with self.subTest(invalid=invalid),Engine() as e:
                e.read(invalid);self.assertEqual(e.assess_turn()['status'],'incompatible')
                self.assertFalse(e.w.claims)
                e.read(valid);self.assertEqual(e.assess_turn()['status'],'no_detected_gap')
                self.assertTrue(e.w.claims);self.assertEqual(e.assess_turn()['other_open_questions'],1)

    def test_unknown_concept_remains_learnable_not_impossible(self):
        with Engine() as e:
            e.read('A user receives a zindle.')
            r=e.assess_turn();self.assertEqual(r['status'],'needs_clarification')
            self.assertIn('open_knowledge',r['units'][0]['blockers'])
            self.assertIn('zindle',r['questions'][0]['question'])
            e.read('A zindle is a password.')
            self.assertEqual(e.assess_turn(from_step=1)['status'],'no_detected_gap')
            self.assertTrue(verified(e,atom('isa',subject=K('zindle'),kind=K('password'))))
            self.assertTrue(verified(e,atom('receive',subject=K('user'),object=K('zindle'))))
            e.withdraw(2);self.assertEqual(e.assess_turn(from_step=1)['status'],'needs_clarification')

    def test_temporal_ambiguity_and_plain_correction(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'episode.db'
            with Engine(path,chronological=True) as e:
                e.read('I have a password.',speaker='customer',addressee='helper')
                e.read('Please reset your password.',speaker='helper',addressee='customer')
                e.read('I reset it.',speaker='customer',addressee='helper')
                a=e.assess_turn();self.assertEqual(a['status'],'needs_clarification')
                self.assertIn('tense_scope_ambiguous',a['units'][0]['reasons'])
                self.assertFalse(e.w.events)
                self.assertEqual(len(a['questions'][0]['alternatives']),2)
                e.respond(a['questions'][0],'I did reset it.')
                self.assertEqual(len(e.w.events),1)
                event=e.w.events[0];self.assertEqual(event.meaning.predicate,'reset')
                self.assertEqual(e.w.entities[dict(event.meaning.roles)['subject']].label,'customer')
                self.assertTrue(verified(e,Form('past',(event.meaning,))))
                self.assertFalse(e.assess_turn()['authorizes_action'])
                with self.assertRaises(Gap):e.respond(a['questions'][0],'I did reset it.')
            with Engine(path) as e:
                self.assertEqual(len(e.w.events),1);self.assertTrue(verified(e,Form('past',(e.w.events[0].meaning,))))

    def test_same_form_other_verbs_and_no_scope_leak(self):
        with Engine(chronological=True) as e:
            e.read('I have a message.',speaker='customer',addressee='helper')
            e.read('I read it.',speaker='customer',addressee='helper')
            self.assertEqual(e.assess_turn()['status'],'needs_clarification');self.assertFalse(e.w.events)
            e.respond(e.assess_turn()['questions'][0],'I did read it.')
            self.assertEqual(e.w.events[-1].meaning.predicate,'read')
        with Engine() as e:
            e.read('A user reads a message.')
            self.assertEqual(e.assess_turn()['status'],'no_detected_gap');self.assertFalse(e.w.events)

    def test_missing_outcome_is_not_missing_action_meaning(self):
        with Engine(chronological=True) as e:
            e.read('My printer is offline.',speaker='customer',addressee='helper')
            e.read('I restarted it.',speaker='customer',addressee='helper')
            self.assertEqual(e.assess_turn()['status'],'needs_observation')
            self.assertEqual(len(e.w.events),1)
            printer=dict(e.w.events[0].meaning.roles)['object'];self.assertFalse(e.w.values(printer,'online'))
            e.read('The printer is online.',speaker='customer',addressee='helper')
            self.assertEqual(e.assess_turn(from_step=1)['status'],'no_detected_gap')
            self.assertTrue(verified(e,atom('state',subject=printer,dimension='online',value=True)))

    def test_disputed_evidence_vs_chronological_update(self):
        with Engine() as e:
            e.read('Water is cold. Water is not cold.')
            a=e.assess_turn();self.assertEqual(a['status'],'disputed')
            self.assertEqual(len(a['questions'][0]['evidence']),2)
            self.assertEqual(e.ask_meaning(atom('state',subject=K('water'),dimension='cold',value=True))['status'],'conflict')
            e.respond(a['questions'][0],'Water is cold.')
            self.assertEqual(e.assess_turn(from_step=1)['status'],'no_detected_gap')
        with Engine(chronological=True) as e:
            e.read('The printer is offline. The printer is online.')
            self.assertEqual(e.assess_turn(from_step=1)['status'],'no_detected_gap')

    def test_prose_category_reply_in_chronological_episode(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'episode.db'
            with Engine(path,chronological=True) as e:
                e.read('I received a passcode.',speaker='customer',addressee='helper')
                question=e.assess_turn()['questions'][0]
                original=dict(e.w.events[0].meaning.roles)['object']
                before=e.seq
                with self.assertRaises(Gap):e.respond(question,'A workstation is a computer.')
                self.assertEqual(e.seq,before)
                e.respond(question,'A passcode is a password.')
                self.assertTrue(verified(e,atom('isa',subject=K('passcode'),kind=K('password'))))
                self.assertEqual(e.assess_turn(from_step=1)['status'],'no_detected_gap')
                e.read('It is invalid.',speaker='customer',addressee='helper')
                self.assertTrue(verified(e,atom('state',subject=original,dimension='valid',value=False)))
                self.assertEqual(len(e.w.events),1)
            with Engine(path) as e:
                self.assertTrue(verified(e,atom('isa',subject=K('passcode'),kind=K('password'))))
                self.assertTrue(verified(e,atom('state',subject=original,dimension='valid',value=False)))
                e.withdraw(2)
                self.assertFalse(verified(e,atom('isa',subject=K('passcode'),kind=K('password'))))
                self.assertEqual(e.assess_turn(from_step=1)['status'],'needs_clarification')

    def test_turn_scope_and_nonasserting_report(self):
        with Engine() as e:
            e.read('A user receives a zindle. Water is cold.')
            a=e.assess_turn();self.assertEqual(a['status'],'no_detected_gap');self.assertEqual(a['other_open_questions'],1)
            snapshot=(e.seq,dict(e.w.claims),list(e.w.gaps))
            b=e.assess_turn(from_step=1,question_budget=0)
            self.assertEqual(b['status'],'needs_clarification');self.assertEqual(b['additional_questions'],1);self.assertEqual(b['questions'],[])
            self.assertEqual(snapshot,(e.seq,e.w.claims,e.w.gaps));self.assertFalse(b['certifies_truth'])

if __name__=='__main__':unittest.main()
