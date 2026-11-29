"""Mechanism invariants, not claims of unrestricted language performance."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.relational import kind_evidence
from cemm_grounded.model import encode
K=lambda s:Ref(s,'kind')

def supported(e,node):
    a=e.ask_meaning(node)
    return a['status']=='supported' and a['proof_verified']

class ConceptConvergence(unittest.TestCase):
    def test_definition_from_known_components_without_lesson(self):
        with Engine() as e:
            text='Radiation is heat energy that travels through space.'
            self.assertEqual(source_coverage(e.w,text)['available_pct'],87.5)
            self.assertNotIn('radiation',e.w.seed['kinds'])
            e.read(text)
            for k in ('heat energy','heat','energy','spatial participant'):
                self.assertTrue(e.verify(e.ask_meaning(atom('isa',subject=K('radiation'),kind=K(k)))))
            self.assertTrue(e.verify(e.ask_meaning(atom('motion',subject=K('radiation'),route=K('space')))))
            self.assertFalse(supported(e,atom('motion',subject=K('heat'),route=K('space'))))
            self.assertFalse(supported(e,atom('go',subject=K('radiation'),destination=K('space'))))
            self.assertFalse(e.w.entities or e.w.events or e.w.gaps)
            self.assertFalse(e.lessons or e.nominal_lessons)

    def test_first_relation_then_type_then_context(self):
        with Engine() as e:
            text='A narl travels through space.';self.assertEqual(source_coverage(e.w,text)['available_pct'],80)
            e.read(text);motion=atom('motion',subject=K('narl'),route=K('space'))
            p=e.concept_grounding('narl');self.assertTrue(p['attested']);self.assertFalse(p['types'])
            self.assertIn('spatial participant',p['role_requirements'])
            self.assertEqual(e.simulate_interaction(motion)['status'],'underdetermined')
            self.assertEqual(kind_evidence(e.w,K('narl'),'spatial participant',e.w.step)[0],None)
            e.read('Water is cold. Narl is heat energy. It travels through air.')
            self.assertTrue(e.verify(e.ask_meaning(motion)))
            self.assertEqual(e.simulate_interaction(motion)['status'],'compatible')
            self.assertTrue(e.verify(e.ask_meaning(atom('motion',subject=K('narl'),route=K('air')))))
            self.assertFalse(e.w.entities or e.w.events)
            self.assertEqual(e.concept_grounding('narl',at=1)['types'],[])

    def test_unknown_relationship_retains_handle_without_proof(self):
        with Engine() as e:
            text='A zorb glazzes water.';self.assertEqual(source_coverage(e.w,text)['available_pct'],50)
            e.read(text);p=e.concept_grounding('zorb')
            self.assertTrue(p['attested']);self.assertFalse(p['types']);self.assertTrue(p['open_dependencies'])
            e.read('Water is cold. Zorb is a kind of container. It contains ice.')
            self.assertTrue(supported(e,atom('isa',subject=K('zorb'),kind=K('container'))))
            self.assertTrue(supported(e,atom('contain',subject=K('zorb'),object=K('ice'))))
            self.assertTrue(e.concept_grounding('zorb')['open_dependencies'])
            self.assertFalse(e.w.entities or e.w.events)

    def test_unknown_modifier_does_not_get_guessed_type(self):
        with Engine() as e:
            e.read('A machine travels through blorpy space.')
            self.assertTrue(e.concept_grounding('blorpy space')['attested'])
            self.assertFalse(supported(e,atom('isa',subject=K('blorpy space'),kind=K('space'))))
            self.assertFalse(supported(e,atom('motion',subject=K('machine'),route=K('blorpy space'))))

    def test_native_simulation_is_read_only_and_guarded(self):
        with Engine() as e:
            e.read('A glorp is a container.')
            before=(dict(e.w.claims),dict(e.w.history),list(e.w.events))
            q=e.simulate_interaction(atom('contain',subject=K('glorp'),object=K('water')))
            self.assertEqual(q['status'],'compatible');self.assertTrue(q['conditional_effects'])
            self.assertFalse(q['committed'] or q['actual_occurrence'])
            self.assertFalse(supported(e,atom('contain',subject=K('glorp'),object=K('water'))))
            self.assertEqual(e.simulate_interaction(atom('motion',subject=K('account'),route=K('space')))['status'],'incompatible')
            self.assertEqual(e.simulate_interaction(atom('open',subject=K('person'),object=K('door')))['status'],'underdetermined')
            self.assertEqual(before,(dict(e.w.claims),dict(e.w.history),list(e.w.events)))

    def test_composition_uses_source_taxonomy_and_replay(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'test.db'
            with Engine(db) as e:
                e.read('A lerp is heat. Velt is lerp energy that travels through space.')
                target=atom('isa',subject=K('velt'),kind=K('lerp'))
                a=e.ask_meaning(target);self.assertTrue(e.verify(a))
                self.assertTrue(any(t['step']==1 for t in a['trace'].values()))
                profile=e.concept_grounding('velt')
            with Engine(db) as e:
                self.assertEqual(profile,e.concept_grounding('velt'))
                e.withdraw(1)
                self.assertFalse(supported(e,target))

    def test_no_synonymy_or_conflicting_compound_proof(self):
        with Engine() as e:
            e.read('Heat is not energy. Radiation is heat energy that travels through space.')
            self.assertFalse(supported(e,atom('isa',subject=K('radiation'),kind=K('heat'))))
            self.assertFalse(e.w.entities)
            self.assertTrue(e.concept_grounding('radiation')['attested'])
        with Engine() as e:
            e.read('A zorb is an account that travels through space.')
            self.assertFalse(supported(e,atom('motion',subject=K('zorb'),route=K('space'))))

if __name__=='__main__':unittest.main()
