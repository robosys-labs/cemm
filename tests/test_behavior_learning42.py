"""Open-action consequence learning from approved sources; no executable alias."""
import copy,json,tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Gap,verify_transitions
from cemm_grounded.model import decode,encode
from cemm_grounded.acquisition import observation_samples

MODEL='If a person zorks a computer, the computer becomes online.'
OPPOSITE='If a person zorks a computer, the computer becomes offline.'

def doc(i,text):return {'id':i,'text':text}
def turn(e,text,who='customer'):return e.read(text,speaker=who,addressee='helper')
def snapshot(e):return copy.deepcopy((e.seq,e.w.claims,e.w.entities,e.w.events,e.w.history,e.w.gaps,e.lessons))
def open_action(surface='zorks'):return atom('unresolved_action',surface=surface,subject=Ref('a'),object=Ref('b'))
def simulate(e,kind='computer',surface='zorks',**kw):
    return e.simulate_sequence([open_action(surface)],participants={'a':'person','b':kind},initial=[(Ref('b'),'online',False)],**kw)
def learn(e,docs=None):return e.acquire_support(docs if docs is not None else [doc('manual',MODEL)],topics=['computer'])
def report(e,outcome=None):
    turn(e,'I have a computer.');turn(e,'My computer is offline.');turn(e,'I zorked it.')
    if outcome is not None:turn(e,'It is '+outcome+'.')

