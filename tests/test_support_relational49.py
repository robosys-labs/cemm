"""Support relationship, explicit outcome and generic scope invariants."""
import tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,atom,verify_transitions
from cemm_grounded.grounding import atoms
from cemm_grounded.situations import qualified

K=lambda x:Ref(x,'kind')
def read(e,t):return e.read(t,speaker='customer',addressee='helper')
def entity(e,label):return next(r for r,v in e.w.entities.items() if v.label==label and not v.provisional)
def support(e,n):
    a=e.ask_meaning(n);return a['status']=='supported' and e.verify(a)
def state(r,value):return atom('state',subject=r,dimension='working',value=value)
def relation(s,o):return atom('connect',subject=s,object=o)

class SupportRelational49(unittest.TestCase):
    def test_endpoint_state_not_performed_action(self):
        with Engine(chronological=True,diagnostics=False) as e:
            read(e,'The phone is connected to the network.')
            p,n=entity(e,'phone'),entity(e,'network')
            self.assertTrue(support(e,relation(p,n)))
            self.assertFalse(support(e,relation(n,p)))
            self.assertFalse(support(e,Form('past',(relation(p,n),))))
            self.assertFalse(e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
            e.withdraw(1);self.assertFalse(support(e,relation(p,n)))
    def test_endpoint_relation_transfer_and_scopes(self):
        with Engine(chronological=True,diagnostics=False) as e:
            read(e,'The computer is offline. The router is online.')
            c,r=entity(e,'computer'),entity(e,'router')
            read(e,'The computer is not connected to the router.')
            self.assertTrue(support(e,Form('not',(relation(c,r),))))
            self.assertFalse(support(e,relation(c,r)))
            self.assertFalse(e.w.events)
        with Engine(diagnostics=False) as e:
            e.read('A computer is connected to a network.')
            self.assertTrue(support(e,relation(K('computer'),K('network'))))
            self.assertFalse(e.w.events or e.w.entities)
    def test_reported_transition_and_temporal_anchor(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                read(e,'The application stopped working after the update.')
                app,update=entity(e,'application'),entity(e,'update')
                self.assertEqual(e.w.entities[update].kind,'event')
                self.assertTrue(support(e,state(app,False)))
                self.assertFalse(support(e,state(app,True)))
                self.assertEqual(len(e.w.events),1)
                transition=e.w.events[0].meaning
                self.assertEqual(transition.predicate,'acquire_state')
                self.assertEqual(dict(transition.roles)['subject'],app)
                self.assertEqual(len(e.w.history[(app,'working')]),1)
                anchor=atom('happen',subject=update)
                root=Form('after',(qualified(transition,True),qualified(anchor)))
                self.assertTrue(support(e,root));self.assertTrue(verify_transitions(e.w)['valid'])
                self.assertFalse(any(a.predicate=='update' for x in e.w.events for a in atoms(x.meaning)))
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(support(e,state(app,False)));self.assertTrue(support(e,root))
                e.withdraw(1);self.assertFalse(support(e,state(app,False)))
                self.assertFalse(e.w.events)
    def test_cessation_is_not_historical_insertion_or_person_failure(self):
        with Engine(chronological=True,diagnostics=False) as e:
            read(e,'The printer is working. The printer stopped working yesterday.')
            p=entity(e,'printer')
            self.assertTrue(support(e,state(p,True)));self.assertFalse(support(e,state(p,False)))
            self.assertFalse(e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
        with Engine(chronological=True,diagnostics=False) as e:
            read(e,'I stopped working.')
            p=entity(e,'customer');self.assertFalse(e.w.values(p,'working'))
            self.assertFalse(any(x.meaning.predicate=='acquire_state' for x in e.w.events))
    def test_cessation_is_not_effect_under_negation(self):
        with Engine(chronological=True,diagnostics=False) as e:
            read(e,'The printer is working. The printer did not stop working.')
            p=entity(e,'printer');self.assertEqual([v for v,_ in e.w.values(p,'working')],[True])
            self.assertFalse(e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_generic_conditional_does_not_invent_scene(self):
        with Engine(diagnostics=False) as e:
            e.read('If the payment fails, the customer receives a message.')
            a=atom('fail',subject=K('payment'));b=atom('receive',subject=K('customer'),object=K('message'))
            self.assertTrue(support(e,Form('if',(a,b))))
            self.assertFalse(support(e,a));self.assertFalse(support(e,b))
            self.assertFalse(e.w.entities or e.w.events or e.w.history)
            e.withdraw(1);self.assertFalse(support(e,Form('if',(a,b))))
    def test_generic_conditional_transfer(self):
        with Engine(diagnostics=False) as e:
            e.read('If the router is offline, the user checks the router.')
            a=atom('state',subject=K('router'),dimension='online',value=False)
            b=atom('check',subject=K('user'),object=K('router'))
            self.assertTrue(support(e,Form('if',(a,b))))
            self.assertFalse(support(e,b));self.assertFalse(e.w.entities or e.w.events)

if __name__=='__main__':unittest.main()
