from unittest import TestCase
import json
from engine import Machine
from questions import ask
from language import read

class Safety(TestCase):
    def test_surface_lesson(self):
        m=Machine()
        self.assertTrue(hasattr(m.skills(),'teach_surface'))
        for label in ('jar','cup'):
            n=m.learn('teach_surface','rinse the '+label,'clean',{'item':label},'T')
        self.assertEqual(Machine.load(m.dump()).skills().ember.parse_surface('rinse the bowl').forms,
                         [('clean',{'item':'bowl'})])
        m.withdraw(n,'T')
        self.assertNotIn(n,m.skills().source_ids)
    def test_detached_lesson_projection(self):
        from cemm_ember import Q
        m=Machine()
        self.assertTrue(hasattr(m,'learn'))
        m.learn('teach_unit','cup','ml',240,'staff')
        for x in (1,3,6):
            who='sample'+str(x)
            n=m.learn('teach_episode','rise',{'p':who},{('n',who):Q(x,'ml')},
                      {('n',who):Q(x+5,'ml')},'staff')
        s=Machine.load(m.dump()).skills()
        self.assertEqual(s.execute_quantity('rise',{'p':'x'},{('n','x'):Q(10,'ml')}).snapshot[('n','x')],Q(15,'ml'))
        s.withdraw(n,'staff')
        self.assertIn(n,m.skills().source_ids)
        with self.assertRaises(ValueError):m.learn('record',{'kind':'measures','op':'fake','rows':[],'source':'x'})
    def test_chat_entry(self):
        import importlib.util
        self.assertTrue(importlib.util.find_spec('cemm_grounded'))
        from cemm_grounded.webchat import main
        self.assertTrue(callable(main))
    def test_contrast(self):
        import nucleus.decoder as decoder
        self.assertIn('contrast',getattr(decoder,'MODELS',()))
        import numpy as np
        x=np.zeros((18,315))
        values=np.linspace(-4,4,18)
        scores=decoder.refine(x,values)
        self.assertTrue(np.isfinite(scores).all())
        self.assertTrue(np.array_equal(values[:6],scores[:6]))
    def test_transfer(self):
        m=Machine()
        for p in ('rea','kim'):m.entity(p,p.title(),'person')
        for k in ('blue','red'):m.entity(k,'Book')
        m.fact('blue','owner','rea',at=0)
        n=m.fact('red','owner','rea',at=0)
        e,=read(m,'Rea gave the book to Kim.',1,verified=True)
        self.assertEqual(m.view(1).decisions[e].phase,'held')
        m.withdraw(n)
        for machine in (m,Machine.load(m.dump())):
            v=machine.view(1)
            self.assertEqual(v.ask('blue','owner').value,'rea')
            self.assertEqual(v.decisions[e].phase,'held')
            self.assertEqual(len(v.decisions[e].ranking.candidates),2)
        binding=m.complete(e,item='blue')
        self.assertEqual(m.view(1).ask('blue','owner').value,'kim')
        m.withdraw(binding)
        self.assertEqual(m.view(1).decisions[e].phase,'held')
        denial=m.fact('red','owner','rea',at=0,positive=False)
        v=m.view(1)
        self.assertIn(denial,v.ask('blue','owner').proof)
        m.fact('red','owner','rea',at=0)
        self.assertEqual(m.view(1).decisions[e].phase,'held')
    def test_signed_guards(self):
        for signs,expected in (([], 'unresolved'),([False],'contradicted'),([True],'supported'),([False,True],'disputed')):
            m=Machine()
            m.entity('p','Part')
            for sign in signs:m.fact('p','ready','yes',at=0,positive=sign)
            e=m.fact('p','sent','yes',at=1,guard=['p','ready','yes'])
            d=m.view(1).decisions[e]
            self.assertEqual(getattr(d,'guard_state',None),expected)
    def test_skills(self):
        m=Machine()
        self.assertTrue(hasattr(m,'learn'))
        m.retain('The sample is ready.')
        m.learn('learn_bit_operator','nand',lambda a,b:not(a and b),source='T')
        n=m.learn('learn_stream_task','add',lambda a,b,w:a+b,width=2,source='T')
        s=Machine.load(m.dump())
        self.assertEqual(s.skills().compute_program('add',(199,87),8)[1],286)
        with self.assertRaises(PermissionError):s.withdraw(n,'X')
        s.withdraw(n,'T')
        self.assertNotEqual(s.skills().compute_program('add',(199,87),8)[1],286)
        self.assertEqual(s.skills(asof=n).compute_program('add',(199,87),8)[1],286)

