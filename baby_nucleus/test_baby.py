import unittest

from .model import Goal, Unparsed
from .nucleus import Nucleus


class EnglishEpisodeTests(unittest.TestCase):
    def test_definition_keeps_both_subject_readings_and_the_original_route(self):
        baby = Nucleus()
        event, = baby.read('A tavor mirps through blen.')
        original = baby.interpretations(event)
        self.assertEqual([r.open_terms for r in original], [('mirp',), ('mirp',)])
        self.assertEqual({r.frame.get('subject').readings for r in original}, {('entity',), ('kind',)})
        self.assertTrue(all(r.frame.get('route').label == 'blen' for r in original))

        gloss, = baby.read('Mirps means travels.')
        learned = baby.interpretations(event)
        self.assertEqual([r.frame.predicate for r in learned], ['motion', 'motion'])
        self.assertEqual([r.frame.roles for r in learned], [r.frame.roles for r in original])
        self.assertTrue(all(r.evidence == (event, gloss) and not r.open_terms for r in learned))
        self.assertEqual(baby.interpretations(event, at=event), original)
        next_event, = baby.read('Nia mirps to Sol.')
        answer = baby.ask('Where does Nia travel?')
        self.assertEqual((answer.status, answer.values), ('supported', ('sol',)))
        self.assertEqual(set(answer.evidence), {next_event, gloss})
        baby.withdraw(gloss)
        self.assertEqual(baby.interpretations(event), original)

    def test_naming_and_a_role_question_retain_the_source_episode(self):
        baby = Nucleus()
        motion, naming = baby.read('Heat travels through space. This process is called radiation.')
        reading, = baby.meaning('radiation')
        self.assertEqual((reading.frame.predicate, reading.frame.get('route').label), ('motion', 'space'))
        answer = baby.ask('What is radiation?')
        self.assertEqual((answer.values, set(answer.evidence)), (('motion',), {motion, naming}))
        self.assertEqual(baby.ask('Through what does Heat travel?').values, ('space',))
        self.assertEqual(baby.ask('Where does Heat travel?').status, 'open')
        baby.withdraw(motion)
        self.assertEqual(baby.ask('What is radiation?').status, 'open')

    def test_two_speakers_keep_ownership_and_pronouns_in_their_own_dialogue(self):
        baby = Nucleus()
        alex = dict(source='support', speaker='Alex', addressee='Jo')
        robin = dict(source='support', speaker='Robin', addressee='Jo')
        reply = dict(source='support', speaker='Jo', addressee='Alex')
        report, = baby.read('My printer is offline.', **alex)
        other, = baby.read('My printer is offline.', **robin)
        self.assertEqual(baby.ask('Is your printer offline?', **reply).evidence, (report,))
        self.assertEqual(baby.ask('Do you own your printer?', **reply).evidence, (report,))
        change, = baby.read('It is online.', **reply)
        self.assertEqual(set(baby.ask('Is my printer online?', **alex).evidence), {report, change})
        self.assertEqual(baby.ask('Is my printer offline?', **robin).evidence, (other,))
        self.assertEqual(baby.ask('Is my printer online?', **robin).status, 'open')
        need, = baby.read('I need help.', **alex)
        self.assertEqual(baby.ask('Do you need help?', **reply).evidence, (need,))

    def test_possible_conditional_and_queried_actions_do_not_assert_an_occurrence(self):
        baby = Nucleus()
        possible, = baby.read('Nia might help Sol.')
        roles = (('subject', 'nia'), ('object', 'sol'))
        self.assertEqual(baby.answer(Goal('help', roles, scope='possible')).evidence, (possible,))
        conditional = 'If Nia helps Sol, Ava helps Nia.'
        baby.read(conditional)
        self.assertEqual(baby.journal[-1].pieces, (Unparsed(conditional),))
        baby.read('Does Nia help Sol?')
        self.assertEqual(baby.ask('Does Nia help Sol?').status, 'open')
        denied, = baby.read('Nia does not help Sol.')
        self.assertEqual(baby.ask('Does Nia help Sol?').status, 'refuted')
        self.assertEqual(baby.answer(Goal('help', roles, scope='negated')).evidence, (denied,))
        self.assertEqual(baby.ask('Does Ava help Nia?').status, 'open')
        baby.read('Hello there.')
        self.assertIsInstance(baby.journal[-1].pieces[0], Unparsed)

    def test_manual_advice_applies_only_to_a_device_of_the_right_kind_and_state(self):
        baby = Nucleus()
        alex = dict(source='ticket', speaker='Alex', addressee='Jo')
        robin = dict(source='ticket', speaker='Robin', addressee='Jo')
        report, = baby.read('My modem is offline.', **alex)
        baby.read('My modem is online.', **robin)
        question = 'What should I do about my modem?'
        self.assertEqual(baby.ask(question, **alex).status, 'open')
        manual, = baby.read('If a modem is offline, reboot it.', source='manual')
        answer = baby.ask(question, **alex)
        self.assertEqual((answer.status, answer.values), ('suggested', ('reboot',)))
        self.assertEqual(set(answer.evidence), {report, manual})
        self.assertEqual(baby.ask(question, **robin).status, 'open')
        self.assertEqual(baby.ask('Do I reboot my modem?', **alex).status, 'open')
        baby.read('My printer is offline.', **alex)
        self.assertEqual(baby.ask('What should I do about my printer?', **alex).status, 'open')
        for qualified in ('If a modem is not offline, reboot it.',
                          'If a modem is offline, reboot it after dinner.'):
            baby.read(qualified, source='manual')
            self.assertEqual(baby.journal[-1].pieces, (Unparsed(qualified),))
        baby.withdraw(manual)
        self.assertEqual(baby.ask(question, **alex).status, 'open')

    def test_an_explicit_clarification_changes_only_its_original_referent(self):
        baby = Nucleus()
        event, = baby.read("A tavor mirps through blen.")
        gloss, = baby.read("Mirps means travels.")
        choice, = baby.read("I meant tavor as a kind.")
        reading, = baby.interpretations(event)
        self.assertEqual(reading.frame.get("subject").readings, ("kind",))
        self.assertEqual(set(reading.evidence), {event,gloss,choice})
        later, = baby.read("A tavor mirps through space.")
        self.assertEqual(len(baby.interpretations(later)), 2)
        baby.withdraw(choice)
        self.assertEqual(len(baby.interpretations(event)), 2)

    def test_a_manual_can_ground_an_earlier_unknown_device_state(self):
        baby = Nucleus()
        report, = baby.read("My blen is falmic.",speaker="Alex")
        goal = Goal("advice",(("subject","alex/blen"),))
        learned = baby.seek(goal,lambda word:{"book":"If a blen is falmic, trove it."} if word=="blen" else {})
        self.assertEqual(learned.sought, ("blen",))
        self.assertEqual(learned.answer.values, ("trove",))
        self.assertEqual(set(learned.answer.evidence), {report,*learned.admitted})
        baby.withdraw(learned.admitted[0])
        self.assertEqual(baby.answer(goal).status, "open")
        self.assertIn("falmic", baby.interpretations(report)[-1].open_terms)
