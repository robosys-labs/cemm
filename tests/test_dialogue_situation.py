"""Native attribution and force remain attached to exact discourse entities."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Atom,Form,atom,decode,Var,Ref
from cemm_grounded.meaning_graph import mention_refs

PREFIX='There are two children, and their names are Alice and Bob. A box is gray.'

def read(e,source):
    r=ContinuousMeaning(e,situated=True,incremental=True)
    s=r.append(PREFIX+' '+source)
    refs={x.label:k for k,x in s['scene_base'].entities.items()}
    return r,s,refs

def supported(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'

def content(answer):
    if not supported(answer):return None
    return decode(answer['native_answer']['bindings'][0]['answer'])

class DialogueSituation(unittest.TestCase):
    def test_exact_address_and_quote_perspective(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=read(e,'Alice says to Bob, "You are warm."')
            claim=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
            report=atom('say',subject=ids['alice'],recipient=ids['bob'],content=claim)
            self.assertEqual(content(r.converse('What does Alice say?')),claim)
            self.assertTrue(supported(r.ask_meaning(report)))
            self.assertFalse(supported(r.ask_meaning(atom('say',subject=ids['bob'],recipient=ids['alice'],content=claim))))
            self.assertFalse(supported(r.converse('Is Bob warm?')))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_first_person_and_request_force(self):
        for source,actor,scope in [('Alice says "I open the box."','alice',None),
            ('Alice says to Bob, "Open the box."','bob','request'),
            ('Alice says to Bob, "Don\'t open the box."','bob','negative_request')]:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=read(e,source);action=atom('open',subject=ids[actor],object=ids['box'])
                expected=Form('request',(Form('not',(action,)),)) if scope=='negative_request' else Form('request',(action,)) if scope else action
                self.assertEqual(content(r.converse('What does Alice say?')),expected)
                self.assertFalse(supported(r.ask_meaning(action)))
                self.assertFalse(supported(r.ask_meaning(Form('not',(action,)))))
                self.assertFalse(e.w.events)

    def test_permission_and_report_are_different_native_meanings(self):
        for source,reported in [('Bob is allowed to open the box.',False),
            ('Alice says that Bob is allowed to open the box.',True),
            ('Alice says to Bob, "You are allowed to open the box."',True)]:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=read(e,source);action=atom('open',subject=ids['bob'],object=ids['box'])
                permission=Form('permitted',(action,))
                self.assertEqual(supported(r.converse('Is Bob allowed to open the box?')),not reported)
                if reported:self.assertEqual(content(r.converse('What does Alice say?')),permission)
                self.assertFalse(supported(r.ask_meaning(action)))

    def test_interrogative_and_past_do_not_leak(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=read(e,'Alice said to Bob, "Are you warm?"');claim=atom('state',subject=ids['bob'],dimension='thermal_level',value=Ref('warm','thermal_level'))
            report=atom('say',subject=ids['alice'],recipient=ids['bob'],content=Form('question',(claim,)))
            self.assertTrue(supported(r.ask_meaning(Form('past',(report,)))))
            self.assertEqual(content(r.converse('What did Alice say?')),Form('question',(claim,)))
            self.assertFalse(supported(r.ask_meaning(report)))
            self.assertFalse(supported(r.converse('Is Bob warm?')))

    def test_no_unowned_or_ambiguous_addressee(self):
        for source in ['Alice says "You are warm."','Alice says to the child, "You are warm."',
                       'If Alice says to Bob, "You are warm."']:
            with self.subTest(source=source),Engine(diagnostics=False) as e:
                r,s,ids=read(e,source)
                self.assertFalse(supported(r.converse('What does Alice say?')))
                self.assertFalse(supported(r.converse('Is Bob warm?')))
                self.assertFalse(e.w.entities)

    def test_dialogue_learning_correction_and_withdrawal(self):
        with Engine(diagnostics=False) as e:
            r,s,ids=read(e,'Alice says to Bob, "You dax the box."')
            self.assertTrue(any(n['surface']=='dax' for n in r.learning_needs()))
            self.assertFalse(supported(r.converse('What does Alice say?')))
            for meaning,correction in [('close',False),('open',True)]:
                r.teach(f'Dax means {meaning}.',correct=correction)
                action=atom(meaning,subject=ids['bob'],object=ids['box'])
                self.assertEqual(content(r.converse('What does Alice say?')),action)
                self.assertFalse(supported(r.ask_meaning(action)))
            e.withdraw_lesson('dax')
            self.assertFalse(supported(r.converse('What does Alice say?')))
            self.assertTrue(any(n['surface']=='dax' for n in r.learning_needs()))
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)
