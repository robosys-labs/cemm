"""Source-backed action acquisition, scope, replay and goal-directed retrieval."""
import copy,json,tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Gap,verify_transitions
from cemm_grounded.model import decode
from cemm_grounded.external_learning import description_claim

DEFINITION='To reboot means to restart a computer.'
MANUAL='If your computer is offline, reboot it.'
FIRST='If your printer is offline, restart it, then if it is offline, check it.'
SECOND='If your printer is offline, check it, then connect it to your computer.'

def turn(e,text,name='customer'):return e.read(text,speaker=name,addressee='helper')
def refs(e):return {'person':e.w.speaker,**{v.kind:r for r,v in e.w.entities.items() if v.kind in {'computer','printer','account'}}}
def document(id,text):return {'id':id,'text':text}
def learn(e,text=DEFINITION):return e.acquire_support([document('dictionary',text),document('manual',MANUAL)],topics=['computer'])

class ActionLearning(unittest.TestCase):
    def test_acquire_scoped_action_and_revisit_original_occurrence(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');turn(e,'I rebooted it.')
            self.assertFalse(e.w.events);self.assertTrue(any(g['reason']=='unknown_action:rebooted' for g in e.w.gaps))
            r=learn(e);self.assertEqual(len(r['action_definitions']),1);self.assertEqual(len(r['descriptions']),1)
            self.assertEqual(e.w.seed['action_role_domains']['rebooted'],{'object':'computer'})
            ev=e.w.events[0];self.assertEqual(ev.meaning,atom('restart',subject=refs(e)['person'],object=refs(e)['computer']))
            self.assertTrue(e.verify(e.ask_meaning(atom('occurred',event=ev.id,content=ev.meaning))));self.assertTrue(verify_transitions(e.w)['valid'])
            self.assertEqual(e.assess_turn(from_step=2)['status'],'needs_observation')
    def test_scoped_definition_does_not_assert_or_widen_participant_type(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');turn(e,'I rebooted it.');learn(e)
            turn(e,'My printer is offline.');turn(e,'I rebooted it.')
            self.assertEqual(len(e.w.events),1);self.assertEqual(e.w.gaps[-1]['reason'],'lexical_action_domain_unresolved')
            self.assertNotIn('computer',e.w.ancestors('printer'))
            self.assertTrue(any('computer' in t['question'] for t in e.learning_targets()))
            with self.assertRaises(Gap):description_claim(e.w,'Reboot your printer.')
            self.assertEqual(description_claim(e.w,'Reboot your computer.'),description_claim(e.w,'Restart your computer.'))
    def test_document_action_dependency_retrieval(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');docs={'computer':[document('manual',MANUAL)],'reboot':[document('dictionary',DEFINITION),document('unapproved','Reboot means to delete.')]}
            r=e.seek_support(lambda t:docs.get(t,[]),topics=['computer'],approved_ids=['manual','dictionary'])
            self.assertEqual(r['queries'],['computer','reboot']);self.assertEqual(r['rejected_sources'],['unapproved']);self.assertEqual(r['runs'][0]['action_targets'],['reboot'])
            self.assertEqual(len(r['runs'][-1]['descriptions']),1);self.assertFalse(r['runs'][-1]['document_gaps']);self.assertFalse(e.w.events)
            o=e.support_options(refs(e))['options'][0];self.assertEqual(o['status'],'candidate');self.assertEqual(decode(o['action']).predicate,'restart')
    def test_standalone_instruction_generates_grounded_action_hint(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');docs={'computer':[document('manual','Reboot your computer')],'reboot':[document('dictionary',DEFINITION)]}
            r=e.seek_support(lambda t:docs.get(t,[]),approved_ids=['manual','dictionary'],topics=['computer'])
            self.assertEqual(r['queries'],['computer','reboot']);self.assertEqual(len(r['runs'][-1]['descriptions']),1);self.assertFalse(e.w.events)
            self.assertEqual(decode(r['runs'][-1]['descriptions'][0]['meaning']),description_claim(e.w,'Restart your computer.'))
    def test_chain_and_unknown_action_prerequisite(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');turn(e,'I zorked it.')
            docs={'zorked':[document('a','Zork means to reboot.')],'reboot':[document('b',DEFINITION)]}
            r=e.seek_support(lambda t:docs.get(t,[]),approved_ids=['a','b'],topics=['computer'])
            self.assertEqual(r['queries'],['zorked','computer','reboot']);self.assertEqual(len(e.export_knowledge()['action_definitions']),2)
            self.assertEqual(e.w.events[0].meaning.predicate,'restart');self.assertEqual(e.w.seed['action_role_domains']['zorked'],{'object':'computer'})
            e.withdraw_lesson('reboot');self.assertFalse(e.w.events);self.assertFalse(e.export_knowledge()['action_definitions']);self.assertIn('zork',e.pending_definitions)
    def test_multiword_alias_uses_existing_native_action(self):
        with Engine(chronological=True) as e:
            turn(e,'My account is active.')
            r=e.acquire_support([document('a','To sign in means to log in.'),document('b','If your account is active, sign in.')],topics=['account'])
            self.assertEqual(len(r['action_definitions']),1);self.assertEqual(len(r['descriptions']),1);self.assertFalse(r['action_targets'])
            self.assertEqual(e.w.seed['predicate_phrases']['sign in'],'login');self.assertFalse(e.w.events)
            turn(e,'I sign in.');self.assertFalse(e.w.events)
            self.assertTrue(any(n.predicate=='login' for n,_ in e.w.claims.values() if hasattr(n,'predicate')))
            e.withdraw_lesson('sign in');self.assertNotIn('sign in',e.w.seed['predicate_phrases']);self.assertFalse(e.export_knowledge()['evidence'])
    def test_conflicting_and_negated_definitions_remain_open(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');turn(e,'I rebooted it.')
            r=e.acquire_support([document('a',DEFINITION),document('b','Reboot means to delete.'),document('c','Reboot does not mean to restart.')],topics=['computer'])
            self.assertFalse(r['action_definitions']);self.assertFalse(e.w.events);self.assertTrue(any(a['result']=='competing_source_definitions' for a in r['action_attempts']))
            r=e.acquire_support([document('c','Reboot does not mean to restart.')],topics=['computer']);self.assertFalse(r['action_definitions']);self.assertFalse(e.w.events)
            r=e.acquire_support([document('a',DEFINITION),document('c','Reboot does not mean to restart.')],topics=['computer']);self.assertFalse(r['action_definitions']);self.assertFalse(e.w.events);self.assertTrue(any(a['result']=='competing_source_definitions' for a in r['action_attempts']))
            learn(e);r=e.acquire_support([document('c','Reboot does not mean to restart.')],topics=['computer']);self.assertEqual(r['status'],'open');self.assertTrue(any(a.get('requires_review') for a in r['action_attempts']))
    def test_portable_source_only_replay_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as td,Engine(chronological=True) as a:
            turn(a,'My computer is offline.','private-customer');turn(a,'I rebooted it.','private-customer');learn(a)
            bundle=json.loads(json.dumps(a.export_knowledge()));self.assertNotIn('private-customer',json.dumps(bundle));self.assertEqual(len(bundle['action_definitions']),1)
            path=Path(td)/'session.db'
            with Engine(path,chronological=True) as b:
                self.assertEqual(b.import_knowledge(bundle)['imported'],2);self.assertFalse(b.w.entities or b.w.events or b.w.history)
                self.assertEqual(b.import_knowledge(bundle)['imported'],0);turn(b,'My computer is offline.','second');turn(b,'I rebooted it.','second');self.assertEqual(len(b.w.events),1)
            with Engine(path) as b:
                self.assertEqual(len(b.w.events),1);b.withdraw_lesson('reboot');self.assertFalse(b.w.events);self.assertFalse(b.export_knowledge()['evidence']);self.assertFalse(b.export_knowledge()['action_definitions'])
    def test_import_revalidates_and_is_atomic(self):
        with Engine(chronological=True) as a,Engine(chronological=True) as b:
            turn(a,'My computer is offline.');learn(a);bundle=a.export_knowledge();self.assertTrue(bundle['action_definitions'])
            bad=copy.deepcopy(bundle);bad['action_definitions'][0]['text']='Reboot means to delete.';before=b.seq
            with self.assertRaises(Gap):b.import_knowledge(bad)
            self.assertEqual(b.seq,before);self.assertFalse(b.definitions or b.records)
    def test_private_lesson_cannot_license_source_acquisition(self):
        with Engine(chronological=True) as e:
            e.learn_definition('flindle means to restart.');turn(e,'My computer is offline.');turn(e,'I zorked it.')
            r=e.acquire_support([document('a','Zork means to flindle.')],topics=['computer'])
            self.assertFalse(r['action_definitions']);self.assertFalse(e.export_knowledge()['action_definitions']);self.assertIn('flindle',r['action_targets']);self.assertFalse(e.w.events)
    def test_candidate_budget_and_no_unrelated_definitions(self):
        with Engine(chronological=True) as e:
            turn(e,'My computer is offline.');turn(e,'I rebooted it.')
            r=e.acquire_support([document('a',DEFINITION)],topics=['computer'],max_candidates=0)
            self.assertFalse(r['action_definitions']);self.assertFalse(e.w.events)
            r=e.acquire_support([document('b','Zork means to restart.')],topics=['computer']);self.assertFalse(r['action_definitions'])

class GoalSeeking(unittest.TestCase):
    def start(self,e):
        turn(e,'My printer is offline.');turn(e,'My computer is offline.');turn(e,'I want my printer to be online.')
        e.acquire_support([document('first',FIRST)],topics=['printer']);return refs(e)
    def test_unmet_goal_retrieves_alternative_and_preserves_events(self):
        with Engine(chronological=True) as e:
            b=self.start(e);turn(e,'I restarted my printer.');turn(e,'My printer is offline.');turn(e,'I checked my printer.');turn(e,'My printer is offline.')
            seen=[];before=list(e.w.events);r=e.seek_goal(lambda t:seen.append(t) or [document('second',SECOND)],b,approved_ids=['second'])
            self.assertEqual(seen,['printer']);self.assertEqual(r['before']['plans'][0]['status'],'goal_not_met');self.assertEqual(r['status'],'alternative_candidate');self.assertEqual(r['after']['goal_status'],'denied');self.assertEqual(decode(r['after']['plans'][1]['next_action']).predicate,'connect');self.assertEqual(e.w.events,before);self.assertFalse(r['predicts_success'])
    def test_no_retrieval_if_candidate_available_or_goal_met_or_unobserved(self):
        with Engine(chronological=True) as e:
            b=self.start(e);seen=[];retrieve=lambda t:seen.append(t) or []
            self.assertEqual(e.seek_goal(retrieve,b,approved_ids=[])['status'],'candidate_available')
            turn(e,'I restarted my printer.');self.assertEqual(e.seek_goal(retrieve,b,approved_ids=[])['status'],'needs_goal_evidence')
            turn(e,'My printer is online.');self.assertEqual(e.seek_goal(retrieve,b,approved_ids=[])['status'],'goal_met');self.assertFalse(seen)
    def test_no_goal_is_not_goal_failure(self):
        with Engine(chronological=True) as e:
            turn(e,'My printer is offline.');seen=[];r=e.seek_goal(lambda t:seen.append(t) or [],refs(e),approved_ids=[])
            self.assertEqual(r['status'],'needs_goal_evidence');self.assertFalse(seen)

if __name__=='__main__':unittest.main()
