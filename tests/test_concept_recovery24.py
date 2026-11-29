"""Source-backed conceptual convergence, not a language-construction suite."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.model import encode
from cemm_grounded.inspection import source_coverage
from cemm_grounded.audit import verify_transitions

K=lambda n:Ref(n,'kind')
def isa(s,k):return atom('isa',subject=K(s),kind=K(k))
def motion(s,r):return atom('motion',subject=K(s),route=K(r))

def verified(e,n):
    a=e.ask_meaning(n)
    return a['status']=='supported' and e.verify(a)

class ConceptRecovery(unittest.TestCase):
    def test_recover_original_dependency_not_new_fact_or_lesson(self):
        with Engine() as e:
            text='A machine travels through blorpy space.'
            e.read(text);q=motion('machine','blorpy space')
            self.assertFalse(verified(e,q))
            self.assertFalse(verified(e,isa('blorpy space','space')))
            e.read('Blorpy space is space.')
            self.assertTrue(verified(e,q));a=e.ask_meaning(q)
            self.assertEqual({t['input'] for t in a['trace'].values() if t['step']},{'u1r1','u2r1'})
            self.assertFalse(e.w.entities or e.w.events or e.w.history or e.lessons or e.nominal_lessons)
            self.assertFalse(verified(e,motion('machine','space')))
            self.assertFalse(verified(e,isa('space','blorpy space')))
            self.assertEqual(e.grounding_report()['sources'][0]['status'],'grounded')
            self.assertTrue(e.concept_grounding('blorpy space')['recovered_meanings'])
            self.assertFalse(e.concept_grounding('blorpy space')['open_dependencies'])
            self.assertFalse(e.ask_meaning(q,at=1)['complete'])

    def test_recursive_taxonomy_and_bare_reference_before_grounding(self):
        with Engine() as e:
            text='A lerp is blorpy space.'
            self.assertEqual(source_coverage(e.w,text)['available_pct'],60)
            e.read(text);e.read('A velt is lerp.')
            self.assertFalse(verified(e,isa('velt','space')))
            e.read('Blorpy space is space.')
            a=e.ask_meaning(isa('velt','space'))
            self.assertTrue(e.verify(a))
            self.assertEqual({t['input'] for t in a['trace'].values() if t['step']},{'u1r1','u2r1','u3r1'})
            self.assertFalse(verified(e,isa('space','velt')))

    def test_later_constituent_meaning_resolves_original_compound(self):
        with Engine() as e:
            e.read('A velt is lerp energy. Lerp is heat.')
            self.assertTrue(verified(e,isa('velt','energy')))
            self.assertTrue(verified(e,isa('velt','lerp')))
            self.assertFalse(verified(e,isa('energy','lerp')))

    def test_recovery_preserves_negative_and_conditional_scopes(self):
        q=motion('blorpy air','space');cold=atom('state',subject=K('water'),dimension='cold',value=True)
        for text,expected,foils in [
            ('Blorpy air does not travel through space.',Form('not',(q,)),[q]),
            ('If blorpy air travels through space, water is cold.',Form('if',(q,cold)),[q,cold]),
            ('Blorpy air might travel through space.',Form('possible',(q,)),[q])]:
            with self.subTest(text=text),Engine() as e:
                e.read(text);e.read('Blorpy air is air.')
                self.assertTrue(verified(e,expected),e.ask_meaning(expected))
                for foil in foils:self.assertFalse(verified(e,foil))
                self.assertFalse(e.w.events or e.w.entities)

    def test_replay_withdrawal_and_disputed_definition(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'test.db';q=motion('machine','blorpy space')
            with Engine(db) as e:
                e.read('A machine travels through blorpy space. Blorpy space is space.')
                self.assertTrue(verified(e,q))
            with Engine(db) as e:
                self.assertTrue(verified(e,q));e.read('Blorpy space is not space.')
                self.assertFalse(verified(e,q));e.withdraw(3)
                self.assertTrue(verified(e,q));e.withdraw(2)
                self.assertFalse(verified(e,q))
            with Engine(db) as e:self.assertFalse(verified(e,q))

    def test_late_incompatible_type_reopens_original_interaction(self):
        with Engine() as e:
            e.read('A narl travels through space.');q=motion('narl','space')
            self.assertTrue(verified(e,q));e.read('Narl is an account.')
            a=e.ask_meaning(q);self.assertEqual(a['status'],'unknown')
            self.assertTrue(any(g['gap']=='role_grounding_conflict' for g in a['coverage']['blocking']))
            self.assertEqual(e.simulate_interaction(q)['status'],'incompatible')
            self.assertTrue(e.verify(e.ask_meaning(q,at=1)))
            e.withdraw(2);self.assertTrue(verified(e,q))

    def test_native_facet_question_preserves_route_not_arrival(self):
        with Engine() as e:
            e.read('Radiation is heat energy that travels through space. It travels through air.')
            answer=e.ask('Where does radiation travel?')
            self.assertTrue(e.verify(answer));self.assertEqual(answer['query_interpretation']['role'],'route')
            self.assertEqual({b['answer']['name'] for b in answer['bindings']},{'space','air'})
            self.assertFalse(verified(e,atom('go',subject=K('radiation'),destination=K('space'))))
            self.assertFalse(verified(e,atom('in',subject=K('radiation'),object=K('space'))))

    def test_audit_rejects_changed_retained_meaning(self):
        with Engine() as e:
            e.read('A machine travels through blorpy space. Blorpy space is space.')
            gap=next(g for g in e.w.gaps if g['detail'].get('retained_trace'))
            gap['detail']['meaning']=encode(motion('water','space'))
            self.assertFalse(verify_transitions(e.w)['valid'])

if __name__=='__main__':unittest.main()
