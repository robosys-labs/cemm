import unittest
from dataclasses import replace
from itertools import permutations
from pathlib import Path
from engine import Machine,BUILTINS
from questions import ask
from language import read
from example import scene,story
from signals import encode
from nucleus.competition import Candidate,Competition,frozen
from unittest.mock import patch

class Interrogation(unittest.TestCase):
    def test_replay_changes_decision_not_history(self):
        m,_=story()
        old=m.dump()
        q='Did Obi move?'
        for n,response in ((31,'clarify'),(33,'clarify'),(34,'guess'),(37,'guess')):
            ans=ask(m,q,14,n)
            self.assertEqual(ans.status,response)
            if response=='clarify':self.assertIn('?',ans.a)
            else:
                self.assertIn('Lagos to Enugu',ans.a)
                self.assertIn('best guess',ans.a)
        self.assertEqual(ask(m,q,14,branch={'trip':'yes'}).status,'assumed')
        self.assertEqual(m.dump(),old)
        self.assertIsNone(m.view(14).ask('obi','location').value)
        m.withdraw(34,'Z')
        self.assertEqual(ask(m,q,14).status,'clarify')
        self.assertEqual(ask(Machine.load(m.dump()),q,14,34).status,'guess')
    def test_duplicated_origins_do_not_create_confirmation(self):
        m=scene()
        m.fact('obi','location','Enugu',at=14,source='X',origin='one')
        a=m.view(14).change('obi','location')
        for k in range(40):m.fact('obi','location','Enugu',at=14,source=str(k),origin='one')
        b=m.view(14).change('obi','location')
        self.assertEqual(a.ranking.scores,b.ranking.scores)
        self.assertEqual((b.status,b.origins),('clarify',1))
    def test_conflicting_reports_and_destination_filter(self):
        m,_=story()
        self.assertEqual(ask(m,'Did Obi move to Enugu?',14).status,'guess')
        self.assertEqual(ask(m,'Did Obi move to Jos?',14).status,'clarify')
        m.fact('obi','location','Jos',at=14,source='W')
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
    def test_distinct_endpoint_no_exact_time(self):
        m=scene()
        m.fact('obi','location','Enugu',at=14)
        self.assertEqual(ask(m,'Did Obi move?',14).status,'inferred')
        self.assertEqual(ask(m,'Did Obi move at h14?',14).status,'clarify')
        self.assertEqual(ask(m,'Did Obi move in the last 14 hours?',14).status,'inferred')
        self.assertNotEqual(ask(m,'Did Obi move in the last 2 hours?',14).status,'inferred')
    def test_case_and_aliases(self):
        m=scene()
        m.fact('obi','location','lagos',at=14)
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
        m=Machine()
        m.entity('o','Obi','person')
        m.entity('l','Lagos','place',aliases=['Eko'])
        m.fact('o','location','Lagos',at=0)
        m.fact('o','location','Eko',at=14)
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
    def test_no_destination_required_for_occurrence(self):
        m=scene()
        read(m,'Obi moved',14,verified=True)
        self.assertEqual(ask(m,'Did Obi move?',14).status,'event')
        self.assertIsNone(m.view(14).ask('obi','location').value)
        self.assertNotEqual(ask(m,'Did Obi move to Abuja?',14).status,'event')
    def test_learned_effects_and_object_direction(self):
        m=scene()
        m.propose('zup',dict(actor='obi',to='Enugu'),at=4)
        n=m.teach('zup',**BUILTINS['move'])
        self.assertEqual(ask(m,'Did Obi move?',4).status,'event')
        m.withdraw(n)
        m.propose('place',dict(actor='obi',item='ball',to='Abuja'),at=4)
        self.assertEqual(ask(m,'Did the ball move?',4).status,'event')
        self.assertEqual(ask(m,'Did Obi move?',4).status,'clarify')
    def test_time_cut_and_wrong_actor(self):
        m=scene()
        m.propose('move',dict(actor='ada',to='Enugu'),at=2)
        m.propose('move',dict(actor='obi',to='Jos'),at=14)
        self.assertEqual(ask(m,'Did Obi move at h14?',20).status,'event')
        self.assertEqual(ask(m,'Did Obi move at h15?',20).status,'clarify')
        self.assertNotEqual(ask(m,'Did Obi move?',13).status,'event')
    def test_denial_and_training(self):
        for target,q in [('Enugu','Did Obi move?'),(None,'Did Obi move to Enugu?')]:
            m=scene()
            m.propose('move',dict(actor='obi',to='Enugu'),at=14)
            m.propose('move',dict(actor='obi',to=target),at=14,positive=False)
            self.assertEqual(ask(m,q,14).status,'clarify')
        m=scene()
        m.propose('move',dict(actor='obi',to=None),at=1,meta={'purpose':'training'})
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
    def test_disposable_source(self):
        m=scene()
        read(m,'X says Obi moved to Enugu',14)
        self.assertEqual(ask(m,'Did Obi move?',14,source='X').status,'attributed')
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
    def test_other_axes(self):
        m=scene()
        m.give('obi','ball','ada',at=1)
        self.assertEqual(ask(m,'Did the ball change owners?',1).status,'event')
        self.assertEqual(ask(m,'Did the ball move?',1).status,'clarify')
        m.fact('obi','height','183 cm',at=3)
        self.assertEqual(ask(m,'Did Obi change height?',3).status,'inferred')
    def test_raw_ties_and_singletons(self):
        m=Machine()
        m.retain('Obi drove the car.')
        v=m.view(1)
        self.assertFalse(v.choices('Who drove?', ['Obi']).scores)
        self.assertIsNone(v.choices('Who drove?', ['Obi']).offer)
        self.assertIsNone(v.choices('', ['Obi','Ada']).offer)
        self.assertIsNone(v.choices('What?', ['A','B']).offer)
    def test_directional_role_inversion_and_permutations(self):
        m=Machine()
        for k in ('Obi','Ada','Lamp','Book','Ball','Car'):m.entity(k.lower(),k,'person' if k in ('Ada','Obi') else 'object')
        read(m,'Obi owns the lamp',0,verified=True)
        read(m,'Ada owns the book',0,verified=True)
        read(m,'Obi gave Ada the lamp',1,verified=True)
        read(m,'Ada gave Obi the book',2,verified=True)
        q='What did Obi give Ada?'
        other='What did Ada give Obi?'
        for opts in permutations(['Lamp','Book','Ball','Car']):
            self.assertEqual(ask(m,q,2,choices=opts).a,'Lamp')
            self.assertEqual(ask(m,other,2,choices=opts).a,'Book')
        self.assertEqual(ask(m,q,2).a,'Lamp')
        self.assertEqual(ask(m,other,2).a,'Book')
        self.assertEqual(ask(m,q,2,choices=['Book','Ball']).status,'clarify')
        v=m.view(2)
        self.assertEqual(v.choices(q,opts).baseline,v.choices(other,opts).baseline)
    def test_numeric_engine_is_used_from_live_semantic_requests(self):
        m,_=story()
        count=[]
        old=Competition.compete
        def observe(self,*args,**kw):
            count.append(len(args[2]))
            return old(self,*args,**kw)
        with patch.object(Competition,'compete',observe):
            ask(m,'Did Obi move?',14)
            m.view(14).choices('Who owns the car?', ['Obi','Ada'])
            ask(m,'Who gave the ball to Ada?',14,35)
        self.assertEqual(count,[2,2,1])
    def test_hypothesis_disagreement_cannot_write(self):
        m,_=story()
        initial=m.dump()
        old=Competition.compete
        def incompatible(self,*a,**kw):return replace(old(self,*a,**kw),agreement=False)
        with patch.object(Competition,'compete',incompatible):
            self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
        self.assertEqual(initial,m.dump())
    def test_all_answers_rebuilt_after_report_withdrawal(self):
        m=Machine()
        rows=m.retain('A pen was green. A book was blue.')
        before=m.view(0).choices('What was green?', ['pen','book'])
        m.withdraw(rows[0],source='document')
        after=m.view(0).choices('What was green?', ['pen','book'])
        self.assertNotEqual(before.scores,after.scores)
        self.assertEqual(before.scores,m.view(0,2).choices('What was green?', ['pen','book']).scores)
    def test_denied_reported_endpoint(self):
        m,_=story()
        read(m,'Obi did not move to Enugu',14,verified=True)
        self.assertNotEqual(ask(m,'Did Obi move?',14).status,'guess')
    def test_episode_intervention_changes_response(self):
        m,_=story()
        self.assertEqual(ask(m,'Did Obi move?',14).status,'guess')
        # The strongest evidence for a guess was historical change.
        # Remove all archived different-endpoint samples, keeping reports intact.
        for n in range(1,m.clock+1):
            x=m.record(n)
            if x['source']=='archive' and x['roles']['value']=='Enugu':
                m.withdraw(n,source='archive')
        v=m.view(14)
        self.assertEqual(v.estimate('obi','location',14)[:2],(2,0))
        self.assertEqual(ask(m,'Did Obi move?',14).status,'clarify')
        self.assertIsNone(v.ask('obi','location').value)
    def test_taught_relation_uses_existing_question(self):
        m=scene()
        n=read(m,'Obi pel dor the ball to Ada',1,verified=True)[0]
        q='Who gave the ball to Ada?'
        self.assertEqual(ask(m,q,1).status,'unknown')
        k=m.teach('pel dor',**BUILTINS['give'])
        self.assertEqual(ask(m,q,1).a,'Obi')
        m.withdraw(k)
        self.assertEqual(ask(m,q,1).status,'unknown')
    def test_independent_context_reorders_identity_clarification(self):
        m=Machine()
        for k in ('Ada','Bea'):m.entity(k.lower(),k,'person',aliases=['A'])
        m.entity('ball','Ball')
        m.entity('bike','Bike')
        evidence=read(m,'Bea owns the bike',0,verified=True)[0]
        n=read(m,'A owns the ball',1,verified=True)[0]
        q='Who owns the ball?'
        self.assertEqual(ask(m,q,1).status,'clarify')
        self.assertIn('Bea or Ada',ask(m,q,1).a)
        d=m.view(1).decisions[n]
        self.assertGreater(d.ranking.scores[1],2/3)
        self.assertIsNone(m.view(1).ask('ball','owner').value)
        m.withdraw(evidence,'speaker')
        self.assertIsNone(m.view(1).decisions[n].ranking.winner)
        m.complete(n,value='ada')
        self.assertEqual(m.view(1).ask('ball','owner').value,'ada')
