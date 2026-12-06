"""Meaning-valued requirements, shared modal dependency, and typed contextual attachments."""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Var, Form, atom, verify_transitions
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode

K=lambda n:Ref(n,'kind')
def action(p,s,o):return atom(p,subject=s,object=o)
def support(e,q):
    a=e.ask_meaning(q);return a['status']=='supported' and e.verify(a)
def turn(e,t):return e.read(t,speaker='customer',addressee='helper')
def entity(e,name):return next(r for r,v in e.w.entities.items() if v.label==name and not v.provisional)
def req(r,a):return atom('prerequisite',subject=K(r),object=a)

class SupportPrerequisite50(unittest.TestCase):
    def test_resource_requirement_not_actor_obligation(self):
        access=action('access',K('person'),K('account'));q=req('password',access)
        for text in ['A password is required to access an account.', 'To access an account, a password is required.',
                     'An identifier is needed to access an account.']:
            with self.subTest(text=text),Engine(diagnostics=False) as e:
                e.read(text);expected=q if 'password' in text else req('identifier',access)
                self.assertTrue(support(e,expected));self.assertFalse(support(e,access))
                self.assertFalse(support(e,Form('obligatory',(action('access',K('password'),K('account')),))))
                self.assertFalse(support(e,Form('obligatory',(access,))))
                self.assertFalse(e.w.events or e.w.entities);self.assertTrue(verify_transitions(e.w)['valid'])
                e.withdraw(1);self.assertFalse(support(e,expected))
    def test_requirement_and_obligation_not_conflated(self):
        with Engine(diagnostics=False) as e:
            e.read('A user is required to provide a password.')
            a=action('provide',K('user'),K('password'))
            self.assertTrue(support(e,Form('obligatory',(a,))))
            self.assertFalse(support(e,req('user',action('provide',K('person'),K('password')))))
            self.assertFalse(support(e,a))
            e.read('A device requires electricity.')
            self.assertTrue(support(e,action('requires_resource',K('device'),K('electricity'))))
            self.assertFalse(support(e,action('prerequisite',K('device'),K('electricity'))))
    def test_explicit_fronted_requirement_transfers_to_physical_domain(self):
        with Engine(diagnostics=False) as e:
            e.read('To open a door, a key is needed.')
            v=Var('door');q=req('key',Form('exists',(action('open',K('person'),v),),v,K('door')))
            self.assertTrue(support(e,q));self.assertFalse(support(e,dict(q.roles)['object']))
            self.assertFalse(e.w.events or e.w.history)
    def test_source_acquisition_and_independent_reuse(self):
        q=req('password',action('access',K('person'),K('account')))
        with Engine(diagnostics=False) as e:
            result=e.acquire_support([{'id':'manual:1','text':'A password is required to access an account.'}],topics=['password'])
            self.assertTrue(result['descriptions']);self.assertTrue(support(e,q));bundle=e.export_knowledge()
        with Engine(chronological=True,diagnostics=False) as e:
            e.import_knowledge(bundle);self.assertTrue(support(e,q));self.assertFalse(e.w.events or e.w.entities)
    def test_shared_modal_scope_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'I can receive emails but not send them.')
                s=entity(e,'customer');a=action('receive',s,K('email'));b=action('send',s,K('email'))
                qs=e.clarifications();self.assertEqual(len(qs),1);q=qs[0]
                self.assertTrue(dict(decode(q['meaning']).roles).get('shared'))
                e.respond(q,{'sense':'permitted','scope':'inner'})
                yes=Form('permitted',(a,));no=Form('permitted',(Form('not',(b,)),))
                self.assertTrue(support(e,yes));self.assertTrue(support(e,no))
                self.assertFalse(support(e,Form('not',(Form('permitted',(b,)),))));self.assertFalse(support(e,a));self.assertFalse(support(e,b));self.assertFalse(e.w.events)
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(support(e,yes));self.assertTrue(support(e,no));e.withdraw_clarification(q)
                self.assertFalse(support(e,yes));self.assertFalse(support(e,no));self.assertEqual(len(e.clarifications()),1)
    def test_repeated_modals_do_not_share_unlicensed_senses(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I can receive emails but I cannot send them.')
            qs=e.clarifications();self.assertEqual(len(qs),2)
            q=next(q for q in qs if 'scope' in q['response']);e.respond(q,{'sense':'capable','scope':'outer'})
            self.assertEqual(len(e.clarifications()),1)
    def test_known_context_attachment_not_causation_or_witness(self):
        for text,head,context in [('I have an issue with my account.','issue','account'),('I have a problem with my computer.','problem','computer')]:
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,text);s=entity(e,'customer');i=entity(e,head);pos=atom('possessed',owner=s,subject=K(context))
                self.assertTrue(support(e,atom('has',subject=s,object=i)))
                self.assertTrue(support(e,atom('in_context',subject=i,context=pos)))
                self.assertFalse(support(e,atom('cause',subject=pos,effect=i)))
                self.assertFalse(any(v.label==context for v in e.w.entities.values()));self.assertFalse(e.w.events)
                self.assertTrue(verify_transitions(e.w)['valid'])
    def test_unknown_attachment_and_negation_remain_open(self):
        for text in ['I have a box with my account.','I do not have an issue with my account.']:
            with Engine(chronological=True,diagnostics=False) as e:
                turn(e,text);self.assertTrue(e.w.gaps);self.assertFalse(any(a.predicate=='in_context' for n,_ in e.w.claims.values() for a in atoms(n)))
                self.assertFalse(e.w.events)

if __name__=='__main__':unittest.main()
