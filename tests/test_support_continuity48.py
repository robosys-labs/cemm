"""Support meaning survives temporal qualifiers, incomplete attachments and modality.
No inferred customer event, historical side effect or fabricated modal choice.
"""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom, verify_transitions
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode

K=lambda n:Ref(n,'kind')
def turn(e,t):return e.read(t,speaker='customer',addressee='helper')
def entity(e,label):return next(r for r,v in e.w.entities.items() if v.label==label and not v.provisional)
def state(ref,dimension,value=True):return atom('state',subject=ref,dimension=dimension,value=value)
def supported(e,node):
    ans=e.ask_meaning(node);return ans['status']=='supported' and e.verify_support(ans)
def roots(e):return [n for tr,(n,_) in e.w.claims.items() if e.w.traces[tr].rule=='source_meaning']
def modals(e):return set(a for n in roots(e) for a in atoms(n) if a.predicate=='modal_unspecified')

class SupportContinuity48(unittest.TestCase):
    def test_current_state_and_continuation(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is offline. My computer is offline. I checked my printer. It is online now.')
            printer=entity(e,'printer');computer=entity(e,'computer')
            self.assertTrue(supported(e,state(printer,'online')));self.assertTrue(supported(e,state(computer,'online',False)))
            self.assertFalse(supported(e,state(printer,'online',False)))
            turn(e,'My order is still pending.');order=entity(e,'order')
            self.assertTrue(supported(e,state(order,'pending')))
            self.assertEqual(len(e.w.history[(order,'pending')]),1) # no invented prior interval
            qualifiers=[dict(a.roles)['time'] for n in roots(e) for a in atoms(n) if a.predicate=='qualified' and 'time' in dict(a.roles)]
            self.assertTrue(any(q.name.endswith(':present') for q in qualifiers));self.assertTrue(any(q.name.endswith(':continuing') for q in qualifiers))
            self.assertTrue(verify_transitions(e.w)['valid'])
    def test_historical_report_is_not_a_current_effect(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My password is valid.');password=entity(e,'password');customer=entity(e,'customer')
            turn(e,'I reset my password yesterday.')
            q=Form('past',(atom('reset',subject=customer,object=password),))
            self.assertTrue(supported(e,q));self.assertTrue(supported(e,state(password,'valid')))
            self.assertEqual(len(e.w.events),0);self.assertFalse(e.w.invalidations)
            self.assertTrue(verify_transitions(e.w)['valid']);e.withdraw(2);self.assertFalse(supported(e,q))
    def test_temporal_qualifier_preserves_unknown_property(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is still zindle.')
            self.assertIn('unknown_property:zindle',[g['reason'] for g in e.w.gaps]);self.assertFalse(e.w.history)
            root=decode(e.w.gaps[-1]['detail']['meaning']);self.assertEqual(root.predicate,'qualified')
            self.assertTrue(dict(root.roles)['time'].name.endswith(':continuing'))
    def test_scoped_possession_is_not_an_assertion(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I cannot access my account.');customer=entity(e,'customer')
            possession=atom('possessed',subject=K('account'),owner=customer)
            action=atom('access',subject=customer,object=possession)
            self.assertIn(atom('modal_unspecified',form='can',negated=True,content=action),modals(e))
            self.assertFalse(any(v.label=='account' for v in e.w.entities.values()))
            self.assertFalse(supported(e,action));self.assertFalse(e.w.events)
            q=e.assess_turn()['questions'][0];self.assertEqual(q['kind'],'modality');e.respond(q,{'sense':'capable','scope':'outer'})
            self.assertTrue(supported(e,Form('not',(Form('capable',(action,)),))))
            self.assertFalse(e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_nominal_attachment_preserves_head_and_scoped_operand(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have a box with my account.');customer=entity(e,'customer');issue=entity(e,'box')
            q=atom('has',subject=customer,object=issue);a=e.ask_meaning(q)
            self.assertEqual(a['status'],'supported');self.assertTrue(e.verify_support(a));self.assertFalse(e.verify(a))
            fragment=decode(e.w.gaps[-1]['detail']['attachment']);self.assertEqual(dict(fragment.roles)['subject'],issue)
            self.assertEqual(dict(fragment.roles)['operand'],atom('possessed',subject=K('account'),owner=customer))
            self.assertFalse(any(v.label=='account' for v in e.w.entities.values()));self.assertFalse(e.w.events)
            self.assertEqual(e.assess_turn()['questions'][0]['kind'],'construction')
            self.assertTrue(verify_transitions(e.w)['valid'])
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I do not have an issue with my account.')
            self.assertFalse(any(a.predicate=='has' for n in roots(e) for a in atoms(n)))
            self.assertEqual(e.assess_turn()['status'],'needs_clarification')
    def test_modal_contrast_clarifies_both_actions_and_replays(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'case.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'I can receive emails but not send them.');customer=entity(e,'customer')
                receive=atom('receive',subject=customer,object=K('email'));send=atom('send',subject=customer,object=K('email'))
                self.assertEqual({dict(a.roles)['content'] for a in modals(e)},{receive,send})
                self.assertFalse(e.w.gaps);self.assertFalse(supported(e,receive));self.assertFalse(supported(e,send))
                self.assertEqual(len(e.assess_turn()['questions']),1)
                for _ in range(1):
                    q=e.assess_turn()['questions'][0];r=dict(decode(q['meaning']).roles)
                    reply={'sense':'capable'}
                    if r.get('negated'):reply['scope']='outer'
                    e.respond(q,reply)
                self.assertEqual(e.assess_turn()['status'],'no_detected_gap')
                can_receive=Form('capable',(receive,));cannot_send=Form('not',(Form('capable',(send,)),))
                self.assertTrue(supported(e,can_receive));self.assertTrue(supported(e,cannot_send));self.assertFalse(e.w.events)
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(supported(e,can_receive));self.assertTrue(supported(e,cannot_send));self.assertFalse(e.w.events)
                e.withdraw(1);self.assertFalse(supported(e,can_receive));self.assertFalse(supported(e,cannot_send))
    def test_independent_failed_conjunct_does_not_erase_first(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,"I can't send emails and I get this message - Sending of the message failed.")
            action=atom('send',subject=entity(e,'customer'),object=K('email'))
            self.assertIn(atom('modal_unspecified',form='can',negated=True,content=action),modals(e))
            self.assertTrue(any(g['reason'].startswith('unresolved_fragment:coordinated_clause:') for g in e.w.gaps))
            q=next(q for q in e.assess_turn()['questions'] if q['kind']=='modality');e.respond(q,{'sense':'capable','scope':'outer'})
            self.assertTrue(supported(e,Form('not',(Form('capable',(action,)),))))
            self.assertFalse(supported(e,action));self.assertFalse(e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_singular_instance_does_not_license_plural_ellipsis(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have an email. I can receive the email but not send them.')
            self.assertFalse(any(dict(a.roles)['content'].predicate=='send' for a in modals(e)))
            self.assertTrue(e.w.gaps);self.assertFalse(e.w.events)

if __name__=='__main__':unittest.main()
