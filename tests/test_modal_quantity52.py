"""M52 native modality convergence and relative quantities."""
import tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Number,atom
from cemm_grounded.audit import verify_transitions
from cemm_grounded.relational import report

K=lambda name:Ref(name,'kind')
F=lambda op,*args:Form(op,args)

def turn(e,text,speaker='customer',addressee='helper'):
    return e.read(text,speaker=speaker,addressee=addressee)

def supported(e,node):
    answer=e.ask_meaning(node)
    return answer['status']=='supported' and e.verify(answer)

def group(k,q='additional'):
    return atom('described_group',kind=K(k),quantity=Ref(q,'quantity'),distinction=Ref('unspecified','distinction'))

def action(p,s,o):return atom(p,subject=s,object=o)

def modal_questions(e):return [q for q in e.clarifications() if q['kind']=='modality']

def contextual(e):
    roots,prov=e.w.projected()
    return [(r.node,prov[r.id]) for r in roots if prov[r.id]['rule']=='contextual_modal_resolution']

class ModalQuantity52(unittest.TestCase):
    def test_shared_native_modality_converges_in_either_order(self):
        for sentences in [('I am not able to send emails.','I can receive emails but not send them.'),('I can receive emails but not send them.','I am not able to send emails.')]:
            with self.subTest(sentences=sentences),Engine(chronological=True,diagnostics=False) as e:
                for text in sentences:turn(e,text)
                receive=action('receive',e.w.speaker,K('email'));send=action('send',e.w.speaker,K('email'))
                yes=F('capable',receive);no=F('not',F('capable',send))
                self.assertTrue(supported(e,yes));self.assertTrue(supported(e,no));self.assertEqual(len(contextual(e)),2)
                p=e.ask_meaning(yes);self.assertTrue(any(row['rule']=='contextual_modal_resolution' for row in p['projection'].values()))
                self.assertTrue(set(sentences)<=set(row['text'] for row in p['trace'].values()))
                self.assertFalse(modal_questions(e));self.assertFalse(supported(e,F('permitted',receive)))
                self.assertFalse(supported(e,receive));self.assertFalse(supported(e,send));self.assertFalse(e.w.events)
                self.assertTrue(verify_transitions(e.w)['valid'])
    def test_permission_is_not_ability_and_shared_scope_is_preserved(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am not allowed to send emails. I can receive emails but not send them.')
            receive=action('receive',e.w.speaker,K('email'));send=action('send',e.w.speaker,K('email'))
            self.assertTrue(supported(e,F('permitted',receive)));self.assertTrue(supported(e,F('not',F('permitted',send))))
            self.assertFalse(supported(e,F('capable',receive)));self.assertFalse(modal_questions(e));self.assertFalse(e.w.events)
            roots,prov=e.w.projected();root=next(r.node for r in roots if prov[r.id]['rule']=='contextual_modal_composition')
            self.assertTrue(supported(e,root))
    def test_conflicting_or_competing_modal_context_reopens(self):
        for other in ['I am allowed to send emails.','I am able to send emails.']:
            with self.subTest(other=other),Engine(chronological=True,diagnostics=False) as e:
                turn(e,'I am not able to send emails. I can receive emails but not send them.')
                q=F('capable',action('receive',e.w.speaker,K('email')));self.assertTrue(supported(e,q))
                turn(e,other);self.assertFalse(supported(e,q));self.assertTrue(modal_questions(e));self.assertFalse(contextual(e))
    def test_reopen_withdraw_and_historical_cutoff(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'episode.db'
            with Engine(db,chronological=True,diagnostics=False) as e:
                turn(e,'I can receive emails but not send them.');q=F('capable',action('receive',e.w.speaker,K('email')))
                self.assertFalse(supported(e,q));turn(e,'I am not able to send emails.');self.assertTrue(supported(e,q))
                self.assertEqual(e.ask_meaning(q,at=1)['status'],'unknown')
            with Engine(db,diagnostics=False) as e:
                self.assertTrue(supported(e,q));e.withdraw(2);self.assertFalse(supported(e,q));self.assertEqual(len(modal_questions(e)),1)
    def test_context_must_be_about_same_participants_and_positive_source(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am not able to send emails.',speaker='helper',addressee='customer')
            turn(e,'I can receive emails but not send them.')
            self.assertFalse(contextual(e));self.assertEqual(len(modal_questions(e)),1)
            self.assertFalse(supported(e,F('capable',action('receive',e.w.speaker,K('email')))))
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'If I am not able to send emails, I check my computer.')
            turn(e,'I can receive emails but not send them.')
            self.assertFalse(contextual(e));self.assertTrue(modal_questions(e))
    def test_independent_modals_do_not_share_and_negation_requires_scope_evidence(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am not able to send emails. I can receive emails but I cannot send them.')
            self.assertEqual(len(contextual(e)),1);self.assertEqual(len(modal_questions(e)),1)
            self.assertFalse(supported(e,F('capable',action('receive',e.w.speaker,K('email')))))
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am able to receive emails. I can receive emails but not send them.')
            self.assertEqual(len(contextual(e)),1);self.assertEqual(len(modal_questions(e)),1)
            self.assertFalse(supported(e,F('not',F('capable',action('send',e.w.speaker,K('email'))))))
    def test_mass_and_count_relative_requests(self):
        for text,k,d in [('Can you please provide more information?','information','additional'),('Please provide more water.','water','additional'),('Please provide more messages.','message','additional'),('Please provide fewer messages.','message','reduced'),('Please provide less water.','water','reduced')]:
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,text);a=action('provide',e.w.addressee,group(k,d))
                self.assertTrue(supported(e,F('request',a)));self.assertFalse(supported(e,a));self.assertFalse(e.w.events)
                self.assertFalse(e.clarifications())
                self.assertFalse(supported(e,F('request',action('provide',e.w.addressee,group(k,'reduced' if d=='additional' else 'additional')))))
    def test_measured_relative_count_and_contract(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'Please provide two more messages.');g=group('message');m=atom('measured_group',group=g,count=Number(2));q=F('request',action('provide',e.w.addressee,m))
            self.assertTrue(supported(e,q));self.assertFalse(e.w.events)
            for number in (Number(0),Number(-2),Number('3/2'),Number(2,'L')):
                bad=atom('measured_group',group=g,count=number);self.assertIs(report(e.w,bad)[0],False)
                self.assertFalse(supported(e,F('request',action('provide',e.w.addressee,bad))))
            self.assertFalse(supported(e,F('request',action('provide',e.w.addressee,atom('measured_group',group=g,count=Number(3))))))
    def test_nominal_resource_goal_is_not_actual_possession(self):
        for text,k in [('I need more time.','time'),('I want more water.','water'),('I need more help.','help')]:
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,text);has=action('has',e.w.speaker,group(k));q=atom('goal',owner=e.w.speaker,content=has)
                self.assertTrue(supported(e,q));self.assertFalse(supported(e,has));self.assertFalse(e.w.events or e.w.history)
    def test_explicit_baseline_is_an_owned_amount_comparison_not_a_count(self):
        for text,k,order in [('I have more messages than you.','message','greater'),('I have fewer messages than you.','message','less'),('I have more water than you.','water','greater')]:
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,text)
                def owned(who):return atom('property_of',property=K('amount'),subject=atom('possessed',subject=K(k),owner=who))
                l,r=owned(e.w.speaker),owned(e.w.addressee);q=atom('ordered_comparison',left=l,right=r,order=Ref(order,'order'))
                self.assertTrue(supported(e,q));self.assertFalse(supported(e,atom('ordered_comparison',left=l,right=r,order=Ref('less' if order=='greater' else 'greater','order'))))
                self.assertFalse(supported(e,atom('count',subject=e.w.speaker,object=K(k),count=Number(2))));self.assertFalse(e.w.events)
    def test_exact_count_comparison_is_computed_and_replay_verified(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I have three messages. You have two messages.')
            yes=e.ask('Do I have more messages than you?');no=e.ask('Do I have fewer messages than you?')
            self.assertEqual(yes['status'],'supported');self.assertTrue(e.verify(yes))
            self.assertEqual(no['status'],'denied');self.assertTrue(e.verify(no))
            self.assertTrue(any(p['rule']=='owned_count_computation' for p in yes['projection'].values()))
            self.assertEqual(len({t['input'] for t in yes['trace'].values()}),2)
            tampered={**yes,'status':'denied'};self.assertFalse(e.verify(tampered))
            turn(e,'I have one message.');self.assertEqual(e.ask('Do I have more messages than you?')['status'],'unknown')
            e.withdraw(3);self.assertEqual(e.ask('Do I have more messages than you?')['status'],'supported')
            e.withdraw(2);self.assertEqual(e.ask('Do I have more messages than you?')['status'],'unknown')
            self.assertFalse(e.w.events)

    def test_incompatible_quantity_stays_open(self):
        for text in ['Please provide fewer water.','Please provide two more water.','Please provide zero more messages.']:
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,text);self.assertTrue(e.w.gaps);self.assertFalse(e.w.events)
                self.assertFalse(any(isinstance(n,Form) and n.op=='request' for n,_ in e.w.claims.values()))

if __name__=='__main__':unittest.main()
