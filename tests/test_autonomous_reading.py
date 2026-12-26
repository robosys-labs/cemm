from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cemm_sapiens import Sapiens


class AutonomousReadingTests(unittest.TestCase):
    def test_competing_situations_survive_into_native_kernel(self):
        child=Sapiens().read('The old man saw the boy running.',source='story')
        rows=child.current.k.interpretations
        self.assertEqual(len(rows),2)
        self.assertAlmostEqual(sum(x.probability for x in rows.values()),1.)
        self.assertEqual({c.op for c in child.current.claims},{'see','run'})
        self.assertTrue(all(c.interpretation in rows for c in child.current.claims))

    def test_repetition_alone_does_not_promote_a_meaning(self):
        child=Sapiens()
        text='Mia daxed the coin to Leo. Leo owned the coin.'
        child.read(text,source='same-book')
        child.read(text,source='same-book')
        self.assertEqual(child.language.lemma('daxed'),'daxe')
        self.assertNotIn('daxed',child.language.operator_posteriors)

    def test_repeated_reading_consolidates_structure_not_lexical_guess(self):
        child=Sapiens()
        text='The teacher heard the bell and quickly found the child daxing by the gate.'
        before={p.signature:p.confidence for p in child.language.statements(text)}
        wanted=next(k for k in before if any(row[0]=='find' for row in k))
        for _ in range(20):child.read(text,source='same-book')
        after={p.signature:p.confidence for p in child.language.statements(text)}
        self.assertLess(before[wanted],.5)
        self.assertGreater(after[wanted],.5)
        self.assertEqual(child.language.lemma('daxing'),'daxing')

    def test_event_anaphora_is_a_first_class_cause(self):
        child=Sapiens().read(
            'The pig answered no. This made the wolf angry. He broke the door.',source='story')
        cause=child.decide('What made the wolf angry?')
        self.assertEqual((cause.status,cause.value),('supported','pig answered no'))
        self.assertEqual(child.decide('Who broke the door?').value,'wolf')

    def test_passive_and_partitive_roles_transfer(self):
        child=Sapiens().read(
            "A fox was caught in the loops of a farmer's net. "
            'A bird flew to one of the ropes that held it. The bird pecked it.',source='story')
        caught=child.decide('What caught the fox?')
        self.assertEqual(caught.status,'unresolved')
        self.assertIn('unknown actor of catch',caught.missing)
        fox,=child.current.resolve('fox',False)
        self.assertIn('loops',child.current.display(child.current.state('location',fox)[0].value))
        self.assertIn('rope',child.decide('What did the bird peck?').value)

    def test_quote_attribution_links_speaker_and_addressee(self):
        child=Sapiens().read(
            'The teacher watched the child. "Please help me!" begged the child.',source='story')
        self.assertEqual(child.decide('Who begged the teacher?').alternatives,('child',))

    def test_parenthetic_relative_preserves_partitive_identity(self):
        child=Sapiens().read(
            'A teacher watched some pupils. At noon one of them, who was bolder '
            'than the rest, opened the gate.',source='story')
        self.assertEqual(child.decide('Who opened the gate?').value,'one of pupils')

    def test_reported_imperative_becomes_request_content(self):
        child=Sapiens().read(
            'A teacher watched some pupils. At noon one of them, who was bolder '
            'than the rest, opened the gate and said, "Friends, wait, I beg you!"',
            source='story')
        answer=child.decide('What did the pupil ask the friends to do?')
        self.assertEqual((answer.status,answer.value),('supported','wait'))

    def test_obligation_does_not_turn_observed_action_into_attempt(self):
        child=Sapiens().read(
            'The hikers had to carry ropes with as much care as they could.',source='story')
        self.assertEqual(child.decide('What did the hikers carry?').value,'ropes')
        carried=[c for c in child.current.claims if c.op=='carry']
        self.assertEqual([c.phase for c in carried],['actual'])

    def test_parallel_copulas_share_their_subject(self):
        child=Sapiens().read(
            'The game was fun. What is fun to the children is work to the parents.',
            source='story')
        self.assertEqual(child.decide('Was the game fun to the children?').value,True)

    def test_nested_perception_keeps_three_event_owners(self):
        child=Sapiens()
        text='A Coach about to leave on a trip saw Mira sit at the bench waving.'
        for _ in range(5):child.read(text,source='story')
        self.assertEqual(child.decide('Who was about to leave on a trip?').value,'Coach')
        self.assertEqual(child.decide('Where did Mira sit?').value,'bench')
        events={(c.op,child.current.display(dict(c.roles).get('actor')))
                for c in child.current.claims if c.confidence>.5}
        self.assertTrue({('see','Coach'),('sit','Mira'),('wave','Mira')}<=events)

    def test_dialogue_perspective_and_adjacency_pair(self):
        child=Sapiens().read(
            'Ada asked Ben: "Why are you late?" Ben replied: "I am ready. '
            'It is Ada for whom I am waiting."',source='story')
        self.assertEqual(child.decide('Who asked Ben a question?').value,'Ada')
        self.assertEqual(child.decide('Who replied to Ada?').value,'Ben')
        self.assertEqual(child.decide('Who was Ben waiting for?').value,'Ada')

    def test_cross_situational_consequence_learning(self):
        child=Sapiens()
        child.read('Ada owned the marble. Ada gave the marble to Ben. Ben owned the marble.',source='known-1')
        child.read('Tia owned the toy. Tia gave the toy to Sol. Sol owned the toy.',source='known-2')
        child.read('Mia daxed the coin to Leo. Leo owned the coin.',source='novel-1')
        self.assertEqual(child.language.lemma('daxed'),'daxe')
        child.read('Nora daxed the book to Ivo. Ivo owned the book.',source='novel-2')
        self.assertEqual(child.language.lemma('daxed'),'give')
        self.assertGreater(child.language.operator_meanings('daxed')[0][1],.8)
        self.assertEqual(child.decide('Who did Mia give the coin to?').value,'Leo')
        child.retract('novel-2')
        self.assertEqual(child.language.lemma('daxed'),'daxe')

    def test_novel_consequence_executes_without_known_word_alias(self):
        child=Sapiens()
        child.read('Mia glorped the coin to Leo. Leo owned the coin.',source='novel-1')
        child.read('Nora glorped the book to Ivo. Ivo owned the book.',source='novel-2')
        self.assertEqual(child.language.lemma('glorped'),'glorpe')
        effects,confidence,sources=child.language.effects('glorped')
        self.assertIn(('owner','item','to'),effects)
        self.assertGreaterEqual(confidence,2/3)
        self.assertEqual(set(sources),{'novel-1','novel-2'})
        child.read('Ada glorped the toy to Ben.',source='novel-3')
        toy,=child.current.resolve('toy',False)
        owner=child.current.state('owner',toy)
        self.assertEqual(child.current.display(owner[0].value),'Ben')
        # The model's own inferred consequence must not become new evidence.
        self.assertEqual(set(child.language.effects('glorped')[2]),{'novel-1','novel-2'})

    def test_autonomous_memory_survives_checkpoint(self):
        child=Sapiens()
        child.read('Mia glorped the coin to Leo. Leo owned the coin.',source='novel-1')
        child.read('Nora glorped the book to Ivo. Ivo owned the book.',source='novel-2')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'practice.json'
            child.save(path)
            restored=Sapiens.load(path)
        self.assertEqual(restored.language.effects('glorped'),child.language.effects('glorped'))
        self.assertEqual(restored.language.exposures,child.language.exposures)

    def test_repeated_prose_induces_productive_retractable_construction(self):
        child=Sapiens()
        sentence='Nia carried the basket to Leo.'
        child.read(sentence,source='picture-book')
        self.assertFalse(child.language.active_construction_keys)
        child.read(sentence,source='picture-book')
        self.assertTrue(child.language.active_construction_keys)
        learned=child.language._learned_statements(
            'Mia carried the parcel to Ben.')
        self.assertTrue(learned)
        self.assertEqual(learned[0][0][0],dict(
            op='carry',actor='mia',item='parcel',relation='to',to='ben'))
        with TemporaryDirectory() as folder:
            path=Path(folder)/'practice.json'
            child.save(path)
            restored=Sapiens.load(path)
        self.assertEqual(restored.language._learned_statements(
            'Mia carried the parcel to Ben.')[0][0],learned[0][0])
        restored.retract('picture-book')
        self.assertFalse(restored.language.active_construction_keys)
        self.assertFalse(restored.language._learned_statements(
            'Mia carried the parcel to Ben.'))


if __name__=='__main__':unittest.main()
