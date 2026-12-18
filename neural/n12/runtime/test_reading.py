from unittest import TestCase
from unittest.mock import patch
from engine import Machine
from questions import ask
from nucleus.atoms import Kind
from nucleus.competition import Competition
from nucleus.codes import C
from itertools import permutations

class Reading(TestCase):
    def test_atomic_cut_shared_by_structural_and_contextual_paths(self):
        m=Machine()
        m.entity('m','Mara',category='person')
        ids=m.retain('Mara fluxed the disk. Mara planted three trees by the river.',at=2,source='S')
        before=m.dump()
        v=m.view(4)
        calls=[]
        orig=Competition.compete
        def watch(view,*args,**kw):
            result=orig(view,*args,**kw)
            calls.append(result)
            return result
        with patch.object(Competition,'compete',watch):
            front=v.generate('Who fluxed the disk?',audit=True)
            back=v.generate('How many trees did Mara plant?',audit=True)
        self.assertEqual((front.a,back.a),('Mara','three'))
        self.assertEqual(front.details['candidates'][0]['entity'],'m')
        self.assertEqual(len(calls),2)
        for res,order in zip((front,back),calls):
            ep=order.winner.binding
            rec=res.details['candidates'][0]
            self.assertEqual(v.a.rows[Kind.EXPR][rec['expr']].head,v.a.symbol(C.READING))
            query=v.a.rows[Kind.EXPR][rec['request']]
            filled=v.a.rows[Kind.EXPR][rec['expr']]
            self.assertEqual(query.args[:-1],filled.args[:-1])
            self.assertEqual(query.args[-1].kind,Kind.VAR)
            self.assertIn(filled.args[-1].kind,(Kind.ENTITY,Kind.VALUE))
            self.assertEqual(ep.claims[0],v.decisions[rec['site']].observation)
            self.assertEqual(v.a.get(ep.claims[0]).context,v.ctx)
            self.assertTrue(v.ledger.holds(ep.claims[0],4,v.asof,{}))
            self.assertAlmostEqual(sum(order.scores),1.)
        self.assertEqual(len(v.a.rows[Kind.CLAIM]),len(ids))
        self.assertFalse(v.history or v.reports)
        self.assertEqual(m.dump(),before)
    def test_combination_is_not_a_fabricated_span(self):
        m=Machine()
        text='Obi owns the car. The car is in Kano. Obi owns the ball. The ball is in Ilorin.'
        ids=m.retain(text)
        r=ask(m,'What does Obi own?',0)
        self.assertEqual(r.a,'car and ball')
        self.assertNotIn(r.a,text)
        self.assertEqual([text[i:j] for i,j in r.details['parts']],['car','ball'])
        r=ask(m,"Where is Obi's car?",0)
        self.assertEqual(r.a,'Kano')
        self.assertEqual(r.details['candidates'][0]['support'],[ids[1],ids[0]])
        self.assertEqual(ask(m,'Who owns the ball in Ilorin?',0).a,'Obi')
        m.withdraw(ids[0],source='document')
        self.assertEqual(ask(m,"Where is Obi's car?",0).status,'clarify')
        self.assertEqual(ask(m,"Where is Obi's car?",0,asof=ids[-1]).a,'Kano')
        self.assertEqual(ask(m,'What does Obi own?',0).a,'ball')
    def test_cross_document_guess_cannot_join(self):
        m=Machine()
        m.retain('Obi owns a car.',source='S')
        m.retain('The car is in Lagos.',source='T')
        self.assertEqual(ask(m,"Where is Obi's car?",0).status,'clarify')
    def test_scope_time_and_replay(self):
        m=Machine()
        m.retain('A cat named Pipo slept.',at=4,scope='a')
        m.retain('A cat named Juno slept.',at=2,scope='b')
        q="What was the cat's name?"
        self.assertEqual(ask(m,q,2,scope='a').status,'unknown')
        self.assertEqual(ask(m,q,4,scope='a').a,'Pipo')
        self.assertEqual(ask(Machine.load(m.dump()),q,4,scope='b').a,'Juno')
        self.assertEqual(ask(m,q,4).status,'unknown')
    def test_negative_and_guarded_locations(self):
        for t in ('Lia is not in Jos.', 'Lia is in Jos if it rains.', 'Lia is in Jos?'):
            m=Machine()
            m.retain(t)
            self.assertNotEqual(ask(m,'Where is Lia?',2).status,'guess')
    def test_competition_before_and_after_withdrawal(self):
        for a,b in permutations(['Loa','Shai','Yen'],2):
            m=Machine()
            n1,n2=m.retain(f'{a} gave a book to Em. {b} gave the book to Em.')
            self.assertEqual(ask(m,'Who gave the book to Em?',1).status,'clarify')
            m.withdraw(n1,source='document')
            self.assertEqual(ask(m,'Who gave the book to Em?',1).a,b)
    def test_invert_unseen_operation_with_changed_arguments(self):
        for op in ('zorp','glim','dax'):
            for a,b in permutations(['Lan','Tev','Kroi'],2):
                m=Machine()
                m.retain(f'{a} {op}ed the red disk. {b} {op}ed the jar.')
                self.assertEqual(ask(m,f'Who {op}ed the jar?',0).a,b)
                self.assertEqual(ask(m,f'What did {a} {op}?',0).a,'red disk')
    def test_no_early_position_or_top_five_cliff(self):
        m=Machine()
        text=('Noise in the bright sky over the town. '*18)+'Tani planted three trees by the river.'
        m.retain(text)
        r=ask(m,'How many trees did Tani plant?',0)
        self.assertEqual(r.a,'three')
        self.assertGreater(r.details['candidates'][0]['start'],500)
    def test_unseen_forms_and_distractors(self):
        m=Machine()
        m.retain('Nna did not give the box to Iva but Ekon gave the box to Iva.')
        self.assertEqual(ask(m,'Who gave the box to Iva?',1).a,'Ekon')
        self.assertEqual(ask(m,'Did Nna move?',1).status,'clarify')
        self.assertNotEqual(ask(m,'Which galaxies orbit Zeta?',1).status,'guess')
    def test_zero_choice_question_invariance(self):
        m=Machine()
        m.retain('Three children played. One child sang.')
        x=m.dump()
        for q in ('How many children played?','How many children sang?'):
            a=ask(m,q,0)
            b=ask(m,q,0,audit=True)
            self.assertEqual((a.a,a.status,a.trace),(b.a,b.status,b.trace))
            self.assertEqual(a.details['candidates'],b.details['candidates'])
        self.assertEqual(m.dump(),x)

    def test_late_operator_evidence_reopens_the_same_claim(self):
        from engine import BUILTINS
        m=Machine()
        n,=m.retain('Davi pel dor the lantern to Ivo.')
        q='Who gave the lantern to Ivo?'
        self.assertEqual(ask(m,q,0).status,'clarify')
        rule=m.teach('pel dor',**BUILTINS['give'])
        row=ask(m,q,0)
        self.assertEqual((row.a,row.details['candidates'][0]['site']),('Davi',n))
        self.assertEqual(ask(m,'What did Davi pel dor to Ivo?',0).a,'lantern')
        self.assertEqual(ask(m,q,0,asof=n).status,'clarify')
        m.withdraw(rule)
        self.assertEqual(ask(m,q,0).status,'clarify')
        self.assertFalse(m.view(0).history)
