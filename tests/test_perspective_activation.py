"""Source-owned perspective introduction, dependencies and local evidence."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Ref,Form,atom,decode
from test_utterance_scope import PREFIX,positive,answer

class PerspectiveActivation(unittest.TestCase):
    def read(self,e,source):
        r=ContinuousMeaning(e,situated=True,incremental=True)
        s=r.append(source)
        return r,s,{v.label:k for k,v in s['scene_base'].entities.items()}
    def test_new_explicit_participants_are_opaque_named_instances(self):
        for source,who in [('Alice says to Bob, "You are warm."','bob'),('Alice says, "I am warm."','alice'),(PREFIX+' Alice says to Carol, "You are warm."','carol')]:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=self.read(e,source)
                claim=atom('state',subject=ids[who],dimension='thermal_level',value=Ref('warm','thermal_level'))
                self.assertEqual(answer(r.converse('What does Alice say?')),claim)
                self.assertEqual(r.converse('What does Alice say?')['evidence_level'],'partial_agreement')
                self.assertFalse(positive(r.ask_meaning(claim)))
                self.assertFalse(positive(r.ask_meaning(atom('isa',subject=ids[who],kind=Ref('person','kind')))))
                self.assertFalse(e.w.entities);self.assertFalse(e.w.events)
    def test_names_resume_without_merging_or_type_assertion(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=self.read(e,'Alice says to Bob, "You are warm."')
            t=r.append('Bob says to Alice, "I am cold."')
            self.assertEqual(ids,{v.label:k for k,v in t['scene_base'].entities.items()})
            self.assertEqual(answer(r.converse('What does Bob say?')),atom('state',subject=ids['bob'],dimension='cold',value=True))
            self.assertFalse(positive(r.converse('Is Bob cold?')))
    def test_independent_suffix_after_unknown_utterance(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=self.read(e,PREFIX+' Alice says to Bob, "You dax the box. You are warm."')
            claim=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
            self.assertEqual(answer(r.converse('What does Alice say?')),claim)
            self.assertTrue(any(n['surface']=='dax' for n in r.learning_needs()))
            for m,c in [('close',False),('open',True)]:
                r.teach(f'Dax means {m}.',correct=c)
                action=atom(m,subject=ids['bob'],object=ids['box'])
                self.assertEqual(answer(r.converse('What does Alice say?')),Form('and',(action,claim)))
                self.assertFalse(positive(r.ask_meaning(action)))
            e.withdraw_lesson('dax')
            self.assertEqual(answer(r.converse('What does Alice say?')),claim)
            self.assertFalse(positive(r.ask_meaning(claim)))
    def test_suffix_reference_gap_is_not_resolved_by_recency(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=self.read(e,PREFIX+' Alice says to Bob, "You dax the box. It is warm."')
            self.assertFalse(positive(r.converse('What does Alice say?')))
    def test_reciprocal_turn_generates_unasserted_hypothesis(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=self.read(e,'Alice says to Bob, "You are warm." Bob says, "You are cold."')
            alternatives=s['units'][-1]['source_activation']['situated_identity']['perspective_hypotheses']
            claim=atom('say',subject=ids['bob'],recipient=ids['alice'],content=atom('state',subject=ids['alice'],dimension='cold',value=True))
            self.assertEqual(decode(alternatives[0]['meaning']),claim)
            self.assertEqual(alternatives[0]['source_unit'],0)
            self.assertFalse(alternatives[0]['asserted']);self.assertTrue(alternatives[0]['unknown_alternative'])
            self.assertFalse(positive(r.ask_meaning(claim)))
            self.assertFalse(positive(r.converse('What does Bob say?')))
            self.assertFalse(positive(r.converse('Is Alice cold?')))
    def test_no_hypothesis_from_unrelated_speaker_or_missing_turn(self):
        for source in ['Alice says to Bob, "You are warm." Carol says, "You are cold."','Alice says to Bob, "You are warm." A box is gray. Bob says, "You are cold."','If Alice says to Bob, "You are warm."']:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=self.read(e,source)
                self.assertFalse(s['units'][-1].get('source_activation',{}).get('situated_identity',{}).get('perspective_hypotheses'))
                self.assertFalse(positive(r.converse('Is Bob warm?')))
                self.assertFalse(positive(r.converse('Is Alice cold?')))
                if source.startswith('If'):self.assertFalse(ids)
