"""M54: local prerequisites, explicit action goals, and temporal evidence."""
import tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,atom
from cemm_grounded.model import decode
from cemm_grounded.audit import verify_transitions
K=lambda n:Ref(n,'kind')
def turn(e,text,speaker='customer',addressee='helper'):return e.read(text,speaker=speaker,addressee=addressee)
def ref(e,k):return next(r for r,v in e.w.entities.items() if v.kind==k and not v.provisional)
def action(e,p,k):return atom(p,subject=e.w.speaker,object=ref(e,k))
def verify(e,q,status='supported'):
    r=e.ask(q) if isinstance(q,str) else e.ask_meaning(q);return r['status']==status and e.verify(r)
DOCS=[{'id':'requirement','text':'A password is required to access an account.'}]
def setup(e):
    turn(e,'My account is locked.');e.acquire_support(DOCS,topics=['account','password'])
class NecessityTemporal54(unittest.TestCase):
    def test_contextual_requirement_query_withdrawal_and_cutoff(self):
        with Engine(chronological=True,diagnostics=False) as e:
            setup(e);q='Do I need a password to access my account?';r=e.ask(q);self.assertEqual(r['status'],'supported');self.assertTrue(e.verify(r));self.assertEqual(decode(r['query']),atom('prerequisite',subject=K('password'),object=action(e,'access','account')))
            self.assertTrue(any(p['rule']=='contextual_prerequisite' for p in r['projection'].values()));self.assertFalse(e.verify({**r,'status':'denied'}))
            self.assertEqual(e.ask(q,at=1)['status'],'unknown');self.assertEqual(e.ask('Do I need a key to access my account?')['status'],'unknown');self.assertFalse(e.w.events)
            idx=next(i+1 for i,r in enumerate(e.records) if r.get('external_source',{}).get('document')=='requirement');e.withdraw(idx);self.assertEqual(e.ask(q)['status'],'unknown')
    def test_explicit_local_opposing_requirement(self):
        with Engine(chronological=True,diagnostics=False) as e:
            setup(e);turn(e,'I do not need a password to access my account.');q=atom('prerequisite',subject=K('password'),object=action(e,'access','account'));r=e.ask_meaning(q)
            self.assertEqual(r['status'],'conflict');self.assertTrue(e.verify_support(r));self.assertEqual(e.assess_action(action(e,'access','account'))['status'],'disputed_requirement')
    def test_action_goal_requires_explicit_goal_and_new_occurrence(self):
        with Engine(chronological=True,diagnostics=False) as e:
            setup(e);a=action(e,'access','account');self.assertEqual(e.assess_goal_action(a)['status'],'needs_goal_evidence');turn(e,'I accessed my account.');turn(e,'I want to access my account.')
            r=e.assess_goal_action(a);self.assertEqual(r['status'],'needs_resource_binding');self.assertTrue(e.verify(r['goal_proof']));self.assertTrue(e.verify(r['requirements'][0]['source_proof']));self.assertEqual(len(e.w.events),1)
            turn(e,'I have a password. My password is available.');r=e.assess_goal_action(a);self.assertEqual(r['requirements'][0]['status'],'resource_evidence_present');self.assertFalse(r['committed']);self.assertFalse(r['authorizes_action'])
            turn(e,'I accessed my account.');r=e.assess_goal_action(a);self.assertEqual(r['status'],'action_goal_observed');self.assertTrue(e.verify(r['occurrence_proof']));self.assertFalse(r['requirements'])
            turn(e,'I want to access my account.');self.assertNotEqual(e.assess_goal_action(a)['status'],'action_goal_observed')
    def test_repeat_occurrence_requires_distinct_observations(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is offline.');turn(e,'I restarted it again.');a=action(e,'restart','printer');q='Did I restart my printer again?';self.assertEqual(len(e.w.events),1);self.assertEqual(e.ask(q)['status'],'unknown')
            turn(e,'I restarted it again.');self.assertEqual(len(e.w.events),2);r=e.ask(q);self.assertEqual(r['status'],'supported');self.assertTrue(e.verify(r));self.assertEqual(decode(r['query']),atom('repeated_action',content=a));self.assertEqual(len({t['input'] for t in r['trace'].values() if t['rule']=='source_meaning'}),2)
            self.assertEqual(e.ask(q,at=2)['status'],'unknown');self.assertEqual(e.ask('Do I restart my printer again?')['status'],'unknown');e.withdraw(2);self.assertEqual(e.ask(q)['status'],'unknown');self.assertEqual(len(e.w.events),1)
    def test_other_actor_and_other_device_not_repetitions(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is offline. My computer is offline.');turn(e,'I restarted my printer. I restarted my computer.');turn(e,'I restarted the printer.',speaker='helper',addressee='customer');a=atom('restart',subject=e.w.addressee,object=ref(e,'printer'));r=e.ask_meaning(atom('repeated_action',content=a));self.assertEqual(r['status'],'unknown');self.assertEqual(len(e.w.events),3)
    def test_state_qualifiers_reuse_state_without_invented_history(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is already online.');self.assertTrue(verify(e,'Is my printer online?'));self.assertFalse(e.w.events);self.assertEqual(len(e.w.history[(ref(e,'printer'),'online')]),1)
            turn(e,'It is not online yet.');self.assertTrue(verify(e,'Is my printer online?','denied'));self.assertFalse(e.w.events);self.assertTrue(verify(e,'Is my printer online?', 'denied'))
            labels={dict(n.roles)['time'].name.rsplit(':',1)[-1] for n,_ in e.w.claims.values() if getattr(n,'predicate',None)=='qualified' and 'time' in dict(n.roles)};self.assertEqual(labels,{'already','not_yet'});self.assertTrue(verify_transitions(e.w)['valid'])
    def test_reopen_repetition_and_requirement(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                setup(e);turn(e,'I accessed my account. I accessed it again.');q=atom('repeated_action',content=action(e,'access','account'));self.assertTrue(verify(e,q));p=atom('prerequisite',subject=K('password'),object=action(e,'access','account'));self.assertTrue(verify(e,p))
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(verify(e,q));self.assertTrue(verify(e,p));self.assertTrue(verify_transitions(e.w)['valid'])
if __name__=='__main__':unittest.main()
