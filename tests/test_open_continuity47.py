"""Open proposition references and participant continuity, never implied effects."""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, atom, verify_transitions
from cemm_grounded.model import decode, Form
from cemm_grounded.concepts import recovered_bindings

PREFIX='Alex is an entity. Sam is an entity. Target is a door.'
OPEN='The entity opens the Target.'
LATE='Alex is a door. Sam is a person.'
NAME='This is called a process.'

def name_query(e):
    tr=next(g['detail']['retained_trace'] for g in e.w.gaps if g['detail'].get('native_root'))
    return atom('designation',subject=Ref(tr,'situation'),label='process')

def designation_claim(e,q):
    return next((tr for tr,(n,_) in e.w.claims.items() if n==q),None)

def turn(e,s):return e.read(s,speaker='customer',addressee='helper')

class OpenContinuity(unittest.TestCase):
    def test_designation_before_or_after_disambiguation(self):
        for early in (True,False):
            with self.subTest(early=early),Engine(diagnostics=False) as e:
                e.read(PREFIX+' '+OPEN);q=name_query(e)
                if early:
                    e.read(NAME);self.assertIsNotNone(designation_claim(e,q))
                    self.assertEqual(e.ask_meaning(q)['status'],'unknown')
                    self.assertTrue(verify_transitions(e.w)['valid'])
                e.read(LATE)
                if not early:e.read(NAME)
                tr,_,_,deps=next(recovered_bindings(e.w,e.w.step));a=e.ask_meaning(q)
                self.assertTrue(e.verify(a));self.assertIn(tr,a['trace']);self.assertTrue(set(deps)<=set(a['trace']))
                self.assertFalse(e.w.history or e.w.events)
    def test_dependent_situation_view_does_not_bypass_guard(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' '+OPEN+' '+NAME);q=name_query(e);tr=designation_claim(e,q)
            view=atom('situation',id=Ref(tr,'situation'),content=q,mode='assertion')
            self.assertEqual(e.ask_meaning(view)['status'],'unknown')
            self.assertFalse(e.ask_meaning(view)['proof_verified'])
            e.read(LATE);a=e.ask_meaning(view);self.assertTrue(e.verify(a));self.assertIn(name_query(e).roles[1][1].name,a['trace'])
            e.read('Sam is not a person.');self.assertEqual(e.ask_meaning(view)['status'],'unknown');self.assertEqual(e.ask_meaning(q)['status'],'unknown')
            self.assertTrue(verify_transitions(e.w)['valid'])
    def test_persistence_withdrawal_and_historical_frontier(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'episode.db'
            with Engine(db,diagnostics=False) as e:
                e.read(PREFIX+' '+OPEN+' '+NAME);q=name_query(e);self.assertIsNotNone(designation_claim(e,q));self.assertEqual(e.ask_meaning(q)['status'],'unknown')
            with Engine(db,diagnostics=False) as e:
                self.assertEqual(name_query(e),q);e.read(LATE);self.assertTrue(e.verify(e.ask_meaning(q)))
                self.assertEqual(e.ask_meaning(q,at=5)['status'],'unknown');e.withdraw(7)
                self.assertEqual(e.ask_meaning(q)['status'],'unknown');self.assertTrue(verify_transitions(e.w)['valid'])
            with Engine(db,diagnostics=False) as e:
                self.assertEqual(e.ask_meaning(q)['status'],'unknown');self.assertTrue(verify_transitions(e.w)['valid'])
    def test_nonasserting_scope_not_licensed_as_atomic_description(self):
        for text in ('Does the entity open the Target?', 'The entity opened the Target.', 'If the entity opens the Target, the Target is open.', 'The entity does not open the Target.'):
            with self.subTest(text=text),Engine(diagnostics=False) as e:
                e.read(PREFIX+' '+text+' '+NAME)
                self.assertFalse(any(getattr(n,'predicate',None)=='designation' for n,_ in e.w.claims.values()))
                self.assertFalse(e.w.history or e.w.events);self.assertTrue(verify_transitions(e.w)['valid'])
    def test_native_frontier_preserves_known_participant_only(self):
        with Engine(diagnostics=False) as e:
            e.read(PREFIX+' '+OPEN)
            self.assertEqual(e.w.discourse_step,4);self.assertEqual({e.w.entities[r].label for r in e.w.discourse_participants},{'target'})
            self.assertIsNone(e.w.discourse_focus);self.assertFalse(e.w.history or e.w.events)
    def test_unknown_action_preserves_support_participants(self):
        for text in ('I zorked the printer.','I zorked my printer.','I rebooted my printer.'):
            with self.subTest(text=text),Engine(chronological=True,diagnostics=False) as e:
                turn(e,'My printer is offline. My computer is offline.');turn(e,text)
                d=e.w.gaps[-1]['detail'];self.assertEqual(decode(d['meaning']).predicate,'unresolved_action')
                self.assertEqual({e.w.entities[r].label for r in e.w.discourse_participants},{'customer','printer'})
                self.assertFalse(e.w.events);turn(e,'It is online.')
                refs={v.kind:r for r,v in e.w.entities.items() if v.kind in {'printer','computer'}}
                q=atom('state',subject=refs['printer'],dimension='online',value=True);a=e.ask_meaning(q)
                self.assertEqual(a['status'],'supported');self.assertTrue(e.verify_support(a));self.assertFalse(a['complete'])
                self.assertEqual([v for v,_ in e.w.values(refs['computer'],'online')],[False]);self.assertFalse(e.w.events)
                self.assertTrue(verify_transitions(e.w)['valid'])
    def test_no_global_recency_guess_when_two_same_kind_participants(self):
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'My printer is offline. I have a printer.');turn(e,'I zorked my printer.')
            self.assertFalse(e.w.events);self.assertEqual(e.w.gaps[-1]['reason'],'ambiguous_possession')
            turn(e,'It is online.');self.assertEqual(e.w.gaps[-1]['reason'],'ambiguous_reference')
            self.assertFalse(any(v is True for (r,slot),rows in e.w.history.items() if slot=='online' for _,v,_ in rows))
            # The original possession ambiguity must not authorize an occurrence.
            self.assertFalse(any(n.predicate=='unresolved_action' for n,_ in e.w.claims.values() if hasattr(n,'predicate')))
            self.assertTrue(verify_transitions(e.w)['valid'])

if __name__=='__main__':unittest.main()
