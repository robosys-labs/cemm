import unittest
from engine import Machine
from questions import ask

class PathTests(unittest.TestCase):
    def test_linked_context(self):
        from continuity import Context
        m=Machine()
        m.retain('Vera Nash led the Aurora project.\n\nVera Nash designed the first satellite.')
        view=m.view(0)
        from reading import live
        events=next(iter(live(view,'local').values()))
        ctx=Context(events)
        paths=ctx.links("What did the leader of the Aurora project design?")
        self.assertEqual(paths[2][0]['via'],'Vera Nash')
        self.assertEqual(paths[2][0]['support'],(2,1))
        self.assertEqual(paths[2][0]['state'],'unresolved')
        self.assertEqual(len(ctx.blocks),2)
        self.assertFalse(view.history)
    def test_path_excludes_scoped(self):
        from continuity import Context
        from reading import live
        for guard in ('Mira Lane never directed the opera.', 'Mira Lane might direct the opera.', '“Mira Lane directed the opera,” said Lia.'):
            m=Machine()
            m.retain(guard+'\n\nMira Lane lives in Bonn.')
            events=next(iter(live(m.view(0),'local').values()))
            self.assertFalse(Context(events).links('Where does the opera director live?').get(2))
    def test_bridge_decoder(self):
        from nucleus.decoder import MODELS
        self.assertIn('bridge',MODELS)


class SessionTests(unittest.TestCase):
    def reply(self,m,q,**kw):
        old=m.dump()
        a=ask(m,q,0,**kw)
        self.assertEqual(m.dump(),old)
        return a
    def check(self,a,text,ids):
        self.assertEqual((a.status,a.a),('guess',text))
        candidate=a.details['candidates'][0]
        self.assertEqual(set(candidate['support']),set(ids))
        self.assertTrue(candidate['assumption'])
        self.assertGreater(a.details['unknown_weight'],0)
    def test_signed_shared_property(self):
        m=Machine()
        m.retain("Kai's route was Elm. Vera's route was the same as Kai's. Mo's route was the same as Vera's.")
        q="What was Mo's route?"
        self.check(self.reply(m,q),"Elm",[1,2,3])
        m.retain("Kai's route was not Elm.")
        self.assertNotEqual(self.reply(m,q).status,'guess')
        self.check(self.reply(m,q,asof=3),"Elm",[1,2,3])
        m.withdraw(4,'document')
        self.check(self.reply(m,q),"Elm",[1,2,3])
        m.withdraw(1,'document')
        self.assertNotEqual(self.reply(m,q).status,'guess')
    def test_disjoint_properties_and_rivals(self):
        m=Machine()
        m.retain("Kai's badge is silver. Kai's lane is blue. Vera's lane is the same as Kai's.")
        q="What is Vera's lane?"
        self.check(self.reply(m,q),'blue',[2,3])
        m.retain("Kai's lane is orange.")
        a=self.reply(m,q)
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'orange','blue'})
    def test_owned_designation(self):
        m=Machine()
        m.retain('Asha Lake is the curator.')
        m.retain('The curator polished the shield.')
        q='Who polished the shield?'
        self.check(self.reply(m,q),'Asha Lake',[1,2])
        self.check(self.reply(Machine.load(m.dump()),q),'Asha Lake',[1,2])
        m.withdraw(1,'document')
        self.assertNotEqual(self.reply(m,q).a,'Asha Lake')
    def test_ambiguous_designation(self):
        m=Machine()
        for t in ('Pia Lane is the director.','Ben Fox is the director.','The director reviewed the file.'):m.retain(t)
        a=self.reply(m,'Who reviewed the file?')
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'Pia Lane','Ben Fox'})
        self.assertTrue(all(len(c['support'])==2 for c in a.details['candidates']))
    def test_isolation(self):
        for t in ('Jade was not the curator.','Jade might be the curator.','“Jade is the curator,” wrote Jin.'):
            m=Machine()
            m.retain(t)
            m.retain('The curator polished the shield.')
            self.assertNotEqual(self.reply(m,'Who polished the shield?').a,'Jade')
        m=Machine()
        m.retain('Jade is the curator.',source='X')
        m.retain('The curator polished the shield.',source='Y')
        self.assertNotEqual(self.reply(m,'Who polished the shield?').a,'Jade')
    def test_generalization(self):
        m=Machine()
        lesson=['Tess shaped Arla.',"Arla's maker is Tess.",'Bert shaped Vega.',"Vega's maker is Bert."]
        for t in lesson+['Kofi shaped Lux.']:m.retain(t)
        q="Who is Lux's maker?"
        self.check(self.reply(m,q),'Kofi',range(1,6))
        self.check(self.reply(Machine.load(m.dump()),q),'Kofi',range(1,6))
        m.withdraw(2,'document')
        self.assertNotEqual(self.reply(m,q).status,'guess')
        self.check(self.reply(m,q,asof=5),'Kofi',range(1,6))
        self.assertFalse(m.view(0).history)
    def test_nested_path(self):
        m=Machine()
        m.retain("The capital of Aria is Vesta. The mayor of Vesta is Dalia.")
        self.check(self.reply(m,'Who is the mayor of the capital of Aria?'),'Dalia',[1,2])
    def test_scoped_path(self):
        m=Machine()
        m.retain("The capital of Aria is Vesta. The mayor of Vesta might be Dalia.")
        self.assertNotEqual(self.reply(m,'Who is the mayor of the capital of Aria?').status,'guess')
    def test_low_budget(self):
        m=Machine()
        m.retain("The capital of Aria is Vesta. The mayor of Vesta is Dalia.")
        self.assertTrue(m.view(0).proposals('Who is the mayor of the capital of Aria?',budget=1)['incomplete'])
    def test_bridge_answer(self):
        m=Machine()
        m.retain("Vera Nash led the Aurora project.\n\nVera Nash designed a satellite.")
        a=self.reply(m,"What object did the leader of the Aurora project design?")
        self.assertTrue(a.details.get('paths'))
        self.assertTrue(a.details['paths'][0]['spans'])

