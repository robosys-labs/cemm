"""Continuous source meaning, explicit sequence scope and finite delayed binding."""
import copy,json,tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Gap,verify_transitions
from cemm_grounded.model import decode
from cemm_grounded.external_learning import description_claim

def turn(e,s):return e.read(s,speaker='private-customer',addressee='helper')
def doc(text,id='manual'):return {'id':id,'text':text}
def bind(e):return {'person':e.w.speaker,'printer':next(r for r,v in e.w.entities.items() if v.kind=='printer')}
def learn(e,s,**kw):return e.acquire_support([doc(s)],topics=['printer'],**kw)
def named(e,name):return next(r for r,v in e.w.entities.items() if v.display==name)
PREFIX='Alex is an entity. Sam is an entity. Target is a door. '
AMBIG='The entity opens the Target.'
LATE='Alex is a door. Sam is a person.'

class ContinuousMeaning(unittest.TestCase):
    def test_same_graph_sentence_and_paragraph(self):
        for text in ['Restart your printer, then check it.','Restart your printer. Then check it.','Restart your printer.\n\nThen check your printer.']:
            with self.subTest(text=text),Engine(chronological=True) as e:
                turn(e,'My printer is offline.');r=learn(e,text)
                self.assertEqual(len(r['descriptions']),1,r['description_attempts']);self.assertFalse(r['document_gaps'])
                self.assertEqual(decode(r['descriptions'][0]['meaning']),description_claim(e.w,'Restart your printer, then check it.'))
                p=e.support_progress(bind(e))['plans'];self.assertEqual(len(p),1);self.assertTrue(e.verify(p[0]['source_proof']));self.assertFalse(e.w.events)
    def test_three_step_chain_not_prefix_plans(self):
        with Engine(chronological=True) as e:
            turn(e,'My printer is offline.');r=learn(e,'Restart your printer. Then check it. Then restart it.')
            self.assertEqual(len(r['descriptions']),1);self.assertEqual([a['result'] for a in r['description_attempts']],['retained_context','retained_context','admitted_description'])
            p=e.support_progress(bind(e))['plans'];self.assertEqual(len(p),1);self.assertTrue(e.verify(p[0]['source_proof']));self.assertEqual(decode(r['descriptions'][0]['meaning']),description_claim(e.w,'Restart your printer, then check it, then restart it.'));turn(e,'I restarted it.');turn(e,'I checked it.');self.assertEqual(len(e.support_progress(bind(e))['plans'][0]['steps']),3)
    def test_function_across_sentences(self):
        with Engine(chronological=True) as e:
            turn(e,'I have a modem.');r=e.acquire_support([doc('A modem is a device. It is used to connect a computer to a network.')],topics=['modem'])
            self.assertEqual(len(r['committed']),1);self.assertEqual(len(r['descriptions']),1);self.assertFalse(r['document_gaps']);self.assertEqual(len(r['descriptions'][0]['context']),1)
            self.assertTrue(e.verify(e.ask_meaning(decode(r['descriptions'][0]['meaning']))));self.assertFalse(e.w.events)
    def test_source_boundaries_and_scope(self):
        for docs in [[doc('Restart your printer.','a'),doc('Then check your printer.','b')],[doc('If your printer is offline, restart it. Then check it.')],[doc('Restart your printer. Gibberish. Then check it.')]]:
            with Engine(chronological=True) as e:
                turn(e,'My printer is offline.');r=e.acquire_support(docs,topics=['printer'])
                self.assertTrue(r['document_gaps']);self.assertFalse(any('context' in x for x in r['descriptions']));self.assertFalse(e.w.events)
                self.assertTrue(all(len(x['steps'])==1 for x in e.support_progress(bind(e))['plans']))
    def test_explicit_nested_scope(self):
        with Engine(chronological=True) as e:
            turn(e,'My printer is offline.');r=learn(e,'Restart your printer. Then if it is offline, check it.')
            self.assertEqual(len(r['descriptions']),1);self.assertEqual(decode(r['descriptions'][0]['meaning']),description_claim(e.w,'Restart your printer, then if it is offline, check it.'));self.assertFalse(e.w.events)
    def test_budget_does_not_publish_partial_plan(self):
        with Engine(chronological=True) as e:
            turn(e,'My printer is offline.');r=learn(e,'Restart your printer. Then check it.',max_candidates=1)
            self.assertFalse(r['descriptions']);self.assertTrue(any(x['reason']=='source_candidate_budget' for x in r['document_gaps']));self.assertFalse(e.w.events)
    def test_portable_context_revalidation(self):
        with tempfile.TemporaryDirectory() as td,Engine(chronological=True) as a:
            turn(a,'My printer is offline.');learn(a,'Restart your printer. Then check it.');bundle=json.loads(json.dumps(a.export_knowledge()));self.assertNotIn('private-customer',json.dumps(bundle))
            bad=copy.deepcopy(bundle);bad['evidence'][0]['context']=['Restart your phone.'];p=Path(td)/'b.db'
            with Engine(p,chronological=True) as b:
                with self.assertRaises(Gap):b.import_knowledge(bad)
                self.assertFalse(b.records);self.assertEqual(b.import_knowledge(bundle)['imported'],1);self.assertFalse(b.w.entities or b.w.history or b.w.events)
                turn(b,'My printer is offline.');turn(b,'I restarted it.');self.assertEqual(len(b.support_progress(bind(b))['plans'][0]['steps']),2)
            with Engine(p) as b:
                self.assertEqual(len(b.support_progress(bind(b))['plans']),1);b.withdraw(1);self.assertFalse(b.support_progress(bind(b))['plans'])
    def test_acquire_missing_action_and_kind_in_context(self):
        for topic,utterance,manual,definition in [('computer','My computer is offline.','Reboot your computer. Then check it.','To reboot means to restart a computer.'),('printer','My printer is offline.','Restart your printer. Then check your zindle.','A zindle is a device.')]:
            with Engine(chronological=True) as e:
                turn(e,utterance);r=e.acquire_support([doc(manual),doc(definition,'definition')],topics=[topic])
                self.assertEqual(len(r['descriptions']),1,r['description_attempts']);self.assertFalse(r['document_gaps']);self.assertFalse(e.w.events)
    def test_retrospective_binding_proof_replay_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'episode.db'
            with Engine(p) as e:
                e.read(PREFIX+AMBIG);q=atom('open',subject=named(e,'Sam'),object=named(e,'Target'));foil=atom('open',subject=named(e,'Alex'),object=named(e,'Target'))
                self.assertIn('retained_trace',e.w.gaps[-1]['detail']);self.assertNotEqual(e.ask_meaning(q)['status'],'supported');self.assertTrue(e.clarifications());e.read(LATE)
                answer=e.ask_meaning(q);self.assertEqual(answer['status'],'supported');self.assertTrue(answer['complete']);self.assertTrue(e.verify(answer));self.assertNotEqual(e.ask_meaning(foil)['status'],'supported');self.assertNotEqual(e.ask_meaning(q,at=4)['status'],'supported');self.assertFalse(e.clarifications());self.assertFalse(e.w.events or e.w.history);self.assertTrue(verify_transitions(e.w)['valid'])
            with Engine(p) as e:
                self.assertEqual(e.ask_meaning(q)['status'],'supported');e.withdraw(6);self.assertNotEqual(e.ask_meaning(q)['status'],'supported')
    def test_no_arbitrary_resolution_or_scope_erasure(self):
        for sentence in ['The entity opens the Target.','Does the entity open the Target?','If the entity opens the Target, the Target is open.','The entity can open the Target.','The entity opened the Target.']:
            with Engine() as e:
                e.read(PREFIX+sentence);e.read('Alex is a person. Sam is a person.' if sentence==AMBIG else LATE)
                q=atom('open',subject=named(e,'Sam'),object=named(e,'Target'));self.assertNotEqual(e.ask_meaning(q)['status'],'supported');self.assertFalse(e.w.events)
if __name__=='__main__':unittest.main()
