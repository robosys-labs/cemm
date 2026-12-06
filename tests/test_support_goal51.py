"""M51: quoted inquiries, scoped quantity/exception and native prerequisite checks."""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, Var, atom
from cemm_grounded.situations import selection
from cemm_grounded.model import decode
from cemm_grounded.audit import verify_transitions

K=lambda n:Ref(n,'kind')
def turn(e,text):return e.read(text,speaker='customer',addressee='helper')
def supported(e,node):
    p=e.ask_meaning(node);return p['status']=='supported' and e.verify(p)
def ref(e,kind):return next(r for r,v in e.w.entities.items() if v.kind==kind and not v.provisional)
def bindings(e):return {**{v.kind:r for r,v in e.w.entities.items() if v.kind!='person'},'person':e.w.speaker}
def action(p,s,o):return atom(p,subject=s,object=o)
def group(k):return atom('described_group',kind=K(k),quantity=Ref('additional','quantity'),distinction=Ref('unspecified','distinction'))
DOCS=[{'id':'manual','text':'If your account is locked, access it, then check it.'},
      {'id':'single','text':'If your account is locked, access it.'},
      {'id':'req','text':'A password is required to access an account.'}]
def start(e):
    turn(e,'My account is locked. I want my account to be unlocked.')
    r=e.acquire_support(DOCS,topics=['account','password']);assert len(r['descriptions'])==3,r

def statuses(e):
    b=bindings(e);p=e.support_progress(b)['plans'][0];o=e.support_options(b)['options'][0]
    return p,o

class SupportGoal51(unittest.TestCase):
    def test_method_inquiry_preserves_owned_description_and_exact_proof(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'How do I reset my password?');s=e.w.speaker
                a=action('reset',s,atom('possessed',subject=K('password'),owner=s));q=atom('inquiry',owner=s,content=selection(a,'how'))
                self.assertTrue(supported(e,q));self.assertFalse(supported(e,a));self.assertFalse(supported(e,atom('inquiry',owner=s,content=selection(a,'why'))))
                self.assertFalse(supported(e,atom('has',subject=s,object=K('password'))));self.assertEqual(len(e.w.entities),2)
                self.assertFalse(e.w.events or e.w.history);self.assertTrue(verify_transitions(e.w)['valid'])
                self.assertFalse(e.ask_meaning(q)['bindings'])
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(supported(e,q));e.withdraw(1);self.assertFalse(supported(e,q))
    def test_method_question_known_participant_does_not_change_state(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have a password. How do I reset my password?');s=e.w.speaker;p=ref(e,'password')
            a=action('reset',s,p);q=atom('inquiry',owner=s,content=selection(a,'how'))
            self.assertTrue(supported(e,q));self.assertFalse(supported(e,a));self.assertFalse(e.w.events)
    def test_additional_quantified_request_preserves_scope(self):
        for sentence,k in [('Could you please provide more details?','detail'),('Please provide more messages.','message'),('Please check more devices.','device')]:
            with self.subTest(sentence=sentence),Engine(chronological=True,diagnostics=False) as e:
                turn(e,sentence);a=action('check' if 'check' in sentence else 'provide',e.w.addressee,group(k));q=Form('request',(a,))
                self.assertTrue(supported(e,q));self.assertFalse(supported(e,a));self.assertFalse(e.w.events or e.w.history)
                self.assertFalse(supported(e,Form('request',(action(a.predicate,e.w.addressee,atom('described_group',kind=K(k),quantity=Ref('plural','quantity'),distinction=Ref('distinct','distinction'))),))))
    def test_exception_native_order_and_modal_clarification(self):
        a=action('cancel',K('customer'),K('order'));cond=atom('state',subject=K('order'),dimension='complete',value=True);perm=Form('permitted',(a,));q=Form('unless',(cond,perm))
        for sentence in ['A customer is permitted to cancel an order unless the order is complete.','Unless the order is complete, a customer is permitted to cancel an order.','A customer can cancel an order unless the order is complete.']:
            with self.subTest(sentence=sentence),Engine(diagnostics=False) as e:
                e.read(sentence)
                if 'can cancel' in sentence:
                    self.assertEqual(len(e.clarifications()),1);self.assertEqual(e.clarifications()[0]['kind'],'modality');self.assertFalse(supported(e,q));e.respond(e.clarifications()[0],{'sense':'permitted'})
                self.assertTrue(supported(e,q));self.assertFalse(supported(e,perm));self.assertFalse(supported(e,cond));self.assertFalse(supported(e,Form('unless',(perm,cond))))
                self.assertFalse(e.w.entities or e.w.events or e.w.history)
    def test_prerequisite_blocks_both_options_and_ordered_steps(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e)
            for text,status in [(None,'needs_resource_binding'),('I have a password.','needs_resource_observation'),('My password is available.','candidate'),('My password is unavailable.','resource_obstructed')]:
                if text:turn(e,text)
                p,o=statuses(e);self.assertEqual((p['status'],o['status']),(status,status));self.assertEqual('next_action' in p,status=='candidate')
                for row in (p['steps'][0]['prerequisites'][0],o['prerequisites'][0]):self.assertTrue(e.verify(row['source_proof']))
                self.assertFalse(e.w.events)
            self.assertTrue(verify_transitions(e.w)['valid'])
    def test_resource_cannot_be_borrowed_from_an_unrelated_actor(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);e.read('I have a password. My password is available.',speaker='helper',addressee='customer');b=bindings(e);b['person']=e.w.addressee
            p=e.support_progress(b)['plans'][0];self.assertEqual(p['status'],'needs_resource_observation');self.assertFalse('next_action' in p)
    def test_prerequisite_not_retroactive_and_source_withdrawal(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);turn(e,'I accessed my account.');p,_=statuses(e)
            self.assertEqual(p['steps'][0]['status'],'observed');self.assertEqual(decode(p['next_action']).predicate,'check')
            record=next(i+1 for i,r in enumerate(e.records) if r.get('external_source',{}).get('document')=='req');e.withdraw(record)
            b=bindings(e);p=e.support_progress(b,after_step=e.w.step)['plans'][0];self.assertEqual(p['status'],'candidate');self.assertFalse(p['steps'][0]['prerequisites'])
            self.assertEqual(len(e.w.events),1)
    def test_goal_search_does_not_treat_missing_resource_as_failed_action(self):
        with Engine(chronological=True,diagnostics=False) as e:
            start(e);calls=[];r=e.seek_goal(lambda t:calls.append(t) or [],bindings(e),approved_ids=[])
            self.assertEqual(r['status'],'needs_resource_evidence');self.assertFalse(calls);self.assertFalse(e.w.events)

if __name__=='__main__':unittest.main()