class CoverageTests(unittest.TestCase):
    def read(self,text,q):
        m=Machine()
        m.retain(text)
        return ask(m,q,0,audit=True)
    def test_disputed_role(self):
        for s in ("Jade is the curator. Jade is not the curator. The curator polished the shield.",
                  "Jade is the curator. The curator polished the shield. The curator did not polish the shield."):
            a=self.read(s,"Who polished the shield?")
            self.assertNotEqual(a.a,'Jade')
    def test_negative_only(self):
        a=self.read("Liam's route was not Elm.","What was Liam's route?")
        self.assertEqual(a.status,'clarify')
        self.assertEqual(a.details['state'],'contradicted')
        self.assertEqual(a.details['answer_state'],'unresolved')
    def test_deny_teaching(self):
        m=Machine()
        m.retain("Tess shaped Arla. Arla's maker is Tess. Bert shaped Vega. Vega's maker is Bert. Kofi shaped Lux.")
        q="Who is Lux's maker?"
        m.retain("Bert did not shape Vega.")
        self.assertEqual(ask(m,q,0).status,'clarify')
        m.withdraw(6,'document')
        self.assertEqual(ask(m,q,0).a,'Kofi')
    def test_contraction(self):
        self.assertEqual(self.read("The observatory opened in 1873.","What's the opening year of the observatory?").a,"1873")
    def test_initials(self):
        a=self.read("The crystal was discovered by W. K. Luna.","Who discovered the crystal?")
        self.assertEqual(a.a,"W. K. Luna")
    def test_time_relevance(self):
        text="The town had a census in 1901. In 1920, the next count began."
        a=self.read(text,"In what year did the second census start?")
        self.assertTrue(any(text[i:j]=='1920' for i,j in a.details['spans']))
    def test_gap_kept(self):
        a=self.read("An outage hit the port. Heavy rain fell.","Why did an outage hit the port?")
        self.assertNotEqual(a.status,'guess')
        self.assertGreater(len(a.details['suspended']),0)
        self.assertTrue(all('guard' in v and v['state']=='unresolved' for v in a.details['suspended']))
    def test_name_end(self):
        m=Machine()
        self.assertEqual(len(m.retain("Vera received a grade of A. Nora received a grade of B.")),2)

