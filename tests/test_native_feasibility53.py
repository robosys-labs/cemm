"""Native guard/resource evidence and goal-relative quantity sufficiency."""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Number, Form, atom
from cemm_grounded.model import decode

K=lambda n:Ref(n,'kind')
def turn(e,text,speaker='customer',addressee='helper'):
    return e.read(text,speaker=speaker,addressee=addressee)
def ref(e,kind):return next(r for r,v in e.w.entities.items() if v.kind==kind and not v.provisional)
def action(e,p,k):return atom(p,subject=e.w.speaker,object=ref(e,k))
def verified(e,n,status='supported'):
    r=e.ask_meaning(n);return r['status']==status and e.verify(r)
DOCS=[{'id':'plan','text':'If your account is locked, access it, then check it.'},
      {'id':'single','text':'If your account is locked, access it.'},
      {'id':'req','text':'A password is required to access an account.'}]

def start(e):
    turn(e,'My account is locked. I want my account to be unlocked.')
    r=e.acquire_support(DOCS,topics=['account','password']);assert len(r['descriptions'])==3,r

def bind(e):return {'person':e.w.speaker,'account':ref(e,'account')}

class NativeFeasibility53(unittest.TestCase):
    def test_current_guard_is_not_general_capability(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have a door. My door is locked. I cannot open my door.');a=action(e,'open','door')
            r=e.assess_action(a);self.assertEqual(r['status'],'action_obstructed');self.assertEqual(r['guards'][0]['status'],'violated')
            self.assertTrue(e.verify(r['guards'][0]['proof']));self.assertEqual({x['status'] for x in r['modals'].values()},{'unknown'})
            q=next(q for q in e.clarifications() if q['kind']=='modality');self.assertIn('locked',q['question']);self.assertEqual(q['native_guards'][0]['status'],'violated')
            self.assertFalse(e.w.events);self.assertFalse(r['authorizes_action'] or r['committed'])
            turn(e,'My door is unlocked.');r=e.assess_action(a);self.assertEqual(r['status'],'compatible');self.assertEqual(r['modals']['capable']['status'],'unknown')
            self.assertFalse(verified(e,a));self.assertFalse(e.w.events)
    def test_permission_is_not_simulation(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have a door. My door is unlocked. I am not allowed to open my door.');a=action(e,'open','door')
            r=e.assess_action(a);self.assertEqual(r['status'],'compatible');self.assertEqual(r['modals']['permitted']['status'],'denied');self.assertEqual(r['modals']['capable']['status'],'unknown');self.assertFalse(r['authorizes_action'])
    def test_missing_guard_is_not_violated(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have a door.');a=action(e,'open','door');r=e.assess_action(a);self.assertEqual(r['status'],'needs_action_evidence');self.assertEqual(r['guards'][0]['status'],'unknown');self.assertFalse(e.w.events)
    def test_inferred_resource_binding_and_source_withdrawal(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);a=action(e,'access','account')
            self.assertEqual(e.assess_action(a)['status'],'needs_resource_binding')
            turn(e,'I have a password.');self.assertEqual(e.assess_action(a)['status'],'needs_resource_observation')
            turn(e,'My password is available.');r=e.assess_action(a);self.assertEqual(r['resources'][0]['binding'],'verified_association');self.assertEqual(r['resources'][0]['status'],'resource_evidence_present')
            self.assertEqual(e.support_progress(bind(e))['plans'][0]['status'],'candidate');self.assertEqual(e.support_options(bind(e))['options'][0]['status'],'candidate')
            turn(e,'My password is unavailable. I cannot access my account.');r=e.assess_action(a);self.assertEqual(r['status'],'resource_obstructed')
            q=next(q for q in e.clarifications() if q['kind']=='modality');self.assertEqual(q['native_resources'][0]['status'],'resource_obstructed');self.assertFalse(e.w.events)
            idx=next(i+1 for i,r in enumerate(e.records) if r.get('external_source',{}).get('document')=='req');e.withdraw(idx)
            self.assertFalse(e.assess_action(a)['resources'])
    def test_other_actor_resource_and_ambiguous_binding(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);a=action(e,'access','account');turn(e,'I have a password. My password is unavailable.',speaker='helper',addressee='customer')
            self.assertEqual(e.assess_action(a)['status'],'needs_resource_binding')
            self.assertEqual(e.assess_action(a,bindings={'password':ref(e,'password')})['status'],'needs_resource_observation')
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);a=action(e,'access','account');turn(e,'I have a password. I have a password.')
            self.assertEqual(e.assess_action(a)['status'],'needs_resource_binding');self.assertEqual(len(e.assess_action(a)['resources'][0]['candidates']),2)
    def test_planner_uses_native_guard(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is locked. I want my door to be open.')
            docs=[{'id':'plan','text':'If your door is locked, open it, then check it.'},{'id':'single','text':'If your door is locked, open it.'}]
            r=e.acquire_support(docs,topics=['door']);self.assertEqual(len(r['descriptions']),2)
            b={'person':e.w.speaker,'door':ref(e,'door')};p=e.support_progress(b)['plans'][0];o=e.support_options(b)['options'][0]
            self.assertEqual((p['status'],o['status']),('action_obstructed','action_obstructed'));self.assertFalse('next_action' in p);self.assertFalse(e.w.events)
    def test_bound_count_computation_and_goal_sufficiency(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have three messages.');self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown')
            for text,status in [('Do I have at least three messages?','supported'),('Do I have at least four messages?','denied'),('Do I have at most three messages?','supported'),('Do I have at most two messages?','denied')]:
                r=e.ask(text);self.assertEqual(r['status'],status);self.assertTrue(e.verify(r))
            turn(e,'I need at least three messages.');r=e.ask('Do I have enough messages?');self.assertEqual(r['status'],'supported');self.assertTrue(e.verify(r));self.assertEqual(len({t['input'] for t in r['trace'].values() if t['rule']=='source_meaning'}),2)
            self.assertFalse(e.verify({**r,'status':'denied'}));self.assertFalse(e.w.events)
            turn(e,'I have one message.');self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown')
            e.withdraw(3);self.assertEqual(e.ask('Do I have enough messages?')['status'],'supported');e.withdraw(2);self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown')
    def test_sufficiency_does_not_invent_target_or_inventory(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I need at least three messages.');self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown');self.assertEqual(e.ask('Do I have three messages?')['status'],'unknown')
            turn(e,'I have two messages.');r=e.ask('Do I have enough messages?');self.assertEqual(r['status'],'denied');self.assertTrue(e.verify(r))
            turn(e,'I need at least one message.');self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown')
    def test_disputed_bound_invalidates_computed_sufficiency(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have three messages. I need at least three messages.')
            self.assertEqual(e.ask('Do I have enough messages?')['status'],'supported')
            turn(e,'I have at most two messages.')
            conflict=e.ask('Do I have at most two messages?');self.assertEqual(conflict['status'],'conflict');self.assertTrue(e.verify_support(conflict))
            self.assertEqual(e.ask('Do I have enough messages?')['status'],'unknown')
            e.withdraw(3);self.assertEqual(e.ask('Do I have enough messages?')['status'],'supported')

    def test_reopen_and_historical_sufficiency(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'I have four messages. I need at least three messages.');q=e.ask('Do I have enough messages?');self.assertTrue(e.verify(q));self.assertEqual(e.ask('Do I have enough messages?',at=1)['status'],'unknown')
            with Engine(db,diagnostics=False) as e:
                q=e.ask('Do I have enough messages?');self.assertEqual(q['status'],'supported');self.assertTrue(e.verify(q))

if __name__=='__main__':unittest.main()
