from unittest import TestCase
from cemm_sapiens import Sapiens, QueryPlan


class CompositionRegression(TestCase):
    def proof(self, m, q, expected):
        result = m.decide(q)
        self.assertEqual(result.value, expected, q)
        self.assertTrue(m.verify(q,result), q)

    def test_compose_inventory(self):
        m = Sapiens().read('Ada had six coins. Ben had two coins. Ada gave two to Ben.')
        self.proof(m, 'How many coins did Ada have at first?', 6)
        self.proof(m, 'How many coins do Ben and Ada have altogether?', 8)
        self.proof(m, 'How many more coins does Ben have than Ada?', 0)
        self.proof(m, 'Does Ada have four coins?', True)
        self.proof(m, 'How many coins does Ben have?', 4)
        self.assertIsNone(m.decide('Who has more coins?').value)
        m.withdraw(3)
        self.proof(m, 'Who has more coins?', 'Ada')

    def test_units_are_not_exchangeable(self):
        m = Sapiens().read('Ada had six coins. Ben had two apples.')
        self.assertIsNone(m.decide('How many coins do Ben and Ada have altogether?').value)
        self.assertIsNone(m.decide('Who has more apples?').value)

    def test_score_without_prior_inventory(self):
        m = Sapiens().read('Sally scored three points. Sally scored two points. Joe scored nine points.')
        self.proof(m,'Who has more points?','Joe')
        self.proof(m,'How many more points did Joe score than Sally?',4)
        self.proof(m,'How many points did Sally score?',5)

    def test_filtered_count(self):
        m = Sapiens().read('Sally won a cup. Sally won a game.')
        self.proof(m,'How many times did Sally win a cup?',1)
        self.assertIsNone(m.ask('How many times did Sally win the trophy?').value)
        self.proof(m,'How many times did Sally win?',2)

    def test_punctuation_only_records_are_durable(self):
        m = Sapiens().read('... Ada went to the park. .')
        self.assertEqual(m.revision, 3)
        self.assertEqual(len(m.current.claims),1)
        self.proof(m,'Where is Ada?','park')

    def test_typed_temporal_holes(self):
        m = Sapiens().read('Ada moved to Paris. She moved to Jos.')
        self.proof(m,'Where was Ada first?','Paris')
        self.proof(m,'Where did Ada move last?','Jos')
        self.assertEqual(m.ask('Where is Ada?').value,'jos')

    def test_intention_is_only_intention(self):
        m = Sapiens().read('Mia wanted to paint a boat.')
        self.proof(m,'What did Mia want to paint?','boat')
        self.assertIsNone(m.ask('What did Mia paint?').value)

    def test_relative_object_subject(self):
        m = Sapiens().read('Obi gave the ball to Pat. Pat moved to Jos.')
        self.proof(m,'Where did the person who received the ball move?', 'Jos')
        self.proof(m,'Who gave Pat the ball?', 'Obi')
        self.proof(m,'What did Obi give Pat?', 'ball')
        m.withdraw(1)
        self.assertIsNone(m.ask('Where did the person who received the ball move?').value)

    def test_equations_do_not_conjure_variables(self):
        m = Sapiens().read('Ada had two apples.')
        x = ('quantity','?a','apple','?base','apple')
        y = ('compute','plus','?base','?absent','?out')
        self.assertFalse(m.nucleus.solve(QueryPlan(('?out',),(x,y))))
        z = ('compute','plus','?base',4,'?out')
        self.assertEqual(m.nucleus.solve(QueryPlan(('?out',),(z,x)))[0].value, 6)

    def test_retract_single_causal_edge(self):
        m=Sapiens().read('Mia opened the door because she wanted to leave.')
        self.assertEqual(len(m.nucleus.causes),1)
        m.withdraw(1)
        self.assertFalse(m.nucleus.causes)
