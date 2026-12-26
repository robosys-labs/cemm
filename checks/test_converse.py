import unittest
from cemm_sapiens.joint import invert

class Atoms(unittest.TestCase):
    def test_reverse_is_occurrence_scoped(self):
        def probe(rows,who='r'):
            return invert(rows,{'p':'X','r':'Y','s':'Z'},'arc','n','v','p',who,'s','a')
        self.assertEqual(probe([('arc','X','Y','a')]),{'n':'p','v':'r','origin':'s'})
        self.assertIsNone(probe([('arc','X','Y','b')]))
        self.assertIsNone(probe([('arc','Y','X','a')]))
        self.assertIsNone(probe([('arc','X','Y','a')],'p'))
        self.assertIsNone(probe([]))

from cemm_sapiens import Sapiens

class Projection(unittest.TestCase):
    def test_independent_questions(self):
        s=Sapiens().read('Ada handed Bea a book at the shop. Bea gave Max the book at home.')
        for q,want in [('Where did Bea receive the book?','shop'),
                       ('Who did Bea get the book from?','Ada'),
                       ('What did Max get from Bea?','book')]:
            d=s.decide(q)
            self.assertEqual(d.value,want)
            self.assertTrue(s.verify(q,d))
        self.assertIsNone(s.decide('What did Max get from Ada?').value)
        self.assertIsNone(s.decide('What did Max buy from Bea?').value)
    def test_sell_buy_converse_is_not_a_gift(self):
        # The recipient converse has two declared pairs: gift verbs
        # converse with receipt verbs, and the sale pair converses
        # only with each other.  Buying from a mere giver, and
        # receiving from a sale, must stay unanswered.
        s=Sapiens().read('Henry sold the jars to Bea.')
        d=s.decide('Who bought the jars?')
        self.assertEqual(d.value,'Bea')
        self.assertTrue(s.verify('Who bought the jars?',d))
        self.assertEqual(s.decide('Who sold the jars?').value,'Henry')
        g=Sapiens().read('Ada handed Bea a book.')
        self.assertIsNone(g.decide('What did Bea buy from Ada?').value)
    def test_nonfacts(self):
        for t in ('Ada did not give Bea a book.', 'Ada might give Bea a book.',
                  'Ada sent Bea a book.', 'Ada wanted to give Bea a book.'):
            self.assertIsNone(Sapiens().read(t).decide('What did Bea receive?').value,t)
    def test_argument_vs_relation(self):
        s=Sapiens().read('Tom walked under the tree.')
        for q,want in [('What did Tom walk under?','tree'),('Where did Tom walk?','under tree')]:
            d=s.decide(q)
            self.assertEqual(d.value,want)
            self.assertTrue(s.verify(q,d))
        self.assertIsNone(s.decide('What did Tom walk behind?').value)