class BehavioralAcquisition(unittest.TestCase):
    def test_autonomous_document_search_and_native_rehearsal(self):
        with Engine(chronological=True) as e:
            report(e);before=copy.deepcopy((e.w.history,e.w.events,e.w.claims))
            seen=[];docs={'zorked':[doc('manual',MODEL),doc('unapproved',OPPOSITE)]}
            result=e.seek_support(lambda t:seen.append(t) or docs.get(t,[]),topics=['computer'],approved_ids=['manual'])
            self.assertIn('zorked',seen);self.assertIn('unapproved',result['rejected_sources'])
            self.assertEqual(sum(len(r['action_models']) for r in result['runs']),1)
            self.assertEqual(len(e.action_models('zorks')),1);self.assertEqual(before,(e.w.history,e.w.events,e.w.claims))
            self.assertNotIn('zorks',e.w.forms);self.assertFalse(e.export_knowledge()['action_definitions'])
            before=snapshot(e);r=simulate(e);self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['completed_steps'],0)
            self.assertEqual(r['state'][0]['value'],True);self.assertTrue(r['steps'][0]['source_models'][0]['proof_verified']);self.assertEqual(before,snapshot(e))
            self.assertTrue(verify_transitions(e.w)['valid']);self.assertFalse(simulate(e,'printer')['steps'][0]['source_models'])
    def test_generic_you_and_multiple_effects(self):
        with Engine(chronological=True) as e:
            r=learn(e,[doc('a','If you zork a computer, it becomes online.'),doc('b','If you zork a computer, the computer becomes active.')])
            self.assertEqual(len(r['action_models']),2);self.assertFalse(e.w.entities or e.w.events or e.w.history)
            out=simulate(e,surface='zork');self.assertEqual({(v['dimension'],v['value']) for v in out['state']},{('online',True),('active',True)})
            self.assertEqual(out['completed_steps'],0)
    def test_consequence_inference_is_not_a_transition(self):
        with Engine(chronological=True) as e:
            r=learn(e,[doc('a','If a person zorks a computer, the computer is online.')]);self.assertEqual(len(r['action_models']),1)
            out=simulate(e);self.assertFalse(out['state']);self.assertEqual(decode(out['steps'][0]['conditional_conclusions']),((Ref('b'),'online',True),))
    def test_recursive_category_acquisition_from_action_source(self):
        with Engine(chronological=True) as e:
            seen=[];docs={'computer':[doc('rule','If a narl zorks a computer, the computer becomes online.')],'narl':[doc('kind','A narl is a person.')]}
            r=e.seek_support(lambda t:seen.append(t) or docs.get(t,[]),topics=['computer'],approved_ids=['kind','rule'])
            self.assertIn('narl',seen);self.assertEqual(len(e.export_knowledge()['evidence']),2);self.assertEqual(len(e.action_models('zorks')),1)
            self.assertEqual(e.action_models('zorks')[0]['roles']['subject']['name'],'narl');e.withdraw(next(i for i,x in enumerate(e.records,1) if x['kind']=='external_category'))
            self.assertFalse(e.action_models('zorks'));self.assertFalse(e.export_knowledge()['evidence'])
    def test_competing_outcomes_no_selected_prediction(self):
        for texts in [(MODEL,OPPOSITE),(OPPOSITE,MODEL)]:
            with self.subTest(texts=texts),Engine(chronological=True) as e:
                report(e,'online');r=learn(e,[doc(str(i),text) for i,text in enumerate(texts)])
                self.assertEqual(len(r['action_models']),2);self.assertEqual(e.action_models('zorks')[0]['status'],'disputed')
                self.assertEqual(simulate(e)['status'],'disputed');self.assertEqual(e.assess_behavior('zorked')[0]['status'],'disputed_sources')
                self.assertTrue(any('conflicts' in q['question'] for q in e.clarifications() if q.get('behavior_comparison')))
    def test_no_unbound_or_ambiguous_effect_or_situated_source(self):
        for text in ['If a person zorks a computer, a computer becomes online.',
                     'If a person zorks a computer, a printer becomes online.',
                     'My computer is online.', 'If a person zorks a computer, the computer may become online.',
                     'When a person zorks a computer, the computer becomes online.']:
            with self.subTest(text=text),Engine(chronological=True) as e:
                r=learn(e,[doc('bad',text)]);self.assertFalse(r['action_models']);self.assertFalse(e.export_knowledge()['evidence']);self.assertFalse(e.w.events or e.w.history)
    def test_cross_session_source_only_persistence_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as td,Engine(chronological=True) as a:
            turn(a,'My computer is offline.','private-customer');turn(a,'I zorked it.','private-customer');learn(a)
            bundle=json.loads(json.dumps(a.export_knowledge()));self.assertNotIn('private-customer',json.dumps(bundle));path=Path(td)/'episode.db'
            with Engine(path,chronological=True) as b:
                self.assertEqual(b.import_knowledge(bundle)['imported'],1);self.assertEqual(b.import_knowledge(bundle)['imported'],0)
                self.assertFalse(b.w.entities or b.w.events or b.w.history or b.w.claims);self.assertTrue(simulate(b)['steps'][0]['source_models'][0]['proof_verified']);report(b,'offline')
                self.assertEqual(b.assess_behavior('zorked')[0]['status'],'discrepancy')
            with Engine(path) as b:
                self.assertEqual(b.assess_behavior('zorked')[0]['status'],'discrepancy');b.withdraw(1);self.assertFalse(b.assess_behavior('zorked'));self.assertFalse(b.action_models('zorks'));self.assertFalse(b.export_knowledge()['evidence'])
    def test_tampered_portable_source_rejected_atomically(self):
        with Engine() as a,Engine(chronological=True) as b:
            learn(a);bundle=a.export_knowledge();bad=copy.deepcopy(bundle);bad['evidence'][0]['text']=OPPOSITE;before=snapshot(b)
            with self.assertRaises(Gap):b.import_knowledge(bad)
            self.assertEqual(before,snapshot(b));self.assertFalse(b.records)
    def test_private_category_does_not_license_shared_model(self):
        with Engine(chronological=True) as e:
            # A private nominal/lesson or record is not portable evidence.
            e.read('A narl is a person.');r=learn(e,[doc('a','If a narl zorks a computer, the computer becomes online.')])
            self.assertFalse(r['action_models']);self.assertFalse(e.export_knowledge()['evidence'])
    def test_comparison_uses_temporal_observations_and_preserves_uncertainty(self):
        for state,expected in [(None,'needs_observation'),('online','consistent'),('offline','discrepancy')]:
            with self.subTest(state=state),Engine(chronological=True) as e:
                report(e,state);learn(e);before=snapshot(e);r=e.assess_behavior('zorked')[0]
                self.assertEqual(r['status'],expected);self.assertEqual(r['form_scope'],'regular_form_candidate');self.assertFalse(r['committed'] or r['causal_law'] or r['actual_occurrence_verified']);self.assertEqual(before,snapshot(e))
                q=next(q for q in e.clarifications() if q.get('behavior_comparison'));self.assertEqual(q['behavior_comparison']['status'],expected)
                self.assertFalse(e.w.events);self.assertNotIn('zorked',e.w.forms);self.assertTrue(verify_transitions(e.w)['valid'])
                if state=='offline':self.assertIn('condition',q['question']);self.assertEqual(r['checks'][0]['after'],False)
    def test_document_acquisition_does_not_interrupt_observation_window(self):
        with Engine(chronological=True) as e:
            report(e);learn(e);self.assertEqual(e.assess_behavior('zorked')[0]['status'],'needs_observation')
            q=next(q for q in e.clarifications() if q.get('behavior_comparison'))
            e.respond(q,{'observation':'My computer is online.'})
            self.assertEqual(e.assess_behavior('zorked')[0]['status'],'consistent');self.assertFalse(e.w.events)
            self.assertTrue(verify_transitions(e.w)['valid']);self.assertEqual(len(e.export_knowledge()['evidence']),1)
    def test_different_roles_not_conflated(self):
        with Engine(chronological=True) as e:
            turn(e,'I have a printer.');turn(e,'My printer is offline.');turn(e,'I zorked it.');turn(e,'It is online.');learn(e)
            self.assertFalse(e.assess_behavior('zorked'))
    def test_source_model_survives_later_grounding_and_withdrawal(self):
        from cemm_grounded.external_learning import description_claim
        with Engine(chronological=True) as e,Engine(chronological=True) as b:
            report(e);learn(e);learn(e,[doc('def','Zork means to restart a computer.')])
            self.assertEqual(e.w.forms['zorks'],'restart');self.assertFalse(e.action_models('zorks'))
            bundle=e.export_knowledge();self.assertEqual(len(bundle['evidence']),1);self.assertFalse(bundle['omitted'])
            self.assertEqual(b.import_knowledge(bundle)['imported'],2)
            self.assertIn((description_claim(b.w,MODEL),False),b.w.claims.values());self.assertFalse(b.w.events or b.w.history)
            self.assertTrue(verify_transitions(b.w)['valid']);b.withdraw_lesson('zork')
            self.assertEqual(len(b.action_models('zorks')),1);self.assertFalse(b.export_knowledge()['omitted'])
    def test_document_only_action_dependency(self):
        with Engine(chronological=True) as e:
            result=learn(e,[doc('manual',MODEL),doc('def','Zork means to restart a computer.')])
            self.assertEqual(len(result['action_definitions']),1);self.assertEqual(e.w.forms['zorks'],'restart')
            self.assertFalse(e.export_knowledge()['omitted']);self.assertFalse(e.w.events or e.w.history)
    def test_historical_boundary(self):
        with Engine(chronological=True) as e:
            report(e,'online');learn(e);self.assertFalse(e.assess_behavior('zorked',at=4));self.assertTrue(e.assess_behavior('zorked'))

if __name__=='__main__':unittest.main()