class FamiliarityTests(unittest.TestCase):
    def test_distant_repeated_name(self):
        m=Machine()
        m.retain('Pia Vale arrived. The weather changed. A bird sang. It was cold. Vale repaired the clock.')
        q='Who repaired the clock?'
        a=ask(m,q,0)
        self.assertIn('Pia Vale',a.a)
        self.assertEqual(a.status,'clarify')
    def test_prior_document(self):
        import chat
        m=Machine()
        for t in ['Nia Reed arrived.','Ada Reed left.','Reed repaired the fan.']:m.retain(t)
        q='Who repaired the fan?'
        r=ask(m,q,0)
        self.assertEqual(r.status,'clarify')
        self.assertEqual({x['text'] for x in r.details['references']},{'Ada Reed','Nia Reed'})
        self.assertEqual(ask(m,'What did Nia Reed repair?',0).status,'clarify')
        chat.respond(m,'By Reed I meant Nia Reed.',0)
        a=ask(m,q,0)
        self.assertEqual(a.a,'Nia Reed')
        self.assertEqual(a.details['candidates'][0]['clarifications'],[4])
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,3})
        self.assertEqual(ask(m,'What did Nia Reed repair?',0).a,'fan')
        m=Machine.load(m.dump())
        m.withdraw(1,'document')
        self.assertEqual(ask(m,q,0).status,'clarify')
        self.assertEqual(ask(m,q,0,asof=4).a,'Nia Reed')
    def test_qualified_designation(self):
        m=Machine()
        m.retain('Ayo is the manager of the mill. The manager approved the purchase.')
        q='Who approved the purchase?'
        a=ask(m,q,0)
        self.assertEqual(a.a,'Ayo')
        self.assertIn('mill',' '.join(a.details['candidates'][0]['anchors']))
    def test_indefinite(self):
        m=Machine()
        m.retain('A courier delivered the parcel.')
        a=ask(m,'Who delivered the parcel?',0)
        self.assertEqual(a.status,'clarify')
        self.assertIn('courier',[x['text'] for x in a.details['hypotheses']])
    def test_prior_separation(self):
        for kw in [dict(source='A'),dict(scope='elsewhere'),dict(at=4)]:
            m=Machine()
            m.retain('Ayo Gray arrived.',**kw)
            m.retain('Gray opened the gate.')
            self.assertFalse((ask(m,'Who opened the gate?',0).details or {}).get('references'))

