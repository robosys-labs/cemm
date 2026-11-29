import unittest

from cemm_grounded import Engine, Ref, Number, Var, atom
from cemm_grounded.seed import load_seed
from cemm_grounded.measurements import constraint, measured


class RelativeMeasures(unittest.TestCase):
    def number(self, e, q, expected):
        a = e.ask(q)
        self.assertTrue(e.verify(a), a)
        self.assertEqual(next(iter(a['bindings'][0].values()))['value']['fraction'], str(expected))
        return a

    def test_native_measure_and_english_mass(self):
        with Engine(language_adapter='native', chronological=True) as e:
            a, b = [e.introduce(name, 'entity') for name in ('East','West')]
            measure = lambda ref: measured(ref, Ref('mass','kind'))
            e.observe(constraint(measure(a),'eq',atom('compute:add',left=measure(b),right=Number(500,'g'))))
            e.observe(atom('state',subject=b,dimension='mass',value=Number(2,'kg')))
            self.assertTrue(e.verify(e.ask_meaning(atom('state',subject=a,dimension='mass',value=Number('5/2','kg')))))
        with Engine(chronological=True) as e:
            e.read('Beta is 2 kg lighter than Alpha. Alpha has a mass of 7000 g.')
            self.number(e,'What is the mass of Beta?',5)

    def test_clarification_transfer_and_historical_evidence(self):
        with Engine(chronological=True) as e:
            q = 'How many balls does Ellen have?'
            e.read('Ellen has six more balls than Marin.')
            self.assertFalse(e.ask(q)['complete'])
            question, = e.clarifications(q)
            self.assertEqual(question['question'],'How many balls does Marin have?')
            e.respond(question, {'evidence':'Marin has nine balls.'})
            a = self.number(e,q,15)
            self.assertEqual({r['step'] for r in a['trace'].values()}, {1,2})
            e.read('Marin gets 4 more balls. Ellen gives away 2 balls.')
            self.number(e,q,13)
            self.assertFalse(e.ask(q,at=1)['complete'])
            e.withdraw(2)
            self.assertFalse(e.ask(q)['complete'])

    def test_direction_is_independent_of_spelling_and_person(self):
        seed = load_seed()
        seed['semantic_operators']['zavi'] = ['greater']
        seed['semantic_operators']['versus'] = ['reference']
        for diagnostics in (True, False):
            with Engine(seed=seed, chronological=True, diagnostics=diagnostics) as e:
                e.read('I have 4 zavi tokens versus you.',speaker='Esi',addressee='Jo')
                e.read('Jo has 3 tokens.')
                self.number(e,'How many tokens does Esi have?',7)
                e.read('Esi gets 2 zavi tokens.')
                self.number(e,'How many tokens does Esi have?',9)

    def test_bounds_conflicts_and_scope(self):
        with Engine(chronological=True) as e:
            e.read('Ren has more than 3 beads.')
            self.assertFalse(e.ask('How many beads does Ren have?')['complete'])
            e.read('Ren has 2 beads.')
            a=e.ask('How many beads does Ren have?')
            self.assertEqual(a['measurement']['reason'],'conflicting_measurements')
            self.assertFalse(a['complete'])
        for sentence in ['If Ren has 3 more beads than Tao, Ren is happy.',
                         'Ren does not have 3 more beads than Tao.','Ren wants more beads.']:
            with self.subTest(sentence=sentence), Engine(chronological=True) as e:
                e.read(sentence)
                e.read('Tao has 4 beads.')
                self.assertFalse(e.ask('How many beads does Ren have?').get('bindings'))

    def test_reference_can_be_another_collection_of_the_same_owner(self):
        for chrono in (True, False):
            with self.subTest(chronological=chrono), Engine(chronological=chrono) as e:
                e.read('Pia has 14 blue pegs. She has 6 fewer yellow pegs than blue pegs.')
                self.number(e,'How many yellow pegs does Pia have?',8)
        with Engine(chronological=True) as e:
            e.read('Pia has 10 red pegs. Pia has 3 blue pegs.')
            e.read('Pia has 2 more yellow pins than red bananas.')
            self.assertFalse(e.ask('How many yellow pins does Pia have?')['complete'])
            self.assertTrue(e.w.gaps)
            e.introduce('red pegs','entity')
            e.read('Pia has 2 more yellow pins than red pegs.')
            gap = e.w.gaps[-1]
            self.assertEqual(gap['reason'], 'comparison_reference_ambiguous')
            self.assertEqual(len(gap['detail']['candidates']), 2)

    def test_strict_order_without_magnitudes(self):
        with Engine(chronological=True) as e:
            e.read('Uma has more beads than Kai. Kai has more beads than Ada.')
            for question, status in [('Does Ada have fewer beads than Uma?', 'supported'),
                                     ('Does Kai have more beads than Uma?', 'denied')]:
                a = e.ask(question)
                self.assertEqual(a['status'], status)
                self.assertTrue(e.verify(a))
            self.assertFalse(e.ask('How many beads does Kai have?')['complete'])
            e.read('Ada has more beads than Uma.')
            for question in ('Does Ada have fewer beads than Uma?', 'How many beads does Uma have?'):
                a = e.ask(question)
                self.assertFalse(a['complete'])
                self.assertEqual(a['measurement']['reason'], 'conflicting_measurements')

    def test_unordered_reading_accumulates_evidence_without_replacing_it(self):
        with Engine() as e:
            e.read('Neri has 2 more spindles than Luca. Luca has 8 spindles.')
            self.number(e,'How many spindles does Neri have?',10)
            e.read('Luca has 5 spindles.')
            a = e.ask('How many spindles does Neri have?')
            self.assertEqual(a['measurement']['reason'],'conflicting_measurements')
            self.assertFalse(a['complete'])
            self.assertTrue(e.verify(e.ask('How many spindles does Neri have?', at=2)))
        with Engine() as e:
            e.read('Beta is 1 kg heavier than Alpha. Alpha has a mass of 2 kg.')
            self.number(e,'What is the mass of Beta?',3)

    def test_difference_and_order_before_an_absolute_measurement(self):
        with Engine(chronological=True) as e:
            e.read('Dara has 1 more spindle than Jo. Lin has 2 fewer spindles than Dara.')
            self.number(e,'How many more spindles does Jo have than Lin?',1)
            for question, status in [('Does Lin have more spindles than Jo?', 'denied'),
                                     ('Does Dara have more spindles than Jo?', 'supported')]:
                a = e.ask(question)
                self.assertEqual(a['status'],status)
                self.assertTrue(e.verify(a))
            self.assertFalse(e.ask('How many spindles does Lin have?')['complete'])
            e.read('Jo has 2 spindles.')
            self.number(e,'How many spindles does Dara have?',3)
            self.number(e,'How many spindles does Lin have?',1)
            e.read('Lin has 4 spindles.')
            a = e.ask('Does Dara have more spindles than Jo?')
            self.assertFalse(a['complete'])
            self.assertEqual(a['measurement']['reason'], 'conflicting_measurements')

    def test_cues_survive_failure_without_creating_facts(self):
        with Engine(chronological=True) as e:
            e.read('Heat might glorp through space.')
            result = e.decoding_trace()['sources'][0]
            spans = {row['surface']:row for row in result['initial_cues']}
            self.assertIn('heat',spans)
            self.assertIn('space',spans)
            for row in spans.values():
                start,end = row['span']
                self.assertEqual(result['text'][start:end].lower(),row['surface'])
            self.assertFalse(e.w.events)
