"""Source-backed action effects, scoped roles and hypothetical proof boundaries."""
import copy, tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, atom, Gap, verify_transitions
from cemm_grounded.model import decode, encode

K=lambda n:Ref(n,'kind')
R=Ref

def open_action(surface='zorks',subject='a',object='b'):
    return atom('unresolved_action',surface=surface,subject=R(subject),object=R(object))

def outcome(result):
    return {(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in result['state']}

def snapshot(e):
    return copy.deepcopy((e.seq,e.w.claims,e.w.gaps,e.w.entities,e.w.events,e.w.history,e.lessons))

class ActionOutcomes(unittest.TestCase):
    def test_later_concept_evidence_grounds_earlier_action_model(self):
        with Engine() as e:
            e.read('If a narl zorks a velt, the velt becomes cold.')
            self.assertEqual(e.action_models('zorks'),[])
            e.read('A narl is a device. A velt is a container.')
            m=e.action_models('zorks')[0];self.assertFalse(m['lexically_resolved'])
            self.assertEqual({t['input'] for t in m['models'][0]['source_trace'].values() if t['step']},{'u1r1','u2r1','u3r1'})
            self.assertEqual(e.action_models('zorks',at=1),[])
            before=snapshot(e)
            r=e.simulate_sequence([open_action()],participants={'a':'narl','b':'velt'},initial=[(R('b'),'cold',False),(R('a'),'active',True)])
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['steps'][0]['modeled_status'],'compatible')
            self.assertEqual(outcome(r),{('b','cold'):True});self.assertTrue(r['steps'][0]['source_models'][0]['proof_verified'])
            self.assertEqual(before,snapshot(e));self.assertFalse(e.w.entities or e.w.events or e.lessons)
            self.assertFalse(e.ask_meaning(atom('state',subject=K('velt'),dimension='cold',value=True))['proof_verified'])
            e.withdraw(3);self.assertEqual(e.action_models('zorks'),[])
    def test_effect_candidate_not_a_lexical_alias_or_an_action_precondition(self):
        with Engine() as e:
            e.read('A person zorks a door. If a person zorks a door, the door becomes open.')
            p=e.action_models('zorks')[0];self.assertEqual([c['frame'] for c in p['candidate_contracts']],['open'])
            self.assertEqual(p['candidate_contracts'][0]['native_guards'],[['object','locked',False]])
            self.assertNotIn('zorks',e.w.forms);self.assertTrue(any(g['reason']=='unknown_action:zorks' for g in e.w.gaps))
            r=e.simulate_sequence([open_action()],participants={'a':'person','b':'door'},initial=[(R('b'),'locked',True)])
            self.assertEqual(outcome(r),{('b','open'):True});self.assertFalse(r['steps'][0]['complete']);self.assertEqual(r['completed_steps'],0)
    def test_lexical_question_acquires_more_source_evidence(self):
        with Engine() as e:
            e.read('A person zorks a door. If a person zorks a door, the door becomes open.')
            q=next(q for q in e.clarifications() if q.get('action_model'));self.assertIn('evidence',q['response'])
            e.respond(q,{'evidence':'If a person zorks a door, the door becomes unlocked.'})
            self.assertEqual(len(e.action_models('zorks')[0]['models']),2)
            r=e.simulate_sequence([open_action()],participants={'a':'person','b':'door'})
            self.assertEqual(outcome(r),{('b','open'):True,('b','locked'):False});self.assertFalse(e.lessons)
    def test_inference_is_not_a_state_write(self):
        with Engine() as e:
            e.read('If a person zorks a device, the device is online.')
            r=e.simulate_sequence([open_action()],participants={'a':'person','b':'device'})
            self.assertEqual(outcome(r),{});self.assertEqual(decode(r['steps'][0]['conditional_conclusions']),((R('b'),'online',True),))
    def test_competing_results_are_not_resolved_by_order(self):
        for texts in [('open','closed'),('closed','open')]:
            with Engine() as e:
                e.read(' '.join(f'If a person zorks a door, the door becomes {x}.' for x in texts))
                self.assertEqual(e.action_models('zorks')[0]['status'],'disputed')
                r=e.simulate_sequence([open_action()],participants={'a':'person','b':'door'},initial=[(R('b'),'open',False)])
                self.assertEqual(r['status'],'disputed');self.assertEqual(outcome(r),{('b','open'):False})
    def test_disputed_inferences_are_reported_in_profile(self):
        with Engine() as e:
            e.read('If a person zorks a door, the door is open. If a person zorks a door, the door is closed.')
            self.assertEqual(e.action_models('zorks')[0]['status'],'disputed')
            r=e.simulate_sequence([open_action()],participants={'a':'person','b':'door'})
            self.assertEqual(r['status'],'disputed');self.assertTrue(r['steps'][0]['source_models'])
    def test_no_scope_or_role_guessing(self):
        for text in ['If a device zorks a container, it becomes cold.', 'If a person zorks a door, a door becomes open.',
                     'When a person zorks a door, the door becomes open.', 'If a person zorks a door, the door may become open.',
                     'If a person zorks a person, the person becomes cold.']:
            with self.subTest(text=text),Engine() as e:
                e.read(text);self.assertEqual(e.action_models('zorks'),[])
    def test_explicit_unambiguous_pronoun_uses_local_participant(self):
        with Engine() as e:
            e.read('If a person zorks a device, it becomes hot.')
            r=e.simulate_sequence([open_action()],participants={'a':'person','b':'device'})
            self.assertEqual(outcome(r),{('b','hot'):True})
    def test_unknown_action_scope_and_no_guessed_unchanged_state(self):
        with Engine() as e:
            e.read('If a person zorks a door, the door becomes open.')
            before=snapshot(e)
            opts=dict(participants={'a':'person','b':'door','c':'device'},initial=[(R('c'),'online',True),(R('b'),'locked',False)])
            wrong=e.simulate_sequence([open_action(object='c')],**opts)
            self.assertFalse(wrong['steps'][0]['source_models']);self.assertEqual(wrong['status'],'underdetermined')
            r=e.simulate_sequence([open_action(),atom('close',subject=R('a'),object=R('b'))],**opts)
            self.assertEqual(outcome(r),{('b','open'):True});self.assertEqual(len(r['steps']),1);self.assertEqual(before,snapshot(e))
    def test_replay_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db) as e:e.read('If a person zorks a door, the door becomes open.')
            with Engine(db) as e:
                self.assertEqual(len(e.action_models('zorks')),1);e.withdraw(1);self.assertEqual(e.action_models('zorks'),[])
            with Engine(db) as e:self.assertEqual(e.action_models('zorks'),[])
    def test_retained_source_tampering_detected(self):
        with Engine() as e:
            e.read('If a person zorks a door, the door becomes open.')
            e.w.gaps[0]['detail']['meaning']=encode(atom('state',subject=K('door'),dimension='open',value=True))
            self.assertFalse(verify_transitions(e.w)['valid'])
            with self.assertRaises(Gap):e.action_models('zorks')

if __name__=='__main__':unittest.main()
