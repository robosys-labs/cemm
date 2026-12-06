"""M55: discover native intermediate actions, preserve hypothetical scope."""
from copy import deepcopy
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Gap, atom
from cemm_grounded.model import decode
from cemm_grounded.seed import load_seed
from cemm_grounded.audit import verify_transitions

def turn(e,text):return e.read(text,speaker='customer',addressee='helper')
def ref(e,k):return next(r for r,v in e.w.entities.items() if v.kind==k and not v.provisional)
def goal(e):return next(dict(n.roles)['content'] for n,_ in e.w.claims.values() if getattr(n,'predicate',None)=='goal')
def routes(r):return [[a.predicate for a in decode(x['actions'])] for x in r['routes']]
def snap(e):return deepcopy((e.seq,e.w.claims,e.w.entities,e.w.history,e.w.events,e.w.gaps))

class NativeGoalRoutes55(unittest.TestCase):
    def test_intermediate_action_discovered_and_no_actual_transition(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is locked. My door is closed. I want my door to be open.');g=goal(e);before=snap(e);r=e.plan_goal(g)
            self.assertEqual(r['status'],'routes_found');self.assertEqual(routes(r),[['unlock','open']]);self.assertTrue(r['search_complete']);self.assertTrue(e.verify(r['goal_proof']));self.assertEqual([a.predicate for a in decode(r['shared_intermediate_actions'])],['unlock'])
            sim=r['routes'][0]['simulation'];self.assertEqual(sim['steps'][1]['guards'][0]['evidence'],['prediction:step:1']);self.assertEqual(sim,e.simulate_sequence(decode(r['routes'][0]['actions'])));self.assertFalse(r['committed'] or r['authorizes_action'] or r['actual_occurrence']);self.assertEqual(before,snap(e));self.assertEqual(e.ask_meaning(g)['status'],'denied');self.assertTrue(verify_transitions(e.w)['valid'])
            turn(e,'My door is unlocked.');r=e.plan_goal(g);self.assertEqual(routes(r),[['open']]);self.assertFalse(r['shared_intermediate_actions']);turn(e,'My door is open.');self.assertEqual(e.plan_goal(g)['status'],'goal_observed')
    def test_unknown_guard_and_budget_are_not_impossibility(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is closed. I want my door to be open.');g=goal(e);r=e.plan_goal(g);self.assertEqual(r['status'],'needs_action_evidence');self.assertFalse(r['routes']);self.assertTrue(any(x['dimension']=='locked' for x in r['open_constraints']));self.assertFalse(e.w.events)
            turn(e,'My door is locked.');r=e.plan_goal(g,max_steps=1);self.assertEqual(r['status'],'search_budget_exhausted');self.assertFalse(r['search_complete']);self.assertFalse(r['shared_intermediate_actions']);self.assertEqual(e.plan_goal(g,max_simulations=1)['status'],'search_budget_exhausted')
            with self.assertRaises(Gap):e.plan_goal(g,max_steps=0)
    def test_action_goal_requires_a_new_occurrence(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is unlocked. I opened my door. My door is locked. I want to open my door.');g=goal(e);r=e.plan_goal(g);self.assertEqual(routes(r),[['unlock','open']]);self.assertEqual(len(e.w.events),1)
            turn(e,'I unlocked my door. I opened my door.');r=e.plan_goal(g);self.assertEqual(r['status'],'goal_observed');self.assertTrue(e.verify(r['occurrence_proof']));self.assertEqual(len(e.w.events),3)
    def test_explicit_permission_blocks_route(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is locked. My door is closed. I want my door to be open. I am not allowed to unlock my door.');g=goal(e);r=e.plan_goal(g);self.assertFalse(r['routes']);self.assertTrue(any(x['status']=='modal_permitted_denied' for x in r['blockers']));self.assertFalse(e.w.events)
            e.withdraw(4);self.assertEqual(routes(e.plan_goal(g)),[['unlock','open']])
    def test_acquired_resource_requirement_reused_by_route_search(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My account is locked. I want my account to be unlocked.');g=goal(e);docs=[{'id':'password','text':'A password is required to unlock the account.'}];a=e.acquire_support(docs,topics=['password','account']);self.assertEqual(len(a['descriptions']),1)
            r=e.plan_goal(g);self.assertFalse(r['routes']);self.assertTrue(any(b['status']=='needs_resource_binding' for b in r['blockers']))
            turn(e,'I have a password. My password is available.');r=e.plan_goal(g);self.assertEqual(routes(r),[['unlock']]);resource=r['routes'][0]['action_evidence'][0]['resources'][0];self.assertTrue(e.verify(resource['source_proof']));self.assertEqual(resource['status'],'resource_evidence_present')
            turn(e,'My password is unavailable.');self.assertFalse(e.plan_goal(g)['routes']);idx=next(i+1 for i,r in enumerate(e.records) if r.get('external_source',{}).get('document')=='password');e.withdraw(idx);self.assertEqual(routes(e.plan_goal(g)),[['unlock']])
    def test_resource_typing_preserves_quantified_scope(self):
        from cemm_grounded import Form, Var
        with Engine(diagnostics=False) as e:
            e.read('A key is required to unlock a door.');v=Var('door');k=lambda n:Ref(n,'kind');body=Form('exists',(atom('unlock',subject=k('person'),object=v),),v,k('door'));q=atom('prerequisite',subject=k('key'),object=body);p=e.ask_meaning(q)
            self.assertEqual(p['status'],'supported');self.assertTrue(e.verify(p));self.assertEqual(e.ask_meaning(body)['status'],'unknown');self.assertFalse(e.w.events or e.w.entities)
    def test_scoped_requirement_is_not_silently_ignored_or_universalized(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is locked. My door is closed. I want my door to be open.');g=goal(e)
            result=e.acquire_support([{'id':'key','text':'A key is required to unlock a door.'}],topics=['key','door']);self.assertEqual(len(result['descriptions']),1)
            r=e.plan_goal(g);self.assertFalse(r['routes']);row=next(b['resources'][0] for b in r['blockers'] if b['status']=='needs_requirement_scope');self.assertTrue(e.verify(row['scoped_source_proof']));self.assertEqual(row['source_proof']['status'],'unknown');self.assertFalse(e.w.events)
    def test_alternatives_come_from_contracts_not_action_names(self):
        seed=load_seed();seed['frames']['release_latch']=deepcopy(seed['frames']['unlock']);seed['frames']['release_latch']['forms']=[]
        with Engine(chronological=True,diagnostics=False,seed=seed) as e:
            turn(e,'My door is locked. My door is closed. I want my door to be open.');r=e.plan_goal(goal(e));self.assertEqual({tuple(x) for x in routes(r)},{('unlock','open'),('release_latch','open')});self.assertFalse(r['shared_intermediate_actions']);self.assertTrue(r['search_complete']);self.assertFalse(e.w.events)
    def test_no_unstated_goal_and_reuse_for_account(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My account is locked.');g=atom('state',subject=ref(e,'account'),dimension='locked',value=False);self.assertEqual(e.plan_goal(g)['status'],'needs_goal_evidence')
            turn(e,'I want my account to be unlocked.');self.assertEqual(routes(e.plan_goal(g)),[['unlock']]);self.assertFalse(e.w.events)
    def test_existing_seek_goal_selects_native_route_before_retrieval(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My door is locked. My door is closed. I want my door to be open.');calls=[];b={'person':e.w.speaker,'door':ref(e,'door')};r=e.seek_goal(lambda t:calls.append(t) or [],b,approved_ids=[]);self.assertEqual(r['status'],'native_candidate_available');self.assertEqual(routes(r['native_plan']),[['unlock','open']]);self.assertFalse(calls or e.w.events)
            turn(e,'My door is unlocked.');self.assertEqual(routes(e.seek_goal(lambda t:[],b,approved_ids=[])['native_plan']),[['open']]);turn(e,'My door is open.');self.assertEqual(e.seek_goal(lambda t:[],b,approved_ids=[])['status'],'goal_met')
    def test_journal_reopen_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'My door is locked. My door is closed. I want my door to be open.');g=goal(e);self.assertEqual(routes(e.plan_goal(g)),[['unlock','open']])
            with Engine(db,diagnostics=False) as e:
                self.assertEqual(routes(e.plan_goal(g)),[['unlock','open']]);e.withdraw(3);self.assertEqual(e.plan_goal(g)['status'],'needs_goal_evidence')
if __name__=='__main__':unittest.main()
