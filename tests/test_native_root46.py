"""Direct native variable composition: scope, provenance and no source reparse."""
import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from cemm_grounded import Engine, atom, verify_transitions
from cemm_grounded.model import Form, Var, decode
from cemm_grounded.reasoning import free_vars
from cemm_grounded.language import Grounder
from cemm_grounded.concepts import recovered_bindings, binding_alternatives
from cemm_grounded.grounding import atoms

PREFIX='Alex is an entity. Sam is an entity. Target is a door.'
LATE='Alex is a door. Sam is a person.'
INDEPENDENT='The entity opens the Target before the entity closes the Target.'
SHARED='The entity opens the Target and closes the Target.'

def refs(e):return {v.display:r for r,v in e.w.entities.items()}
def frontier(e):return e.w.gaps[-1]['detail']

class NativeOpenRoot(unittest.TestCase):
    def test_one_source_decode_and_exact_two_operand_scope(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX);original=Grounder.decode;calls=[]
            def counted(g,*args,**kw):
                calls.append(args[0]);return original(g,*args,**kw)
            with patch.object(Grounder,'decode',counted):e.read(INDEPENDENT)
            self.assertEqual(calls,[INDEPENDENT]);d=frontier(e);self.assertTrue(d['native_root']);raw=decode(d['meaning'])
            self.assertEqual(raw.op,'before');self.assertEqual(len(free_vars(raw)),2);self.assertEqual(len(d['source_roots']),4)
            self.assertFalse(e.w.events or e.w.history);self.assertFalse(list(recovered_bindings(e.w,e.w.step)))
            e.read(LATE);rows=list(recovered_bindings(e.w,e.w.step));self.assertEqual(len(rows),1)
            root=rows[0][1];ids=refs(e);self.assertEqual(root.op,'before')
            for predicate in ('open','close'):
                a=next(a for a in atoms(root) if a.predicate==predicate)
                self.assertEqual(dict(a.roles),{'subject':ids['Sam'],'object':ids['Target']})
            self.assertTrue(e.verify(e.ask_meaning(root)));self.assertFalse(e.w.events or e.w.history)
            e.withdraw(6);self.assertFalse(list(recovered_bindings(e.w,e.w.step)));self.assertTrue(verify_transitions(e.w)['valid'])
    def test_shared_actor_is_one_native_operand(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' '+SHARED);d=frontier(e);n=decode(d['meaning']);variables=free_vars(n)
            self.assertEqual(len(variables),1);self.assertEqual(len(d['source_roots']),2)
            self.assertEqual({dict(a.roles)['subject'] for a in atoms(n) if a.predicate in ('open','close')},variables)
            self.assertTrue(verify_transitions(e.w)['valid'])
    def test_question_preserves_force_and_never_asserts(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' Does the entity open the Target?');d=frontier(e)
            self.assertTrue(d['native_root'] and d['query_root']);self.assertTrue(all(decode(r['meaning']).op=='question' and not r['projectable'] for r in d['source_roots']))
            e.read(LATE);self.assertFalse(list(recovered_bindings(e.w,e.w.step)));self.assertTrue(e.clarifications());self.assertFalse(e.w.history or e.w.events)
    def test_native_receipt_exact_root_check(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' '+INDEPENDENT);d=frontier(e);self.assertTrue(binding_alternatives(e.w,d,e.w.step))
            from copy import deepcopy
            from cemm_grounded.model import encode
            tampered=deepcopy(d);tampered['source_roots'][0]['meaning']=encode(Form('not',(decode(tampered['source_roots'][0]['meaning']),)))
            self.assertFalse(binding_alternatives(e.w,tampered,e.w.step))
    def test_native_multi_operand_root_persists_and_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'episode.db'
            with Engine(p,diagnostics=False) as e:
                e.read(PREFIX+' '+INDEPENDENT);receipt=frontier(e);self.assertTrue(receipt['native_root'])
            with Engine(p,diagnostics=False) as e:
                self.assertEqual(frontier(e),receipt);e.read(LATE);node=list(recovered_bindings(e.w,e.w.step))[0][1];self.assertTrue(e.verify(e.ask_meaning(node)))

if __name__=='__main__':unittest.main()
