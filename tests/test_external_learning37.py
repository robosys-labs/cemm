"""Autonomous evidence selection; independent native proof and lifecycle checks."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, atom, Gap

K=lambda s:Ref(s,'kind')
def isa(e,s,p):return e.ask_meaning(atom('isa',subject=K(s),kind=K(p)))
def verified(e,s,p):
    a=isa(e,s,p);return a['status']=='supported' and e.verify(a)
def docs(*texts):return [{'id':f'doc:{i}','text':t} for i,t in enumerate(texts)]
def customer(e,text):e.read(text,speaker='customer',addressee='helper')

class ExternalLearning(unittest.TestCase):
    def test_select_and_reuse_from_mixed_corpus(self):
        with Engine(chronological=True) as e:
            customer(e,'I received a zindle.');original=dict(e.w.events[0].meaning.roles)['object']
            source=docs('A workstation is a computer. A zindle is a password. A user receives a message.')
            self.assertFalse(verified(e,'zindle','password'))
            r=e.acquire_from(source)
            self.assertEqual(len(r['committed']),1);self.assertFalse(r['open_questions'])
            a=isa(e,'zindle','password');self.assertTrue(e.verify(a));self.assertEqual(a['status'],'supported')
            self.assertEqual(next(iter(a['external_evidence'].values()))['unit'],2)
            self.assertFalse(verified(e,'workstation','computer'))
            customer(e,'It is invalid.')
            a=e.ask_meaning(atom('state',subject=original,dimension='valid',value=False))
            self.assertTrue(e.verify(a));self.assertEqual(a['status'],'supported');self.assertEqual(len(e.w.events),1)
            seq=e.seq;self.assertFalse(e.acquire_from(source)['committed']);self.assertEqual(seq,e.seq)

    def test_chain_replay_and_dependency_withdrawal(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'episode.db'
            with Engine(path,chronological=True) as e:
                customer(e,'I received a zindle.')
                r=e.acquire_from(docs('A zindle is a glorp. A glorp is a password.'))
                self.assertEqual([x['parent'] for x in r['committed']],['password','glorp'])
                self.assertTrue(verified(e,'zindle','password'))
                a=isa(e,'zindle','password');self.assertEqual(len(a['external_evidence']),2)
            with Engine(path) as e:
                self.assertTrue(verified(e,'zindle','password'));self.assertEqual(e.assess_turn()['status'],'no_detected_gap')
                e.withdraw(2);self.assertFalse(verified(e,'zindle','password'));self.assertEqual(e.assess_turn()['status'],'needs_clarification')

    def test_partial_definition_does_not_assert_unparsed_remainder(self):
        with Engine(chronological=True) as e:
            customer(e,'I opened a mailbox.')
            r=e.acquire_from(docs('A mailbox is a folder that you can use to organise your email messages.'))
            self.assertEqual(len(r['committed']),1);self.assertTrue(r['committed'][0]['projected'])
            self.assertTrue(verified(e,'mailbox','folder'));self.assertEqual(len(e.w.events),1)
            source=e.grounding_report()['sources'][-1]
            self.assertEqual(source['status'],'partial');self.assertTrue(source['projection_only'])
            self.assertEqual(e.assess_turn()['status'],'no_detected_gap')

    def test_competing_and_negative_sources_abstain(self):
        for text in ['A zindle is a password. A zindle is a person.', 'A zindle is a password. A zindle is not a password.']:
            with self.subTest(text=text),Engine(chronological=True) as e:
                customer(e,'I received a zindle.');seq=e.seq
                r=e.acquire_from(docs(text));self.assertFalse(r['committed']);self.assertEqual(e.seq,seq)
                self.assertEqual(r['attempts'][-1]['result'],'competing_source_meanings');self.assertTrue(r['open_questions'])

    def test_scoped_or_unrelated_source_is_not_a_fact(self):
        with Engine(chronological=True) as e:
            customer(e,'I received a zindle.');seq=e.seq
            r=e.acquire_from(docs('If a zindle is a password, a user receives a message.','A zindle is a password or a message.','A workstation is a computer.'))
            self.assertFalse(r['committed']);self.assertEqual(e.seq,seq);self.assertTrue(r['open_questions'])

    def test_budget_and_cycles_never_commit_partial_chain(self):
        for text,budget in [('A zindle is a glorp. A glorp is a password.',1),('A zindle is a glorp. A glorp is a zindle.',20),('A zindle is a password. A zindle is a person.',1)]:
            with self.subTest(text=text,budget=budget),Engine(chronological=True) as e:
                customer(e,'I received a zindle.');seq=e.seq
                r=e.acquire_from(docs(text),max_candidates=budget);self.assertFalse(r['committed']);self.assertEqual(e.seq,seq)
                self.assertTrue(r['open_questions'])

    def test_documentation_cannot_answer_customer_observation(self):
        with Engine(chronological=True) as e:
            customer(e,'My printer is offline.');customer(e,'I restarted it.');seq=e.seq
            r=e.acquire_from(docs('The printer is online.'));self.assertFalse(r['committed']);self.assertEqual(e.seq,seq)
            self.assertEqual(e.assess_turn()['status'],'needs_observation')

    def test_invalid_corpus_is_atomic(self):
        with Engine(chronological=True) as e:
            customer(e,'I received a zindle.');seq=e.seq
            with self.assertRaises(Gap):e.acquire_from(docs('A zindle is a password.')+[{'id':'doc:0','text':'Other.'}])
            self.assertEqual(e.seq,seq)

if __name__=='__main__':unittest.main()
