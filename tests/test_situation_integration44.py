"""Native situation feedback, source continuity and operand-local recovery."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Gap, atom, verify_transitions
from cemm_grounded.concepts import recovered_bindings
from cemm_grounded.situations import source_only_steps

PREFIX='Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.'
LATE='Alex is a door. Sam is a person.'
NAME='This is called a process.'
MANUAL={'id':'manual','text':'Restart your printer. Then check your zindle.'}
DEFINITION={'id':'definition','text':'A zindle is a device.'}

def turn(e,text):return e.read(text,speaker='customer',addressee='helper')
def probe(e):
    metrics={};rows=list(recovered_bindings(e.w,e.w.step,metrics=metrics));return rows,metrics

class SituationIntegration(unittest.TestCase):
    def test_recovered_identity_is_input_to_next_interpretation(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX);self.assertFalse(probe(e)[0]);e.read(LATE)
            tr,node,_,deps=probe(e)[0][0]
            situation=atom('situation',id=Ref(tr,'situation'),content=node,mode='assertion')
            self.assertNotEqual(e.ask_meaning(situation,at=4)['status'],'supported')
            a=e.ask_meaning(situation);self.assertTrue(e.verify(a));self.assertTrue(set(deps)<=set(a['trace']))
            e.read(NAME);q=atom('designation',subject=Ref(tr,'situation'),label='process')
            a=e.ask_meaning(q);self.assertTrue(e.verify(a));self.assertTrue(set(deps)<=set(a['trace']))
            self.assertEqual(len(e.w.events),0);self.assertFalse(e.w.history)
            e.read('Sam is not a person.');self.assertNotEqual(e.ask_meaning(q)['status'],'supported')
            self.assertTrue(e.verify(e.ask_meaning(q,at=7)));self.assertTrue(verify_transitions(e.w)['valid'])
            e.withdraw(6);self.assertNotEqual(e.ask_meaning(q)['status'],'supported');self.assertTrue(verify_transitions(e.w)['valid'])
    def test_no_recovered_situation_without_discrimination(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' Alex is a person. Sam is a person. '+NAME)
            self.assertFalse(probe(e)[0]);self.assertFalse(any(getattr(n,'predicate',None)=='designation' for n,_ in e.w.claims.values()));self.assertFalse(e.w.events)
    def test_source_learning_does_not_advance_situated_discourse(self):
        with Engine(chronological=True,diagnostics=False) as e:
            for s in ['My printer is offline.','My computer is offline.','I checked my printer.']:turn(e,s)
            r=e.acquire_support([{'id':'d','text':'Restart your printer. Restart your computer.'}],topics=['printer','computer'])
            self.assertEqual(len(r['descriptions']),2);self.assertEqual(source_only_steps(e.w),{4,5})
            turn(e,'It is online.');printer=next(r for r,v in e.w.entities.items() if v.kind=='printer');computer=next(r for r,v in e.w.entities.items() if v.kind=='computer')
            self.assertTrue(e.verify(e.ask_meaning(atom('state',subject=printer,dimension='online',value=True))))
            self.assertEqual([v for v,_ in e.w.values(computer,'online')],[False]);self.assertFalse(e.w.gaps)
    def test_source_learning_does_not_erase_actual_interruption(self):
        with Engine(chronological=True,diagnostics=False) as e:
            for s in ['My printer is offline.','My computer is offline.','I checked my printer.','My computer is offline.']:turn(e,s)
            e.acquire_support([{'id':'d','text':'Restart your printer. Restart your computer.'}],topics=['printer','computer'])
            turn(e,'It is online.');computer=next(r for r,v in e.w.entities.items() if v.kind=='computer');printer=next(r for r,v in e.w.entities.items() if v.kind=='printer')
            self.assertEqual([v for v,_ in e.w.values(computer,'online')],[True]);self.assertEqual([v for v,_ in e.w.values(printer,'online')],[False])
    def test_document_scope_resumes_without_resupplying_original_source(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'episode.db'
            with Engine(p,chronological=True,diagnostics=False) as e:
                turn(e,'My printer is offline.');a=e.acquire_support([MANUAL],topics=['printer'],source_scope='manuals')
                self.assertFalse(a['descriptions']);self.assertTrue(a['document_targets']);self.assertFalse(e.export_knowledge()['evidence'])
                with self.assertRaisesRegex(Gap,'retained_source_changed'):e.acquire_support([{'id':'manual','text':'Restart your phone.'}],source_scope='manuals')
            with Engine(p,diagnostics=False) as e:
                # A distinct source scope cannot read the unresolved manual.
                r=e.acquire_support([DEFINITION],topics=['printer'],source_scope='other');self.assertFalse(r['descriptions'])
                r=e.acquire_support([DEFINITION],source_scope='manuals');self.assertEqual(r['retained_documents'],2);self.assertEqual(len(r['descriptions']),1);self.assertFalse(r['document_gaps'])
                self.assertFalse(e.w.events);self.assertTrue(e.export_knowledge()['evidence']);e.drop_support_scope('manuals')
            with Engine(p,diagnostics=False) as e:
                self.assertNotIn('manuals',e.support_scopes);self.assertIn('other',e.support_scopes);self.assertTrue(e.export_knowledge()['evidence'])
    def test_role_cache_local_invalidation_and_replay(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'episode.db'
            with Engine(p,diagnostics=False) as e:
                e.read(PREFIX);_,m=probe(e);self.assertEqual(m['role_checks'],3)
                _,m=probe(e);self.assertEqual(m['role_checks'],0);self.assertEqual(m['reused_roles'],3)
                e.read(LATE);rows,m=probe(e);self.assertEqual(m['role_checks'],2);self.assertEqual(m['reused_roles'],1);self.assertEqual(len(rows),1)
                e.read('Water is a liquid. Ice is cold. A box is a container.');warm,m=probe(e);self.assertEqual(m['role_checks'],0);self.assertEqual(m['reused_roles'],3);self.assertEqual(rows,warm)
                old=e.w.fork();e.read('Sam is not a person.');cold,m=probe(e);self.assertEqual(m['role_checks'],1);self.assertFalse(cold);self.assertEqual(list(recovered_bindings(old,old.step)),rows)
                e.w._derived_binding_cache={};self.assertEqual(probe(e)[0],cold)
            with Engine(p,diagnostics=False) as e:
                self.assertFalse(probe(e)[0]);e.withdraw(len(e.records));self.assertEqual(len(probe(e)[0]),1)

if __name__=='__main__':unittest.main()
