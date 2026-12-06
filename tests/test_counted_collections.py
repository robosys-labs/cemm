import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Number, Ref, atom


class CountedCollections(unittest.TestCase):
    def answer(self, engine, question, number, **kwargs):
        answer = engine.ask(question, **kwargs)
        self.assertTrue(engine.verify(answer), answer)
        self.assertEqual(answer['bindings'], [
            {'count': {'type': 'Number', 'value': {'fraction': str(number)}, 'unit': ''}}])
        return answer

    def test_balances_keep_the_item_and_owner_through_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'episode.db'
            with Engine(db, chronological=True) as e:
                e.read('Ben has 8 shells. Ana has 1 shell. Ben has 2 buttons. Ben gives Ana 3 shells.')
                self.answer(e, 'How many shells does Ben have?', 8, at=3)
                self.answer(e, 'How many shells does Ana have?', 4)
                self.answer(e, 'How many buttons does Ben have?', 2)
            with Engine(db) as e:
                self.answer(e, 'How many shells does Ben have?', 5)
                e.withdraw(4)
                self.answer(e, 'How many shells does Ana have?', 1)

    def test_equal_portion_and_remaining_balance(self):
        with Engine(chronological=True) as e:
            e.read('Maya has 12 apples, gives away 4, then divides the rest equally among 2 friends.')
            self.answer(e, 'How many apples does each friend get?', 4)
            self.answer(e, 'How many apples does Maya have left?', 0)
        with Engine(chronological=True) as e:
            e.read('Maya has 20 apples. Maya shares 6 apples evenly among 3 friends.')
            self.answer(e, 'How many apples does Maya have?', 14)
            self.answer(e, 'How many apples did each friend receive?', 2)

    def test_missing_and_contradictory_quantities(self):
        with Engine(chronological=True) as e:
            e.read('Ben has 6 shells. Ben gives 3 shells to Jo.')
            self.answer(e, 'How many shells does Ben have?', 3)
            self.assertFalse(e.ask('How many shells does Jo have?').get('bindings'))
        for count, divisor, reason in [(5,2,'unequal_whole_item_shares'),(5,0,'empty_recipient_group')]:
            with self.subTest(divisor=divisor), Engine(chronological=True) as e:
                e.read(f'Ana has {count} shells. Ana shares the rest equally among {divisor} friends.')
                self.assertTrue(any(reason in g['reason'] for g in e.w.gaps))
                self.assertFalse(e.ask('How many shells does each friend get?').get('bindings'))
        with Engine(chronological=True) as e:
            e.read('Ana has 2 shells. Ben has 0 shells. Ana gives Ben 5 shells.')
            for name in ['Ana','Ben']:
                self.assertFalse(e.ask(f'How many shells does {name} have?').get('bindings'))

    def test_compared_balances_follow_changes_and_need_both_observations(self):
        with Engine(chronological=True) as e:
            e.read('Nora has 9 cards. Eli has 4 cards. Nora gives Eli 1 card.')
            self.answer(e, 'How many more cards does Nora have than Eli?', 3)
            self.answer(e, 'How many cards do Nora and Eli have together?', 13)
            e.read('Eli gives some cards to Sam.')
            self.assertFalse(e.ask('How many cards does Eli have?').get('bindings'))
            self.assertFalse(e.ask('How many more cards does Nora have than Eli?').get('bindings'))

    def test_unknown_referent_and_conditional(self):
        with Engine(chronological=True) as e:
            e.read('Ben has 4 shells and 6 pens. Ben shares the rest equally among 2 friends.')
            self.assertIn('counted_collection_unresolved', [g['reason'] for g in e.w.gaps])
            self.assertFalse(e.w.events)
        with Engine(chronological=True) as e:
            e.read('Ben has 2 shells. If Ben gets 3 shells, Ben is happy.')
            self.assertFalse(e.w.events)
            self.assertNotIn('5', str(e.ask('How many shells does Ben have?').get('bindings')))

    def test_native_transfer_without_an_english_sentence(self):
        with Engine(chronological=True) as e:
            src = e.introduce('A', 'person')
            dst = e.introduce('B', 'person')
            item = Ref('disks','kind')
            for owner, quantity in [(src, 9), (dst, 4)]:
                e.observe(atom('count',subject=owner,object=item,count=Number(quantity)))
            e.observe(atom('count_transfer',source=src,destination=dst,item=item,quantity=Number(2)), occurrence=True)
            for owner, quantity in [(src, 7), (dst, 6)]:
                self.assertTrue(e.verify(e.ask_meaning(atom('count',subject=owner,object=item,count=Number(quantity)))))
