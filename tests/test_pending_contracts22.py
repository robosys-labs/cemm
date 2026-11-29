"""Native incomplete operands: type evidence, provenance and scope safety.

These tests exercise the native contracts directly, independently of surface
recognition. Retained nominal structure must not become a head fact, a physical
event or a projection with a discarded unresolved dependency.
"""
import unittest

from cemm_grounded import Engine, Form, Gap, Ref, atom
from cemm_grounded.decoding_trace import source_tokens
from cemm_grounded.grounding import conceptual_operand, constraints
from cemm_grounded.model import encode
from cemm_grounded.nominals import is_pending, pending, pending_compatibility
from cemm_grounded.relational import (classify, description_report, kind_evidence,
                                     report, validate_projection)


K=lambda label:Ref(label,'kind')


def supported(engine, meaning):
    answer=engine.ask_meaning(meaning)
    return answer['status'] in {'supported','conflict'} and answer['proof_verified']


class PendingNominalContracts(unittest.TestCase):
    def test_expected_category_and_head_are_requirements_without_evidence(self):
        with Engine() as engine:
            hole=pending(engine.w,'blorpy air',['blorpy','air'],expected='place')
            self.assertTrue(is_pending(hole))
            self.assertTrue(conceptual_operand(engine.w,hole))
            for expected in ('entity','physical','air','place','person'):
                with self.subTest(expected=expected):
                    self.assertIsNone(engine.w.compatibility(hole,expected))
                    self.assertEqual(kind_evidence(engine.w,hole,expected,engine.w.step),(None,()))
            self.assertNotIn(K('air'),engine.w.type_paths(K('blorpy air')))
            self.assertFalse(supported(engine,atom('isa',subject=K('blorpy air'),kind=K('air'))))

    def test_structural_roles_do_not_accept_a_nominal_as_proposition_or_reference(self):
        with Engine() as engine:
            hole=pending(engine.w,'blorpy air',['blorpy','air'])
            for expected in ('meaning','quantity','quantity:length','reference','sort:kind','sort:entity'):
                with self.subTest(expected=expected):
                    self.assertIs(engine.w.compatibility(hole,expected),False)
                    self.assertEqual(kind_evidence(engine.w,hole,expected,engine.w.step),(False,()))
            malformed=atom('unresolved_nominal',**{**dict(hole.roles),'conceptual':False})
            self.assertIs(pending_compatibility(malformed,'entity'),False)
            self.assertIs(report(engine.w,malformed)[0],False)
            self.assertFalse(conceptual_operand(engine.w,malformed))

    def test_nested_native_result_remains_incomplete(self):
        with Engine() as engine:
            hole=pending(engine.w,'blorpy air',['blorpy','air'])
            operand=atom('physical_form',subject=hole,form=Ref('gas','phase'))
            meaning=atom('motion',subject=operand,route=K('space'))
            self.assertTrue(conceptual_operand(engine.w,operand))
            self.assertIs(report(engine.w,operand)[0],None)
            self.assertIs(engine.w.compatibility(operand,'physical'),None)
            self.assertIs(description_report(engine.w,meaning)[0],None)
            self.assertTrue(constraints(engine.w,meaning))
            self.assertEqual(list(validate_projection(engine.w,[(meaning,(),'test')],engine.w.step)),[])

    def test_incomplete_operand_cannot_be_admitted_or_used_by_an_event(self):
        with Engine(chronological=True) as engine:
            person=engine.introduce('Ada','person')
            hole=pending(engine.w,'blorpy door',['blorpy','door'])
            meaning=atom('open',subject=person,object=hole)
            prior=(dict(engine.w.claims),list(engine.w.assertions),list(engine.w.events))
            for occurrence in (False,True):
                with self.subTest(occurrence=occurrence):
                    with self.assertRaisesRegex(Gap,'unresolved_meaning_not_assertable'):
                        engine.w.admit(meaning,'Ada opened a blorpy door.',occurrence=occurrence)
                    self.assertEqual((engine.w.claims,engine.w.assertions,engine.w.events),prior)
            self.assertFalse(supported(engine,meaning))
            self.assertNotIn(K('door'),engine.w.type_paths(K('blorpy door')))

    def test_action_projection_cannot_emit_a_hole_as_its_subject(self):
        with Engine() as engine:
            hole=pending(engine.w,'blorpy device',['blorpy','device'])
            meaning=atom('function',subject=hole,
                         content=atom('open',subject=K('person'),object=K('door')))
            self.assertEqual(list(validate_projection(engine.w,[(meaning,(),'test')],engine.w.step)),[])

    def test_exact_source_offsets_and_unmapped_fallback_stay_distinct(self):
        with Engine() as engine:
            text='  Blorpy  air travels through space.'
            hole=pending(engine.w,'blorpy air',source_tokens(text,{})[:2])
            roles=dict(hole.roles)
            self.assertEqual(roles['surface'],'Blorpy  air')
            self.assertEqual((int(roles['start'].value),int(roles['end'].value)),(2,13))
            meaning=atom('motion',subject=hole,route=K('space'))
            engine.w.keep_fragment(meaning,text,set())
            detail=engine.w.gaps[-1]['detail']
            self.assertEqual(detail['source_span'],{'start':2,'end':13,'text':'Blorpy  air'})
            self.assertEqual(detail['attachment'],encode(hole))
            self.assertEqual(detail['meaning'],encode(meaning))
        with Engine() as engine:
            text='blorpy air travels through space.'
            hole=pending(engine.w,'blorpy air',['blorpy','air'])
            self.assertNotIn('start',dict(hole.roles))
            engine.w.keep_fragment(atom('motion',subject=hole,route=K('space')),text,set())
            self.assertNotIn('source_span',engine.w.gaps[-1]['detail'])
        with Engine() as engine:
            text='Please move blorpy air.'
            hole=pending(engine.w,'blorpy air',source_tokens('blorpy air',{}))
            engine.w.keep_fragment(atom('motion',subject=hole,route=K('space')),text,set())
            # Sliced-source offsets are not offsets in the enclosing source.
            self.assertNotIn('source_span',engine.w.gaps[-1]['detail'])

    def test_existing_label_gap_is_upgraded_to_full_parent_meaning(self):
        with Engine() as engine:
            text='Blorpy air travels through space.'
            engine.w.introduce('blorpy air','blorpy air',text=text)
            self.assertEqual(len(engine.w.gaps),1)
            hole=pending(engine.w,'blorpy air',source_tokens(text,{})[:2])
            meaning=atom('motion',subject=hole,route=K('space'))
            engine.w.keep_fragment(meaning,text,set(engine.w.entities))
            self.assertEqual(len(engine.w.gaps),1)
            detail=engine.w.gaps[0]['detail']
            self.assertEqual(detail['meaning'],encode(meaning))
            self.assertEqual(detail['attachment'],encode(hole))
            self.assertEqual(detail['surface'],'Blorpy air')

    def test_repeated_phrase_has_one_lesson_target_and_two_owned_spans(self):
        with Engine() as engine:
            text='Blorpy air and blorpy air travel through space.'
            words=source_tokens(text,{})
            first=pending(engine.w,'blorpy air',words[:2])
            second=pending(engine.w,'blorpy air',words[3:5])
            meaning=Form('and',(atom('motion',subject=first,route=K('space')),
                                atom('motion',subject=second,route=K('space'))))
            engine.w.keep_fragment(meaning,text,set())
            engine.w.keep_fragment(meaning,text,set())
            gaps=[gap for gap in engine.w.gaps if gap['reason']=='unresolved_nominal_modifier']
            self.assertEqual(len(gaps),1)
            detail=gaps[0]['detail']
            self.assertEqual(detail['attachments'],[encode(first),encode(second)])
            self.assertEqual(detail['source_spans'],[
                {'start':0,'end':10,'text':'Blorpy air'},
                {'start':15,'end':25,'text':'blorpy air'}])
            self.assertEqual(detail['meaning'],encode(meaning))

    def test_explicit_head_evidence_settles_identity_without_synonymy(self):
        with Engine() as engine:
            self.assertTrue(is_pending(pending(engine.w,'blorpy air',['blorpy','air'])))
            evidence=atom('isa',subject=K('blorpy air'),kind=K('air'))
            engine.observe(evidence,text='Blorpy air is air.')
            self.assertIsNone(pending(engine.w,'blorpy air',['blorpy','air']))
            self.assertTrue(supported(engine,evidence))
            self.assertFalse(supported(engine,atom('isa',subject=K('air'),kind=K('blorpy air'))))
            self.assertFalse(supported(engine,atom('isa',subject=K('blorpy air'),kind=K('blorpy'))))


