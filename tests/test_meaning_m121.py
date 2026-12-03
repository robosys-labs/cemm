"""Source examples and form learning retain their actual semantic dependencies."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref
from cemm_grounded.acquisition import surface_relation, surface_tense
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Form, Var, atom, decode, encode
from cemm_grounded.grounding import atoms


def read(engine,text,source_id=None):
    reader=ContinuousMeaning(engine,situated=True,incremental=True,
                             relational_composition=True,source_id=source_id)
    reader.append(text)
    return reader


class MeaningM121(unittest.TestCase):
    def test_explicit_example_survives_open_sibling_and_modal_comparison(self):
        source=('A want may be something like a gym membership, cable subscription, '
                'or buying coffee each morning rather than making it at home.')
        with Engine(diagnostics=False) as engine:
            reader=read(engine,source)
            before=reader.inspect()['units'][0]['alternatives']
            answer=reader.converse('Can a gym membership be a want?')
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(answer['answer_scope'],'source_examples')
            self.assertIsNone(answer['matches_description'])
            self.assertFalse(answer['support_verified'])
            self.assertEqual(answer['source_interpretations'][0]['example'],
                             {'type':'Ref','name':'gym membership','sort':'kind'})
            self.assertEqual(answer['source_interpretations'][0]['source'],source)
            self.assertTrue(any(row['reason']=='source_modal_comparison_open'
                                and row['query_modifier']=='can' and row['source_modifiers']==['may']
                                for row in answer['source_restrictions']))
            self.assertEqual(reader.ask('Can a gym membership be a want?')['status'],'unknown')
            self.assertEqual(reader.converse('Is every gym membership a want?')['status'],'unknown')
            self.assertEqual(reader.inspect()['units'][0]['alternatives'],before)
            self.assertFalse(engine.w.claims);self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_unresolved_relation_returns_evidence_without_classification(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'Obligations typically include things like rent, utilities, and childcare.')
            answer=reader.converse('Is rent an obligation?')
            self.assertEqual(answer['status'],'unknown')
            self.assertEqual(answer['reason'],'source_relation_unresolved')
            source=answer['related_source_descriptions'][0]
            self.assertEqual(source['example'],{'type':'Ref','name':'rent','sort':'kind'})
            reasons={r['reason'] for r in source['interpretation_requirements']}
            self.assertTrue({'source_relation_unresolved','category_number_form_open'}<=reasons)
            self.assertEqual(reader.converse('Is rent a want?')['status'],'unknown')
            self.assertNotIn('related_source_descriptions',reader.converse('Is rent a want?'))
            self.assertFalse(engine.w.claims)

    def test_examples_do_not_escape_nonfactive_or_negative_scope(self):
        with Engine(diagnostics=False) as engine:
            for source in ('If a want is something like a box, a person goes home.',
                           'A want is not something like a box.',
                           'A want may not be something like a box.',
                           'A person said that a want is something like a box.'):
                reader=read(engine,source)
                query=atom('isa',subject=Ref('box','kind'),kind=Ref('want','kind'))
                answer=reader.ask_meaning(query)
                self.assertEqual(answer['status'],'unknown',source)
                self.assertNotIn('source_examples',answer.get('answer_scope',''))

    def test_example_replacement_reopen_and_withdraw(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'reading.db'
            with Engine(path,diagnostics=False) as engine:
                reader=read(engine,'A container may be something like a box.',source_id='examples')
                self.assertEqual(reader.converse('Can a box be a container?')['status'],'partial_description')
                reader.replace('A container may be something like a bottle.')
                self.assertEqual(reader.converse('Can a box be a container?')['status'],'unknown')
                self.assertEqual(reader.converse('Can a bottle be a container?')['status'],'partial_description')
            with Engine(path,diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True,source_id='examples')
                self.assertEqual(reader.converse('Can a bottle be a container?')['status'],'partial_description')
                reader.withdraw()
                self.assertEqual(reader.converse('Can a bottle be a container?')['status'],'unknown')

    def test_external_irregular_form_precedes_meaning_and_survives_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'knowledge.db'
            with Engine(path,diagnostics=False) as engine:
                reader=read(engine,'A child clent a box.',source_id='form-source')
                self.assertEqual(reader.converse('What did the child glent?')['status'],'unknown')
                receipt=reader.acquire([{'id':'grammar','text':'Clent is the past tense of glent.'}])
                self.assertEqual(len(receipt['action_definitions']),1)
                self.assertTrue(any(r['result']=='admitted_surface_paradigm' for r in receipt['action_attempts']))
                self.assertEqual(surface_tense(engine.w,'clent'),'past')
                self.assertNotIn('glent',engine.w.forms);self.assertNotIn('clent',engine.w.forms)
                answer=reader.converse('What did the child glent?')
                self.assertEqual(answer['status'],'partial_description')
                self.assertEqual({r['label'] for r in answer['binding_references']},{'box'})
                self.assertEqual(reader.converse('What does the child glent?')['status'],'unknown')
                bundle=engine.export_knowledge()
                self.assertFalse(bundle['omitted']);self.assertEqual(len(bundle['action_definitions']),1)
            with Engine(path,diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True,source_id='form-source')
                self.assertEqual(reader.converse('What did the child glent?')['status'],'partial_description')
                reader.acquire([{'id':'meaning','text':'Glent means to open.'}])
                self.assertEqual(engine.w.forms['clent'],'open')
                self.assertEqual(reader.converse('Did the child open the box?')['status'],'supported')
                engine.withdraw_lesson('glent')
                self.assertNotIn('clent',engine.w.forms)
                self.assertEqual(reader.converse('What did the child glent?')['status'],'partial_description')
                engine.withdraw_lesson('clent')
                self.assertIsNone(surface_relation(engine.w,'clent','glent'))
                self.assertEqual(reader.converse('What did the child glent?')['status'],'unknown')
                self.assertFalse(engine.w.events)
            with Engine(diagnostics=False) as other:
                receipt=other.import_knowledge(bundle)
                self.assertEqual(receipt['imported_action_definitions'],1)
                self.assertEqual(surface_tense(other.w,'clent'),'past')
                self.assertNotIn('clent',other.w.forms)

    def test_competing_and_cyclic_external_paradigms_do_not_resolve_meaning(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A child clent a box.')
            receipt=reader.acquire([{'id':'grammar','text':'Clent is the past tense of glent. Clent is the past tense of plent.'}])
            self.assertFalse(receipt['action_definitions']);self.assertIsNone(surface_tense(engine.w,'clent'))
            self.assertTrue(any(r['result']=='competing_source_definitions' for r in receipt['action_attempts']))
            receipt=reader.acquire([{'id':'cycle','text':'Clent is the past tense of glent. Glent is the past tense of clent.'}])
            self.assertTrue(any(r['result']=='definition_cycle' for r in receipt['action_attempts']))
            self.assertNotIn('clent',engine.w.forms);self.assertNotIn('glent',engine.w.forms)
            self.assertFalse(engine.w.events)

    def test_negated_form_evidence_blocks_new_paradigm(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A child clent a box.')
            receipt=reader.acquire([{'id':'contradicted-form',
                'text':'Clent is the past tense of glent. Clent is not the past tense of glent.'}])
            self.assertFalse(receipt['action_definitions'])
            self.assertIsNone(surface_tense(engine.w,'clent'))
            self.assertTrue(any(r['result']=='competing_source_definitions' for r in receipt['action_attempts']))
            self.assertEqual(reader.converse('What did the child glent?')['status'],'unknown')
            self.assertFalse(engine.export_knowledge()['action_definitions'])

    def test_collection_member_readout_retains_unknown_distribution(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'old Dr. Kemi took a basket and her umbrella.')
            receipt=reader.acquire([{'id':'grammar','text':'Took is the past tense of take.'}])
            self.assertTrue(receipt['action_definitions'])
            answer=reader.converse('Did Dr. Kemi take a basket?')
            self.assertEqual(answer['status'],'partial_description')
            self.assertIsNone(answer['matches_description'])
            self.assertTrue(any(r['reason']=='collection_operand_membership'
                                and not r['distributivity_resolved'] for r in answer['source_restrictions']))
            self.assertTrue(any(r['reason']=='source_bearer_restriction' for r in answer['source_restrictions']))
            self.assertEqual(reader.ask('Did Dr. Kemi take a basket?')['status'],'unknown')
            self.assertNotIn('take',engine.w.forms);self.assertNotIn('took',engine.w.forms)
            engine.withdraw_lesson('took')
            self.assertEqual(reader.converse('Did Dr. Kemi take a basket?')['status'],'unknown')

    def test_open_nominal_relationship_has_source_local_clarification(self):
        with Engine(diagnostics=False) as engine:
            source='A person had a token of gratitude.'
            reader=read(engine,source)
            targets=[n for n in reader.learning_needs('token') if n.get('construction')=='nominal_relation']
            self.assertEqual(len(targets),1)
            target=targets[0];self.assertEqual(target['marker'],'of')
            a,b=target['sources'][0]['span'];self.assertEqual(source[a:b],'of gratitude')
            self.assertFalse(target['sources'][0]['asserted'])
            self.assertTrue(any(q['dependency']['kind']=='construction' and q['dependency']['span']==[a,b]
                                for q in reader.clarifications('token',limit=32)))
            reader.replace('A person had a token.')
            self.assertFalse(any(n.get('construction')=='nominal_relation' for n in reader.learning_needs()))
            self.assertFalse(engine.w.claims)

    def test_generic_query_perspective_requires_owned_native_source(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'Knowing your spending can help you prioritize.')
            answer=reader.ask('What can you prioritize?')
            self.assertEqual(answer['status'],'unknown')
            self.assertIsNotNone(answer.get('query_meaning'))
            self.assertEqual(answer['query_perspective']['source_units'],[0])
            self.assertFalse(answer['query_perspective']['identifies_reader'])
            reader.replace('A person said that knowing your spending can help you prioritize.')
            answer=reader.ask('What can you prioritize?')
            self.assertEqual(answer['status'],'unknown')
            self.assertNotIn('query_perspective',answer)
            reader.withdraw()
            self.assertNotIn('query_perspective',reader.ask('What can you prioritize?'))
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_generic_temporal_readout_keeps_condition_and_open_measurement(self):
        source=('A radiosonde is a machine. As the radiosonde is carried aloft, '
                'it measures pressure, temperature, and relative humidity.')
        with Engine(diagnostics=False) as engine:
            reader=read(engine,source)
            answer=reader.converse('What does the radiosonde measure?')
            self.assertEqual(answer['status'],'partial_description')
            self.assertTrue(answer['conditional_on_interpretation'])
            self.assertFalse(answer['support_verified'])
            self.assertEqual({r['reason'] for r in answer['source_restrictions']},
                             {'source_generic_description','source_temporal_condition'})
            condition=next(r['condition'] for r in answer['source_restrictions']
                           if r['reason']=='source_temporal_condition')
            self.assertTrue(any(a.predicate=='unresolved_fragment'
                                and dict(a.roles).get('surface')=='the radiosonde is carried aloft'
                                for a in atoms(decode(condition))))
            result=decode(answer['bindings'][0]['answer'])
            self.assertTrue(any(a.predicate=='unresolved_nominal'
                                and dict(a.roles).get('surface')=='relative humidity' for a in atoms(result)))
            self.assertEqual(reader.ask('What does the radiosonde measure?')['status'],'unknown')
            reader.withdraw()
            self.assertEqual(reader.converse('What does the radiosonde measure?')['status'],'unknown')

    def test_temporal_projection_never_crosses_negative_modal_quote_or_condition(self):
        with Engine(diagnostics=False) as engine:
            query=atom('measure',subject=Ref('radiosonde','kind'),object=Var('answer','any'))
            for source in ('A radiosonde does not measure pressure and temperature.',
                           'A radiosonde may measure pressure and temperature.',
                           'If a radiosonde measures pressure and temperature, a box is blue.',
                           'A person said that a radiosonde measures pressure and temperature.'):
                reader=read(engine,'A radiosonde is a machine. '+source)
                roots=[a for a in reader.inspect()['units'][-1]['alternatives'] if a['provider']=='native_graph']
                self.assertTrue(roots,source)
                self.assertEqual(reader.ask_meaning(query)['status'],'unknown',source)
                self.assertEqual(reader.ask_meaning(query,mode='strict')['status'],'unknown',source)
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)


if __name__=='__main__':unittest.main()
