"""Shared native query boundaries, partial roles, and preserved source scope."""
import unittest

from cemm_grounded import Engine, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Form, Number, Ref, Var, decode


def reader(engine,text,**options):
    source=ContinuousMeaning(engine,situated=True,incremental=True,**options)
    source.append(text)
    return source


def supported(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


class BroadQueryComprehension(unittest.TestCase):
    def partial(self,answer):
        self.assertEqual(answer['status'],'partial_description',answer)
        self.assertEqual(answer['evidence_level'],'source_description')
        self.assertTrue(answer['conditional_on_interpretation'])
        self.assertFalse(answer['support_verified']);self.assertFalse(answer['committed'])
        return answer

    def test_unknown_action_queries_reuse_owned_roles_without_a_lexical_lesson(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child frints a box. The box is blue.')
            child=source.describe('child')['reference'];box=source.describe('box')['reference']
            revision=engine.seq
            subject=self.partial(source.converse('Who frints the box?'))
            self.assertEqual(subject['bindings'],[{'answer':child}])
            obj=self.partial(source.converse('What does the child frint?'))
            self.assertEqual(obj['bindings'],[{'answer':box}])
            self.assertTrue(any(x['lexical_dependencies'] for x in obj['source_interpretations']))
            self.assertTrue(self.partial(source.converse('Does the child frint the box?'))['matches_description'])
            self.assertEqual(source.ask('Does the child frint the box?')['status'],'unknown')
            self.assertEqual(source.converse('Who closes the box?')['status'],'unknown')
            self.assertTrue(supported(source.converse('Is the box blue?')))
            self.assertTrue(any(n['surface']=='frints' for n in source.learning_needs()))
            self.assertEqual(engine.seq,revision)
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_exact_unfamiliar_multiword_participants_are_queryable(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A metal container frints a polished widget.')
            container=source.describe('metal container')['reference']
            widget=source.describe('polished widget')['reference']
            self.assertEqual(self.partial(source.converse('What does the metal container frint?'))['bindings'],[{'answer':widget}])
            self.assertEqual(self.partial(source.converse('Who frints the polished widget?'))['bindings'],[{'answer':container}])
            self.assertEqual(source.converse('What does the polished mechanism frint?')['status'],'unknown')

    def test_punctuated_capitalized_names_share_source_and_query_address(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'Dr. Ada Lovelace is warm. Dr. Ada Lovelace frints a box.')
            identity=source.describe('dr. ada lovelace')['reference']
            self.assertTrue(supported(source.converse('Is Dr. Ada Lovelace warm?')))
            self.assertEqual(self.partial(source.converse('Who frints the box?'))['bindings'],[{'answer':identity}])
            self.assertEqual(self.partial(source.converse('What does Dr. Ada Lovelace frint?'))['bindings'],[{'answer':source.describe('box')['reference']}])
            self.assertFalse(engine.w.entities)

    def test_unknown_passive_roles_match_regular_surface_without_changing_tense(self):
        with Engine(diagnostics=False) as engine:
            present=reader(engine,'A box is frinted by a child.')
            self.assertEqual(self.partial(present.converse('Who frints the box?'))['bindings'],[{'answer':present.describe('child')['reference']}])
            self.assertEqual(self.partial(present.converse('What is the box frinted by?'))['bindings'],[{'answer':present.describe('child')['reference']}])
            self.assertEqual(self.partial(present.converse('What is frinted by the child?'))['bindings'],[{'answer':present.describe('box')['reference']}])
            past=reader(engine,'A box was frinted by a child.')
            answer=self.partial(past.converse('Who did frint the box?'))
            self.assertEqual(answer['bindings'],[{'answer':past.describe('child')['reference']}])
            self.assertTrue(all(decode(s['meaning']).op=='past' for s in answer['source_interpretations']))
            self.assertEqual(self.partial(past.converse('What was the box frinted by?'))['bindings'],answer['bindings'])
            self.assertEqual(past.converse('Who frints the box?')['status'],'unknown')
            self.assertFalse(engine.w.events)

    def test_measured_nominal_answer_retains_its_restriction_inside_the_role(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box is blue. It is frinted by a narrow metal shell 7 zelts thick.')
            answer=self.partial(source.converse('What frints the box?'))
            value=decode(answer['bindings'][0]['answer'])
            self.assertEqual(value.predicate,'restricted')
            roles=dict(value.roles);restriction=dict(roles['content'].roles)
            self.assertEqual(restriction['value'],Number(7,'zelts'))
            self.assertEqual(restriction['surface'],'thick')
            naked=atom('unresolved_property',subject=roles['subject'],surface='thick',value=Var('answer','any'))
            self.assertEqual(source.ask_meaning(naked)['status'],'unknown')

    def test_scoped_unknown_interaction_can_answer_only_matching_modal(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child might frint a box.')
            answer=self.partial(source.converse('What might the child frint?'))
            self.assertEqual(decode(answer['bindings'][0]['answer']),Ref('box','kind'))
            self.assertTrue(all(decode(s['meaning']).op=='possible' for s in answer['source_interpretations']))
            self.assertEqual(source.converse('What does the child frint?')['status'],'unknown')
            self.assertEqual(source.converse('What can the child frint?')['status'],'unknown')
            self.assertFalse(source.inspect()['consensus']['working_world'].entities)

    def test_negative_unknown_interaction_does_not_supply_a_positive_wh_answer(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child does not frint a box.')
            query=atom('unresolved_action',surface='frint',subject=Ref('child','kind'),object=Var('answer','any'))
            exact=self.partial(source.ask_meaning(Form('not',(query,))))
            self.assertEqual(decode(exact['bindings'][0]['answer']),Ref('box','kind'))
            self.assertEqual(source.ask_meaning(query)['status'],'unknown')
            self.assertEqual(source.converse('Who frints the box?')['status'],'unknown')

    def test_contrary_opaque_descriptions_remain_visible_for_boolean_and_wh_queries(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child frints a box. The child does not frint the box.')
            for question in ('Does the child frint the box?','Who frints the box?'):
                answer=source.converse(question)
                self.assertEqual(answer['status'],'conflict',answer)
                self.assertTrue(answer['conflicting_descriptions'])
                self.assertIsNone(answer['matches_description'])
                self.assertEqual({r['description_polarity'] for r in answer['source_interpretations']},{'matching','opposing'})
                self.assertFalse(answer['support_verified'])
            property_source=reader(engine,'A box is velty. The box is not velty.')
            answer=property_source.converse('Is the box velty?')
            self.assertEqual(answer['status'],'conflict')
            self.assertTrue(answer['conflicting_descriptions'])

    def test_a_fixed_query_subject_does_not_resolve_an_ambiguous_source_pronoun(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A norvel is blue. A norvel is red. It frints a box.')
            identities=source.inspect()['consensus']['semantic_dependencies']['identities']
            refs=[decode(row['reference']) for row in identities if row['label']=='norvel' and decode(row['reference']).sort=='entity']
            self.assertEqual(len(refs),2)
            for ref in refs:
                answer=self.partial(source.ask_meaning(atom('unresolved_action',surface='frints',subject=ref,object=Var('answer','any'))))
                self.assertTrue(answer['ambiguous']);self.assertFalse(answer['identity_resolved'])
                self.assertEqual(len(answer['reference_dependencies'][0]['candidates']),2)
            source.append('It does not frint the box.')
            answer=self.partial(source.ask_meaning(atom('unresolved_action',surface='frints',subject=refs[0],object=Var('answer','any'))))
            self.assertTrue(answer['conflicting_descriptions'])
            self.assertTrue(answer['conflict_conditional_on_interpretation'])
            self.assertIsNone(answer['matches_description'])

    def test_open_property_value_uses_attested_dimension_and_original_unit(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A glinter is 7 zelts in breadth.')
            answer=self.partial(source.converse('What is the breadth of the glinter?'))
            self.assertEqual(decode(answer['bindings'][0]['answer']),Number(7,'zelts'))
            self.assertEqual(source.converse('What is the radius of the glinter?')['status'],'unknown')
            self.assertNotIn('breadth',engine.w.seed['dimensions'])
            self.assertTrue(self.partial(source.converse('Is the glinter 7 zelts in breadth?'))['matches_description'])
            self.assertEqual(source.converse('Is the glinter 8 zelts in breadth?')['status'],'unknown')
            source.replace('A glinter is 11 zelts in breadth.')
            self.assertEqual(decode(self.partial(source.converse('What is the breadth of the glinter?'))['bindings'][0]['answer']),Number(11,'zelts'))
            measured=reader(engine,'A box is 7 kilograms in mass. The box is 11 zelts in mass.')
            known=measured.converse('What is the mass of the box?')
            self.assertTrue(supported(known),known)
            self.assertEqual(decode(known['native_answer']['bindings'][0]['answer']),Number(7,'kg'))
            from cemm_grounded.grounding import atoms
            source_terms=[n for u in measured.inspect()['units'] for row in u['alternatives'] if row['provider']=='native_graph' for n in atoms(decode(row['content']))]
            self.assertTrue(any(n.predicate=='unresolved_property' and dict(n.roles).get('value')==Number(11,'zelts') for n in source_terms))

    def test_measured_property_under_possibility_preserves_scope(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box might be 7 zelts in breadth.')
            answer=self.partial(source.converse('Might the box be 7 zelts in breadth?'))
            self.assertTrue(answer['matches_description'])
            self.assertTrue(all(decode(s['meaning']).op=='possible' for s in answer['source_interpretations']))
            self.assertEqual(source.converse('What is the breadth of the box?')['status'],'unknown')
            self.assertEqual(source.converse('Is the box 7 zelts in breadth?')['status'],'unknown')

    def test_nested_past_states_are_not_current_and_remain_locally_readable(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box was not cold and was blue.')
            # A complete past conjunction now has native component proofs,
            # rather than only a structural description. Preserve the original
            # behavioral requirements: historical scope and no execution.
            blue=source.converse('Was the box blue?')
            self.assertEqual(blue['status'],'supported');self.assertTrue(blue['native_answer']['proof_verified'])
            self.assertEqual(blue['evidence_level'],'closed_agreement')
            self.assertFalse(blue['committed']);self.assertFalse(blue['support_verified'])
            cold=self.partial(source.converse('Was the box cold?'))
            self.assertFalse(cold['matches_description'])
            self.assertEqual(source.converse('Is the box blue?')['status'],'unknown')
            self.assertEqual(source.converse('Is the box cold?')['status'],'unknown')

    def test_possession_interpretation_is_conditional_and_past(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A technician had narvium.')
            answer=self.partial(source.converse('Did the technician have narvium?'))
            self.assertTrue(any(r['reason']=='possession_or_perfect' for s in answer['source_interpretations'] for r in s['interpretation_requirements']))
            self.assertEqual(source.ask('Did the technician have narvium?')['status'],'unknown')
            self.assertEqual(source.converse('Does the technician have narvium?')['status'],'unknown')


if __name__=='__main__':unittest.main()