class NativeNominalApplication(unittest.TestCase):
    def test_known_condition_belongs_to_classified_subject(self):
        with Engine() as engine:
            device=K('device');machine=K('machine')
            restriction=atom('state_restriction',subject=device,
                             condition=atom('state',subject=device,dimension='cold',value=True))
            meaning=classify(engine.w,machine,restriction)
            engine.observe(meaning,text='A machine is a cold device.')
            self.assertTrue(supported(engine,atom('isa',subject=machine,kind=device)))
            self.assertTrue(supported(engine,atom('state',subject=machine,dimension='cold',value=True)))
            self.assertFalse(supported(engine,atom('state',subject=device,dimension='cold',value=True)))

    def test_rebinding_changes_only_explicit_condition_subject_roles(self):
        with Engine() as engine:
            device=K('device');machine=K('machine')
            condition=Form('not',(atom('has',subject=device,object=device),))
            restriction=atom('state_restriction',subject=device,condition=condition)
            meaning=classify(engine.w,machine,restriction)
            rebound=meaning.args[1]
            self.assertEqual(rebound,Form('not',(atom('has',subject=machine,object=device),)))
            self.assertEqual(meaning.args[0],atom('isa',subject=machine,kind=device))

    def test_condition_operators_keep_their_scope(self):
        with Engine() as engine:
            device=K('device');machine=K('machine')
            condition=Form('or',(
                atom('state',subject=device,dimension='cold',value=True),
                Form('not',(atom('state',subject=device,dimension='hot',value=True),))))
            restriction=atom('state_restriction',subject=device,condition=condition)
            meaning=classify(engine.w,machine,restriction)
            engine.observe(meaning,text='A machine is a device that is cold or not hot.')
            self.assertTrue(supported(engine,atom('isa',subject=machine,kind=device)))
            self.assertFalse(supported(engine,atom('state',subject=machine,dimension='cold',value=True)))
            self.assertFalse(supported(engine,Form('not',(atom('state',subject=machine,dimension='hot',value=True),))))
            self.assertEqual(meaning.args[1].op,'or')
            self.assertEqual(meaning.args[1].args[1].op,'not')

    def test_pending_bearer_cannot_be_discarded_by_condition_projection(self):
        # A known intersective property could be independently entailed, but
        # this implementation does not certify projection through an unknown
        # nominal base. Keep that dependency instead of producing a free fact.
        with Engine() as engine:
            hole=pending(engine.w,'blorpy device',['blorpy','device'])
            restriction=atom('state_restriction',subject=hole,
                             condition=atom('state',subject=hole,dimension='cold',value=True))
            self.assertIs(report(engine.w,restriction)[0],None)
            with self.assertRaisesRegex(Gap,'classification_descriptor_unresolved') as raised:
                classify(engine.w,K('machine'),restriction)
            self.assertEqual(raised.exception.detail['descriptor'],encode(restriction))
            self.assertFalse(supported(engine,atom('state',subject=K('machine'),dimension='cold',value=True)))

    def test_unlicensed_descriptor_and_mismatched_owner_stay_unapplied(self):
        with Engine() as engine:
            descriptors=(
                atom('restricted',subject=K('device'),content=atom('has',subject=K('device'),object=K('door'))),
                atom('state_restriction',subject=K('device'),condition=atom('state',subject=K('door'),dimension='cold',value=True)))
            for descriptor in descriptors:
                with self.subTest(descriptor=encode(descriptor)):
                    with self.assertRaisesRegex(Gap,'classification_descriptor_unresolved') as raised:
                        classify(engine.w,K('machine'),descriptor)
                    self.assertEqual(raised.exception.detail['descriptor'],encode(descriptor))


if __name__=='__main__':unittest.main()