class Meaning(TestCase):
    def test_speaker_receipt(self):
        import chat
        m=Machine()
        chat.respond(m,"/read Well, I was invited on Friday. Regards, Eva.",0)
        q="Who was invited on Friday?"
        self.assertIn("speaker",chat.respond(m,q,0).casefold())
        chat.respond(m,"The speaker is Eva.",0)
        cut=m.clock
        m=Machine.load(m.dump())
        answer=ask(m,q,0)
        self.assertEqual((answer.a,answer.status),("Eva","guess"))
        c=answer.details["candidates"][0]
        self.assertEqual(set(c["support"]),{1,2})
        self.assertEqual(c["clarifications"],[cut])
        chat.respond(m,"/withdraw "+str(cut),0)
        self.assertEqual(ask(m,q,0).status,"clarify")
        self.assertEqual(ask(m,q,0,asof=cut).a,"Eva")
        chat.respond(m,"The speaker is Eva.",0)
        m.withdraw(2,"document")
        self.assertEqual(ask(m,q,0).status,"clarify")
    def test_speaker_ownership(self):
        import chat
        for story in ("I was invited. I met Eva.", "I was invited. Eva saw Eva.",
                      "I was invited.", '“I was invited,” said Eva.'):
            m=Machine()
            m.retain(story)
            with self.subTest(story=story), self.assertRaises(ValueError):
                chat.respond(m,"The speaker is Eva.",0)
    def test_denial_local_to_binding(self):
        r=self.query("Jae did not repair the clock.")
        self.assertEqual(r.details["answer_state"],"unresolved")
        self.assertEqual(r.details["hypotheses"][0]["state"],"contradicted")
        self.assertEqual(r.details["hypotheses"][0]["text"],"Jae")
    def test_source_relative_participant(self):
        for lead,op in (("Greetings","invited"),("Well","warned")):
            r=self.query(f"{lead}, I was {op} on Friday. Regards, Kim.",f"Who was {op} on Friday?")
            self.assertEqual(r.status,"clarify")
            item=r.details["hypotheses"][0]
            self.assertEqual((item["text"],item["support"],item["state"]),("I",[1],"unresolved"))
            self.assertIn("speaker",r.a.casefold())
            self.assertGreater(item["weight"],0)
    def test_missing_agent(self):
        q="Who was invited on Friday?"
        self.assertEqual(self.query("Mira was invited on Friday.",q).a,"Mira")
        for s in ("Mira was not invited on Friday.","Mira was invited on Wednesday.",
                  "If Mira was invited on Friday, Kim will come.",'“Mira was invited on Friday,” said Kai.'):
            with self.subTest(source=s):self.assertNotEqual(self.query(s,q).status,"guess")
        self.assertEqual(self.query("Mira was invited on Friday. Mira was not invited on Friday.",q).details["state"],"disputed")
    def test_group_operand(self):
        m=Machine()
        m.retain('Lois and Mona smiled. Their cousin was taking them to the gallery.')
        q='Who was taking Lois and Mona to the gallery?'
        a=ask(m,q,0)
        parts=[x for x in a.details.get('hypotheses',[]) if x.get('role')=='actor' and x.get('support')==[2,1]]
        self.assertTrue(parts)
        self.assertEqual(parts[0]['text'],'Their cousin')
        self.assertNotEqual(ask(m,q.replace('to the','from the'),0).status,'guess')
        self.assertNotEqual(ask(m,q.replace('was','is'),0).status,'guess')
        m.withdraw(1,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_bounded_reference(self):
        r=self.query('Luna ran. Ira read. A dog slept. A cat sat. She repaired the clock.')
        self.assertTrue(r.details.get('incomplete'))
        self.assertNotEqual(r.status,'guess')
    def test_duplicate_pronoun_owners(self):
        m=Machine()
        m.retain('Nina met Kai. She repaired the clock. She painted the wall.')
        import chat
        with self.assertRaises(ValueError):chat.respond(m,'By she I meant Nina.',0)
    def test_inactive_reference_reply(self):
        m=Machine()
        m.retain('Nina met Kai. She repaired the clock.')
        import chat
        chat.respond(m,'By she I meant Nina.',0)
        q='Who repaired the clock?'
        self.assertEqual(ask(m,q,0).details['candidates'][0]['clarifications'],[3])
        m.withdraw(1,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_scope_display(self):
        import chat
        m=Machine()
        m.retain('Tami designed the lamp. Tami did not design the lamp.')
        response=chat.respond(m,'Who designed the lamp?',0)
        self.assertIn('disputed',response.casefold())
        self.assertIn('#2',response)
        self.assertIn('#1',response)
    def test_open_weight_display(self):
        import chat
        m=Machine()
        m.retain('Tami designed the lamp.')
        response=chat.respond(m,'Who designed the lamp?',0)
        self.assertIn('Unresolved',response)
        self.assertIn('0.5',response)
    def test_alias_denial(self):
        m=Machine()
        m.retain('Kira Rowe arrived. Rowe repaired the clock. Rowe did not repair the clock.')
        q='What did Kira Rowe repair?'
        r=ask(m,q,0)
        self.assertEqual(r.details.get('state'),'disputed')
        m.withdraw(3,'document')
        self.assertEqual(ask(m,q,0).details['state'],'unresolved')
    def test_initials(self):
        q='When did the BRC open the gallery?'
        r=self.query('The Blue Rock Company opened the gallery in 1997.',q)
        self.assertIn('1997',[a['text'] for a in r.details.get('hypotheses',[])])
        self.assertIn('Blue Rock Company',[a['text'] for a in r.details.get('references',[])])
        self.assertNotEqual(r.status,'guess')
    def test_correction(self):
        import chat
        m=Machine()
        chat.respond(m,'/read Nina repaired the clock.',0)
        cut=m.clock
        self.assertTrue(hasattr(m,'correct'))
        chat.respond(m,'/correct 1 Nora repaired the clock.',0)
        q='Who repaired the clock?'
        self.assertEqual(ask(m,q,0).a,'Nora')
        self.assertEqual(ask(m,q,0,asof=cut).a,'Nina')
        self.assertFalse(m.view(0).history)
    def test_one_owner(self):
        import chat
        m=Machine()
        m.retain('Gina met Eva. She repaired the clock.')
        m.retain('Tina met Eva. She visited the office.')
        with self.assertRaises(ValueError):chat.respond(m,'By she I meant Eva.',0)
    def test_weak_reference_contrast(self):
        q='What did Vera Lee repair?'
        a=self.query('Vera Lee arrived. Lee repaired the bell.',q)
        b=self.query('Vera Lee arrived. Vera Lee arrived. Lee repaired the bell.',q)
        c=self.query('Vera Lee arrived. Vera Lee waited. Lee repaired the bell.',q)
        self.assertEqual(a.details['reference_unknown'],b.details['reference_unknown'])
        self.assertGreater(a.details['reference_unknown'],c.details['reference_unknown'])
    def test_causal_restriction(self):
        r=self.query('Most of these delays occur because of heavy snow.', 'Why do these delays occur?')
        self.assertEqual(r.a,'heavy snow')
        self.assertIn('assumption',r.details['candidates'][0])
        self.assertNotEqual(self.query('Most of these delays occur after heavy snow.', 'Why do these delays occur?').status,'guess')
    def test_disputed_transfer_reading(self):
        r=self.query('Ari gave the lamp to Leo. Ari did not give the lamp to Leo.', 'Who gave the lamp to Leo?')
        self.assertNotEqual(r.status,'guess')
        self.assertEqual(r.details['state'],'disputed')
    def test_scoped_reference(self):
        r=self.query('Lia met Ana. She might have repaired the clock.')
        self.assertNotEqual(r.status,'guess')
        self.assertEqual(r.details.get('state'),'scoped')
    def test_incomplete_temporal(self):
        r=self.query('During the local arts festival in 2015, several exhibitions opened.',
                     'When did the local arts festival occur?')
        self.assertIn('2015',[x['text'] for x in (r.details or {}).get('hypotheses',[])])
    def test_qualified_time_anchor(self):
        q='When was the mountain railway approved?'
        r=self.query('A charter for the mountain railway, which was approved by the council in 1988, survived.',q)
        self.assertEqual(r.a,'1988')
        self.assertTrue(r.details['candidates'][0]['assumption'])
        r=self.query('A charter for the mountain railway, which was not approved by the council in 1988, survived.',q)
        self.assertNotEqual(r.status,'guess')
    def test_unresolved_hypothesis_provenance(self):
        r=self.query('Deb took the folder. Deb delivered it to the depot.', 'Where did Deb deliver the folder?')
        self.assertEqual(r.a,'depot')
        self.assertEqual(set(r.details['candidates'][0]['support']),{1,2})
    def test_capacity(self):
        r=self.query(' '.join(['A lamp shone on a blue chair.']*7),'What color was the chair?')
        d=r.details
        self.assertTrue(d['remaining'])
        self.assertAlmostEqual(sum(c['weight'] for c in d['candidates'])+d['unknown_weight']+d['remaining_weight'],1.)
    def test_proof_exclusion(self):
        m=Machine()
        for a in ('a','b','c','d'):m.entity(a,a)
        m.fact('b','owner','a',at=0)
        n=m.fact('d','owner','a',at=0,positive=False)
        e=m.give('a',None,'c',at=1,options=[dict(actor='a',item=k,to='c') for k in ('b','d')])
        d=m.view(1).decisions[e]
        self.assertIn(n,[x.n for x in d.inputs])
        m.withdraw(n)
        self.assertEqual(m.view(1).decisions[e].phase,'held')
    def test_multi_record_cause(self):
        m=Machine()
        m.retain('Nia waited. She stopped because a tire burst.')
        q='Why did Nia stop?'
        self.assertEqual(ask(m,q,0).a,'a tire burst')
        m.withdraw(1,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_event_reference(self):
        q='Why did Lola cancel the show?'
        m=Machine()
        m.retain('Lola cancelled the show. She did so because the roof leaked.')
        r=ask(m,q,0)
        self.assertEqual(r.a,'the roof leaked')
        self.assertEqual(r.details['candidates'][0]['support'],[2,1])
        self.assertNotEqual(ask(m,'Why did Lola cancel the flight?',0).status,'guess')
        m.withdraw(1,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
        for s in ['Lola did not cancel the show.', 'Lola met Max.', 'Lola might cancel the show.']:
            self.assertNotEqual(self.query(s+' She did so because the roof leaked.',q).status,'guess')
    def test_causal_adverb(self):
        r=self.query('The factory abruptly stopped because the fuse blew.','Why did the factory stop?')
        self.assertEqual(r.a,'the fuse blew')
        self.assertNotEqual(self.query('The factory allegedly stopped because the fuse blew.',
                                      'Why did the factory stop?').status,'guess')
    def test_time_disagreement(self):
        r=self.query('Kira repaired the clock in 2008. Kira did not repair the clock in 2008.',
                     'When did Kira repair the clock?')
        self.assertNotEqual(r.status,'guess')
        self.assertEqual(r.details.get('state'),'disputed')
    def test_multi_record_role(self):
        m=Machine()
        m.retain('Nia Ward arrived. Ward repaired the clock. The clock is in Paris.')
        q='Where is the clock that Nia Ward repaired?'
        self.assertIn('Paris',[x['text'] for x in (ask(m,q,0).details or {}).get('hypotheses',[])])
        m.withdraw(2,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_no_cross_scope_reference(self):
        m=Machine()
        m.retain('Ina met Lou.')
        m.retain('She repaired the clock.')
        a=ask(m,'Who repaired the clock?',0)
        self.assertFalse(a.details.get('references'))
        self.assertNotEqual(a.status,'guess')
    def query(self,text,q='Who repaired the clock?'):
        m=Machine()
        m.retain(text)
        before=m.dump()
        r=ask(m,q,0)
        self.assertEqual(m.dump(),before)
        return r
    def test_dispute(self):
        m=Machine()
        m.retain('Kira repaired the clock. Kira did not repair the clock.')
        q='Who repaired the clock?'
        r=ask(m,q,0)
        self.assertEqual(r.status,'clarify')
        self.assertEqual(r.details['state'],'disputed')
        self.assertEqual(set(r.details['hypotheses'][0]['support']),{1,2})
        m.withdraw(2,'document')
        self.assertEqual(ask(m,q,0).a,'Kira')
        self.assertEqual(ask(m,q,0,asof=2).details['state'],'disputed')
    def test_independence(self):
        for extra in ['Kira did not repair the bell.','Nora did not repair the clock.']:
            self.assertEqual(self.query('Kira repaired the clock. '+extra).a,'Kira')
        self.assertEqual(self.query('Kira repaired the clock on Monday. Kira did not repair the clock on Tuesday.').a,'Kira')
    def test_signed_roles(self):
        for s,state in [('Kira inspected the clock.','unresolved'),('Kira did not repair the clock.','contradicted'),
                        ('Kira might have repaired the clock.','scoped'),('“Kira repaired the clock,” said Ben.','scoped')]:
            with self.subTest(s=s):
                r=self.query(s)
                self.assertNotEqual(r.status,'guess')
                self.assertEqual((r.details or {}).get('state'),state)
        self.assertEqual(self.query('Kira did not repair the clock. Ben repaired the clock.', 'Who did not repair the clock?').a,'Kira')
    def test_reference(self):
        for source,expected in [('Ava met Mia. She repaired the clock.',{'Ava','Mia'}),
                                ('Ava Lake arrived. Mia Lake arrived. Lake repaired the clock.',{'Ava Lake','Mia Lake'})]:
            r=self.query(source)
            self.assertEqual(r.status,'clarify')
            refs=(r.details or {}).get('references',[])
            self.assertEqual({x['text'] for x in refs},expected)
            self.assertGreater(r.details['reference_unknown'],0)
            self.assertAlmostEqual(sum(x['weight'] for x in refs)+r.details['reference_unknown'],1)
    def test_weak_identity(self):
        m=Machine()
        m.retain('Ava Lake arrived. Lake repaired the clock.')
        q='What did Ava Lake repair?'
        a=ask(m,q,0)
        self.assertIn('clock',[x['text'] for x in a.details.get('hypotheses',[])])
        self.assertNotEqual(a.status,'guess')
        m.withdraw(1,'document')
        self.assertFalse((ask(m,q,0).details or {}).get('references'))
    def test_retention(self):
        r=self.query(' '.join(p+' repaired the clock.' for p in 'Ana Ben Cat Dom Eli Fin Gil Han Ivy Jan'.split()))
        self.assertEqual(len(r.details['candidates']),10)
        self.assertGreater(r.details['unknown_weight'],0)
        self.assertAlmostEqual(sum(c['weight'] for c in r.details['candidates'])+r.details['unknown_weight'],1)
    def test_open_options(self):
        m=Machine()
        m.retain('Ira picked a purple flower at dusk. Leo bought a red box.')
        r=ask(m,'What color was the flower?',0,choices=['red','blue','purple','white'])
        self.assertIn('competition',r.details or {})
    def test_ordinary_clarification(self):
        import chat
        m=Machine()
        chat.respond(m,'/read Lana met Ria. She repaired the clock.',0)
        q='Who repaired the clock?'
        response=chat.respond(m,q,0)
        self.assertIn('Lana',response)
        self.assertIn('Ria',response)
        chat.respond(m,'By she I meant Ria.',0)
        self.assertEqual(ask(m,q,0).a,'Ria')
        m=Machine.load(m.dump())
        self.assertEqual(ask(m,q,0).a,'Ria')
        m.withdraw(m.clock,'speaker')
        self.assertEqual(ask(m,q,0).status,'clarify')
