"""Continuous source, partial answers and identity-local learning behavior."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Gap, atom
from cemm_grounded.model import Var, decode
from cemm_grounded.continuous_meaning import ContinuousMeaning


def positive(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


def reader(engine,text='',**options):
    result=ContinuousMeaning(engine,situated=True,incremental=True,**options)
    if text:result.append(text)
    return result


class SemanticDependencies(unittest.TestCase):
    def test_partial_source_and_learning_survive_reopen_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'episode.db'
            text='A child opens a box and daxes the box.'
            with Engine(path,diagnostics=False) as engine:
                source=reader(engine,text,source_id='reading')
                reference=source.describe('box')['reference']
                self.assertTrue(positive(source.converse('Does the child open the box?')))
                self.assertTrue(any(n['surface']=='daxes' for n in source.learning_needs()))
                source.teach('Daxes means closes.')
                self.assertEqual(source.describe('box')['reference'],reference)
                self.assertTrue(positive(source.converse('Does the child close the box?')))
                self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)
            with Engine(path,diagnostics=False) as engine:
                source=reader(engine,source_id='reading')
                self.assertEqual(source.text,text)
                self.assertEqual(source.describe('box')['reference'],reference)
                self.assertTrue(positive(source.converse('Does the child close the box?')))
                engine.withdraw_lesson('daxes')
                self.assertFalse(positive(source.converse('Does the child close the box?')))
                self.assertTrue(positive(source.converse('Does the child open the box?')))
                self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)
                source.withdraw()
            with Engine(path,diagnostics=False) as engine:
                source=reader(engine,source_id='reading')
                self.assertEqual(source.text,'')
                self.assertFalse(positive(source.converse('Does the child open the box?')))

    def test_readers_share_source_revisions_without_asserting_them(self):
        with Engine(diagnostics=False) as engine:
            first=reader(engine,'A box is blue.',source_id='shared')
            second=reader(engine,source_id='shared')
            second.append('The box is warm.')
            self.assertTrue(positive(first.converse('Is the box warm?')))
            first.replace('A box is red.')
            self.assertTrue(positive(second.converse('Is the box red?')))
            self.assertFalse(positive(second.converse('Is the box blue?')))
            self.assertFalse(engine.w.claims);self.assertFalse(engine.w.entities)

    def test_source_conflict_and_invalid_edit_preserve_saved_evidence(self):
        with Engine(diagnostics=False) as engine:
            first=reader(engine,'A box is blue.',source_id='shared')
            second=reader(engine,source_id='shared')
            first.append('The box is warm.')
            saved=dict(engine.reading_sources['shared']);revision=engine.seq
            with self.assertRaisesRegex(Gap,'stale_reading_source'):
                second.replace('A box is red.')
            self.assertEqual(engine.reading_sources['shared'],saved)
            with self.assertRaisesRegex(Gap,'continuous_unit_budget'):
                first.replace(' '.join(['A box is blue.']*33))
            self.assertEqual(engine.reading_sources['shared'],saved)
            self.assertEqual(first.text,saved['text']);self.assertEqual(engine.seq,revision)

    def test_identity_local_roles_learning_and_deferred_questions(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child opens a box and daxes the box. A device is velty. The box is blue.')
            box=source.describe('box');reference=box['reference']
            self.assertTrue(any(r['predicate']=='unresolved_action' and r['role']=='object' for r in box['roles']))
            self.assertTrue(any(r['predicate']=='state' and r['role']=='subject' for r in box['roles']))
            self.assertEqual({n['surface'] for n in source.learning_needs('box')},{'daxes'})
            self.assertFalse(source.clarifications('box',final=False))
            questions=source.clarifications('box')
            self.assertEqual(questions[0]['identity'],reference)
            self.assertEqual(questions[0]['dependency']['surface'],'daxes')
            self.assertTrue(positive(source.converse('Is the box blue?')))
            source.teach('Daxes means closes.')
            self.assertEqual(reference,source.describe('box')['reference'])
            self.assertFalse(source.learning_needs('box'))
            self.assertFalse(source.clarifications('box'))
            other=reader(engine,'A box is blue.')
            self.assertNotEqual(reference,other.describe('box')['reference'])
            self.assertFalse(engine.w.events)

    def test_person_question_uses_native_identity_domain(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child is warm. He opens a box. The box is blue.')
            self.assertTrue(positive(source.converse('Is he warm?')))
            self.assertTrue(positive(source.converse('Does he open the box?')))
            self.assertFalse(positive(source.converse('Is he blue?')))
            source.append('A person is cold.')
            self.assertFalse(positive(source.converse('Is he warm?')))
            self.assertFalse(positive(source.converse('Is she cold?')))

    def test_opaque_identity_keeps_unknown_property_and_known_state_together(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A norvel is velty. The norvel is blue.')
            profile=source.describe('norvel');reference=profile['reference']
            self.assertEqual(reference['sort'],'entity')
            self.assertTrue(any(d.get('surface')=='velty' for d in profile['open_dependencies']))
            self.assertTrue(positive(source.converse('Is the norvel blue?')))
            source.teach('Velty means warm.')
            self.assertEqual(source.describe('norvel')['reference'],reference)
            self.assertTrue(positive(source.converse('Is the norvel warm?')))
            engine.withdraw_lesson('velty')
            self.assertFalse(positive(source.converse('Is the norvel warm?')))
            self.assertTrue(positive(source.converse('Is the norvel blue?')))

    def test_location_and_role_queries_preserve_the_identity_registry(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box is in a room. It is blue. A child opens the box.')
            box=source.describe('box')['reference'];room=source.describe('room')['reference']
            before=source.inspect()['scene_base'].fork()
            answer=source.converse('Where is the box?')
            self.assertTrue(positive(answer));self.assertEqual(answer['native_answer']['bindings'],[{'place':room}])
            self.assertTrue(positive(source.converse('Who opens the box?')))
            self.assertEqual(source.describe('box')['reference'],box)
            self.assertEqual(source.inspect()['scene_base'].entities,before.entities)
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)

    def test_unknown_relation_can_describe_owned_roles_without_asserting_it(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child opens a box and daxes the box.')
            child=decode(source.describe('child')['reference']);box=source.describe('box')['reference']
            query=atom('unresolved_action',surface='daxes',subject=child,object=Var('answer','entity'))
            answer=source.ask_meaning(query)
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(answer['bindings'],[{'answer':box}])
            self.assertFalse(answer['support_verified']);self.assertFalse(answer['committed'])
            self.assertTrue(answer['conditional_on_interpretation'])
            self.assertEqual(source.ask_meaning(query,mode='strict')['status'],'unknown')
            for tail in ('The child might dax the box.','The child does not dax the box.',
                         'If the child daxes the box, the box is warm.','The child says, "I dax the box."'):
                scoped=reader(engine,'A child is warm. A box is blue. '+tail)
                subject=decode(scoped.describe('child')['reference'])
                for surface in ('dax','daxes'):
                    naked=atom('unresolved_action',surface=surface,subject=subject,object=Var('answer','entity'))
                    self.assertEqual(scoped.ask_meaning(naked)['status'],'unknown',tail)
            self.assertFalse(engine.w.events)

    def test_partial_role_projection_does_not_resolve_missing_role_or_reference(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child eats and opens a box.')
            answer=source.ask_meaning(atom('eat',subject=Var('answer','entity')))
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(answer['bindings'],[{'answer':source.describe('child')['reference']}])
            self.assertEqual(source.ask_meaning(atom('eat',object=Var('answer','entity')))['status'],'unknown')
            ambiguous=reader(engine,'A machine is gray. A box is blue. It daxes food.')
            subject=decode(ambiguous.describe('machine')['reference'])
            answer=ambiguous.ask_meaning(atom('unresolved_action',surface='daxes',subject=subject,object=Var('answer','any')))
            self.assertEqual(answer['status'],'partial_description')
            self.assertTrue(answer['ambiguous']);self.assertFalse(answer['identity_resolved'])
            self.assertTrue(answer['reference_dependencies'])
            self.assertFalse(engine.w.events)

    def test_narrated_past_role_answer_keeps_scope_and_event_distinction(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child opened a box.')
            answer=source.converse('Who opened the box?')
            self.assertTrue(positive(answer));self.assertEqual(answer['query_interpretation'],'narrated_occurrence')
            self.assertEqual(answer['native_answer']['bindings'][0]['answer'],source.describe('child')['reference'])
            query=atom('situation',content=atom('open',subject=Var('answer','any'),object=decode(source.describe('box')['reference'])),
                       id=Var('@situation','any'),mode='occurrence')
            self.assertFalse(positive(source.ask_meaning(query)))
            for text in ('A child did not open a box.','A child might open a box.','Alice says, "A child opened a box."'):
                other=reader(engine,text)
                self.assertFalse(positive(other.converse('Who opened the box?')),text)
            self.assertFalse(engine.w.events)

    def test_historical_source_question_has_no_future_context(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A box was blue. The box is red.',source_id='history')
            revision=engine.seq;text=source.text
            self.assertTrue(positive(source.converse('Was the box blue?',at=0)))
            self.assertFalse(positive(source.converse('Is the box red?',at=0)))
            self.assertTrue(positive(source.converse('Is the box red?')))
            self.assertEqual(engine.seq,revision);self.assertEqual(source.text,text)
            with self.assertRaises(Gap):source.converse('Is the box blue?',at=2)


if __name__=='__main__':unittest.main()