class ClarificationTests(unittest.TestCase):
    def test_nested_answer(self):
        import chat
        m=Machine()
        chat.respond(m,'/read The capital of Pera is Oza.',0)
        q='Who is the mayor of the capital of Pera?'
        a=chat.respond(m,q,0)
        self.assertIn('mayor of Oza',a)
        chat.respond(m,'The mayor of Oza is Eli.',0)
        self.assertEqual(ask(m,q,0).a,'Eli')
        self.assertFalse(m.view(0).history)
        m=Machine.load(m.dump())
        m.withdraw(2,'document')
        self.assertIn('mayor of Oza',chat.respond(m,q,0))
        self.assertEqual(ask(m,q,0,asof=2).a,'Eli')
    def test_disputed_middle(self):
        m=Machine()
        m.retain("Val's route is the same as Don's. Don's route is West. Don's route is not West.")
        a=ask(m,"What is Val's route?",0)
        self.assertEqual(a.details['state'],'disputed')
        self.assertEqual(set(a.details['hypotheses'][0]['support']),{1,2,3})
    def test_exclusive_teaching(self):
        m=Machine()
        for t in ("Ted crafted Iva.","Iva's designer is Ted.","Uma crafted Vega.","Vega's designer is Uma.","Liam crafted Ori."):
            m.retain(t)
        q="Who is Ori's designer?"
        self.assertEqual(ask(m,q,0).a,'Liam')
        m.correct(2,"Iva's designer is Yvonne.",source='document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_scope_safety(self):
        m=Machine()
        for t in ('The capital of Pera is Oza.', 'According to a witness, the mayor of Oza is Kim.'):
            m.retain(t)
        self.assertNotEqual(ask(m,'Who is the mayor of the capital of Pera?',0).status,'guess')

class GuardTests(unittest.TestCase):
    def test_scope(self):
        for story in ("Tia's badge might be green.","If Tia's badge is green, Kai will complain.",'“Tia’s badge is green,” said Aya.'):
            m=Machine()
            m.retain(story)
            a=ask(m,"What is Tia's badge?",0)
            self.assertEqual(a.status,'clarify')
            self.assertEqual(a.details['state'],'scoped')
    def test_disjunction(self):
        m=Machine()
        m.retain("Tia's badge is green or blue.")
        a=ask(m,"What is Tia's badge?",0)
        self.assertEqual(a.status,'clarify')
        self.assertEqual({x['text'] for x in a.details['hypotheses']},{'green','blue'})
        self.assertAlmostEqual(sum(x['weight'] for x in a.details['hypotheses'])+a.details['unknown_weight'],1)
    def test_located_property(self):
        m=Machine()
        m.retain("Nia's office is in Epe.")
        self.assertEqual(ask(m,"Where is Nia's office?",0).a,'Epe')
    def test_explicit_owner(self):
        m=Machine()
        m.retain("Lola is the owner of the skiff. The skiff is in Epe.")
        a=ask(m,"Where is Lola's skiff?",0)
        self.assertEqual(a.a,'Epe')
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,2})
    def test_cut_reuse(self):
        from reading import charts_for
        m=Machine()
        m.retain("Nia Reed arrived.")
        v=m.view(0)
        self.assertIs(charts_for(v,'local')[1],charts_for(v,'local')[1])
        self.assertIsNot(charts_for(m.view(0),'local')[1],charts_for(v,'local')[1])
        m.withdraw(1,'document')
        self.assertFalse(charts_for(m.view(0),'local')[1])
        self.assertTrue(charts_for(v,'local')[1])
    def test_parallel_paths(self):
        m=Machine()
        m.retain("Olu owns a crate. The crate is in Onitsha. Olu's crate is in Aba.")
        a=ask(m,"Where is Olu's crate?",0)
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'Aba','Onitsha'})
    def test_suspended_is_separate(self):
        m=Machine()
        m.retain("The valley flooded. The river was high.")
        a=ask(m,"Why did the valley flood?",0)
        self.assertEqual(a.status,'clarify')
        self.assertEqual(a.details['count'],0)
        self.assertAlmostEqual(sum(x['weight'] for x in a.details['suspended'])+a.details['suspended_unknown'],1.)

class OpenNameTests(unittest.TestCase):
    def test_ranked_actor(self):
        import chat
        m=Machine()
        m.retain('Nia Abel led a small team.')
        m.retain('Abel worked daily in the new laboratory on optical devices and testing.')
        q='Who worked daily in the new laboratory on optical devices and testing?'
        r=ask(m,q,0)
        self.assertEqual(r.status,'clarify')
        self.assertIn('Nia Abel',r.a)
        self.assertEqual(r.details['candidates'][0]['text'],'Abel')
        chat.respond(m,'By Abel I meant Nia Abel.',0)
        a=ask(m,q,0)
        self.assertEqual(a.a,'Nia Abel')
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,2})
        self.assertEqual(a.details['candidates'][0]['clarifications'],[3])
        self.assertTrue(a.details['candidates'][0]['assumption'])
        m.withdraw(3,'speaker')
        self.assertEqual(ask(m,q,0).status,'clarify')
    def test_source_filter(self):
        m=Machine()
        m.retain('Nia Abel led a small team.',source='foreign')
        m.retain('Abel worked daily in the new laboratory on optical devices and testing.')
        a=ask(m,'Who worked daily in the new laboratory on optical devices and testing?',0)
        self.assertFalse(a.details.get('references'))
