"""Speech boundaries, local perspective and learning preserve native scope."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Form,Ref,atom,decode
from cemm_grounded.reading import split_units

PREFIX='There are two children, and their names are Alice and Bob. A box is gray.'

def positive(a):
    return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'

def answer(a):
    b=a.get('native_answer',{}).get('bindings',[])
    return decode(b[0]['answer']) if b and 'answer' in b[0] else None

def scene(e,source):
    r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(PREFIX+' '+source)
    ids={x.label:k for k,x in s['scene_base'].entities.items()}
    return r,s,ids

class UtteranceScope(unittest.TestCase):
    def test_balanced_and_unbalanced_source_boundaries(self):
        for q in ['Alice says to Bob, "You are warm. Open the box."',"Alice says to Bob, 'You are warm. Don't open the box.'",'“You are warm?” said Alice to Bob.']:
            with self.subTest(q=q):
                self.assertEqual(split_units(q+' A child is cold.'),[q,'A child is cold.'])
        self.assertEqual(split_units('Alice says "You are warm. A child is cold.'),['Alice says "You are warm. A child is cold.'])
        self.assertEqual(split_units("The dog's box is gray. A child is cold."),["The dog's box is gray.",'A child is cold.'])

    def test_multi_utterance_same_perspective(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=scene(e,'Alice says to Bob, "Are you warm? Open the box."')
            state=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
            act=atom('open',subject=ids['bob'],object=ids['box'])
            expected=Form('and',(Form('question',(state,)),Form('request',(act,))))
            self.assertEqual(answer(r.converse('What does Alice say?')),expected)
            self.assertFalse(positive(r.ask_meaning(state)));self.assertFalse(positive(r.ask_meaning(act)))
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)

    def test_attribution_and_vocative(self):
        for source in ['"You are," says Alice to Bob, "warm."','"You are warm," says Alice to Bob.','Alice says "Bob, you are warm."']:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=scene(e,source)
                claim=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
                self.assertEqual(answer(r.converse('What does Alice say?')),claim)
                self.assertTrue(positive(r.ask_meaning(atom('say',subject=ids['alice'],recipient=ids['bob'],content=claim))))
                self.assertFalse(positive(r.ask_meaning(claim)))
                receipt=s['units'][-1]['source_activation']['situated_identity']
                a,b=receipt['role_addresses'][0]['span'];self.assertEqual(source[a:b],'Alice')

    def test_consecutive_turns_do_not_share_wrong_speaker(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=scene(e,'Alice says to Bob, "You are warm." Bob says to Alice, "You are cold."')
            self.assertEqual(len(s['units']),4)
            self.assertEqual(answer(r.converse('What does Alice say?')),atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level')))
            self.assertEqual(answer(r.converse('What does Bob say?')),atom('state',subject=ids['alice'],dimension='cold',value=True))
            self.assertFalse(positive(r.converse('Is Alice cold?')));self.assertFalse(positive(r.converse('Is Bob warm?')))

    def test_independent_prefix_and_correction(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=scene(e,'Alice says to Bob, "You are warm. You dax the box."')
            state=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
            a=r.converse('What does Alice say?');self.assertEqual(answer(a),state);self.assertEqual(a['evidence_level'],'partial_agreement')
            self.assertTrue(any(n['surface']=='dax' for n in r.learning_needs()))
            for meaning,correction in [('close',False),('open',True)]:
                r.teach(f'Dax means {meaning}.',correct=correction)
                action=atom(meaning,subject=ids['bob'],object=ids['box'])
                self.assertEqual(answer(r.converse('What does Alice say?')),Form('and',(state,action)))
                self.assertFalse(positive(r.ask_meaning(action)))
            e.withdraw_lesson('dax');self.assertEqual(answer(r.converse('What does Alice say?')),state)
            self.assertFalse(positive(r.ask_meaning(state)))

    def test_no_recipient_guess_or_conflicting_vocative(self):
        for source in ['Alice says "You are warm. Open the box."','Alice says to Bob, "Alice, you are warm."','If Alice says to Bob, "You are warm. Open the box."','Alice says to Bob, "You are warm. A child opens a box.']:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=scene(e,source)
                self.assertFalse(positive(r.converse('What does Alice say?')))
                self.assertFalse(positive(r.converse('Is Bob warm?')))
                self.assertFalse(positive(r.converse('Does a child open a box?')))
                self.assertFalse(e.w.events)
