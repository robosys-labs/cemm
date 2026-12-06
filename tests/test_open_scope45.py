"""Retain complete native binding alternatives; converge only licensed scopes."""
import tempfile,unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,verify_transitions
from cemm_grounded.model import decode,Form
from cemm_grounded.concepts import recovered_bindings

PREFIX='Alex is an entity. Sam is an entity. Target is a door. '
LATE='Alex is a door. Sam is a person.'

def refs(e):return {v.display:r for r,v in e.w.entities.items()}
def roots(e):return [decode(r['meaning']) for r in e.w.gaps[-1]['detail']['source_roots']]
def probe(e):
    m={};r=list(recovered_bindings(e.w,e.w.step,metrics=m));return r,m

class OpenScope(unittest.TestCase):
    def test_condition_recovers_complete_scope_and_identity(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'If the entity opens the Target, the Target is open.')
            a=refs(e);q=atom('open',subject=a['Sam'],object=a['Target']);state=atom('state',subject=a['Target'],dimension='open',value=True)
            expected=Form('if',(q,state));self.assertIn(expected,roots(e));self.assertFalse(probe(e)[0]);self.assertTrue(verify_transitions(e.w)['valid'])
            e.read(LATE);tr,node,rows,deps=probe(e)[0][0];self.assertEqual(node,expected);self.assertEqual(rows,[expected]);answer=e.ask_meaning(expected);self.assertTrue(e.verify(answer));self.assertTrue(set(deps)<=set(answer['trace']))
            self.assertNotEqual(e.ask_meaning(q)['status'],'supported');self.assertNotEqual(e.ask_meaning(state)['status'],'supported');self.assertFalse(e.w.history or e.w.events)
            self.assertTrue(e.verify(e.ask_meaning(atom('situation',id=Ref(tr,'situation'),content=node,mode='assertion'))))
            self.assertNotEqual(e.ask_meaning(expected,at=4)['status'],'supported')
    def test_negation_never_becomes_positive_action(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'The entity does not open the Target.');a=refs(e);q=atom('open',subject=a['Sam'],object=a['Target']);n=Form('not',(q,));self.assertIn(n,roots(e));e.read(LATE)
            self.assertTrue(e.verify(e.ask_meaning(n)));self.assertEqual(e.ask_meaning(q)['status'],'denied');self.assertFalse(e.w.events or e.w.history)
            e.read('Sam is not a person.');self.assertNotEqual(e.ask_meaning(n)['status'],'supported');self.assertTrue(e.verify(e.ask_meaning(n,at=6)))
    def test_temporal_root_keeps_subordinate_nonoccurring(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'The entity opens the Target before Sam opens the Target.');self.assertTrue(all(n.op=='before' for n in roots(e)));e.read(LATE)
            tr,node,rows,_=probe(e)[0][0];self.assertEqual(node.op,'before');self.assertTrue(any(getattr(n,'predicate','')=='described' for n in rows));self.assertTrue(e.verify(e.ask_meaning(node)));self.assertFalse(e.w.events or e.w.history)
    def test_nonasserting_or_state_writing_roots_survive_without_promotion(self):
        cases=[('Does the entity open the Target?','question'),('The entity opened the Target.','qualified'),('The entity can open the Target.','modal_unspecified'),('The entity opens the Target because the Target is closed.','because')]
        for text,root in cases:
            with self.subTest(text=text),Engine(diagnostics=False) as e:
                e.read(PREFIX+text);self.assertTrue(all(getattr(n,'op',getattr(n,'predicate',None))==root for n in roots(e)))
                self.assertTrue(all(not r['projectable'] for r in e.w.gaps[-1]['detail']['source_roots']));e.read(LATE);self.assertFalse(probe(e)[0]);self.assertTrue(e.clarifications());self.assertTrue(verify_transitions(e.w)['valid']);self.assertFalse(e.w.events or e.w.history)
    def test_chronological_occurrence_receipt_is_not_event(self):
        with Engine(chronological=True,diagnostics=False) as e:
            e.read(PREFIX+'The entity opened the Target.');self.assertTrue(all(dict(n.roles)['occurrence'] for n in roots(e)));e.read(LATE);self.assertFalse(probe(e)[0]);self.assertFalse(e.w.events or e.w.history);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_converged_unasserted_reference_requests_confirmation(self):
        with Engine(chronological=True,diagnostics=False) as e:
            e.read(PREFIX+'The entity opened the Target.');e.read(LATE)
            q=next(q for q in e.clarifications() if q['kind']=='reference');candidate=q['converged_root']
            self.assertIn('Sam',q['question']);self.assertFalse(candidate['asserted']);self.assertFalse(e.w.events)
            self.assertEqual(set(candidate['bindings'].values()),{refs(e)['Sam'].name})
            e.clarify(q['targets'][0],candidate['bindings']);self.assertEqual(len(e.w.events),1);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_converged_modal_still_requires_scope_clarification(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'The entity can open the Target.');e.read(LATE)
            q=next(q for q in e.clarifications() if q['kind']=='reference');self.assertFalse(q['converged_root']['asserted']);self.assertFalse(e.w.events)
            e.clarify(q['targets'][0],q['converged_root']['bindings']);self.assertTrue(any(q['kind']=='modality' for q in e.clarifications()));self.assertFalse(e.w.events)
    def test_persisted_scope_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'episode.db'
            with Engine(p,diagnostics=False) as e:
                e.read(PREFIX+'If the entity opens the Target, the Target is open.');a=refs(e);q=Form('if',(atom('open',subject=a['Sam'],object=a['Target']),atom('state',subject=a['Target'],dimension='open',value=True)));self.assertIn(q,roots(e))
            with Engine(p,diagnostics=False) as e:
                self.assertIn(q,roots(e));e.read(LATE);self.assertTrue(e.verify(e.ask_meaning(q)));e.withdraw(6);self.assertNotEqual(e.ask_meaning(q)['status'],'supported');self.assertTrue(verify_transitions(e.w)['valid'])
    def test_reverse_type_dependencies_skip_path_construction(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'The entity opens the Target.');r,m=probe(e);self.assertEqual(m['role_checks'],3);self.assertGreater(m['path_builds'],0)
            r,m=probe(e);self.assertEqual(m['path_builds'],0);self.assertEqual(m['unaffected_roles'],3)
            e.read(LATE);r,m=probe(e);self.assertEqual(len(r),1);self.assertEqual(m['role_checks'],2);self.assertEqual(m['unaffected_roles'],1)
            e.read('A modem is a device. A phone is a device.');unchanged,m=probe(e);self.assertEqual(r,unchanged);self.assertEqual(m['path_builds'],0);self.assertEqual(m['unaffected_roles'],3)
            e.read('Sam is not a person.');r,m=probe(e);self.assertFalse(r);self.assertEqual(m['role_checks'],1);self.assertEqual(m['unaffected_roles'],2)
            # Warm projection equals independently recomputed role evidence.
            e.w._derived_binding_cache={};e.w._derived_binding_types=None;self.assertEqual(probe(e)[0],r)
    def test_receipt_tampering_rejected_even_after_index_is_warm(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+'If the entity opens the Target, the Target is open.');e.read(LATE);self.assertTrue(probe(e)[0]);self.assertTrue(verify_transitions(e.w)['valid']);e.w.gaps[0]['detail']['source_roots'][0]['projectable']=False;self.assertFalse(verify_transitions(e.w)['valid'])

if __name__=='__main__':unittest.main()
