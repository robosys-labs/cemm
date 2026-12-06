import unittest

from cemm_grounded import Engine, Form, Ref, Var, atom
from cemm_grounded.model import Root, decode
from cemm_grounded.reasoning import Reasoner, negate


class QueryProofScope(unittest.TestCase):
    def test_long_grounded_episode_uses_only_evidence_relevant_to_current_place(self):
        with Engine(chronological=True) as engine:
            for person in ('Inez', 'Omar', 'Nia', 'Eli', 'Neel', 'Mira',
                           'Alba', 'Noor', 'Tom', 'Mei', 'Bo', 'Ada'):
                engine.read(f'{person} travelled to the kitchen.')
            answer = engine.ask('Where is Mei?')
            self.assertTrue(engine.verify(answer), answer.get('coverage'))
            self.assertEqual(engine.render(answer), 'kitchen')
            self.assertIn('Mei travelled to the kitchen.', {r['text'] for r in answer['trace'].values()})
            self.assertTrue(engine.verify(engine.ask_meaning(decode(answer['query']))))
            engine.read('Mei flisks across the bridge.')
            self.assertTrue(engine.verify(engine.ask('Where is Mei?', at=12)))
            engine.withdraw(10)
            self.assertFalse(engine.verify_support(engine.ask('Where is Mei?')))

    def test_signed_rules_and_scoped_claims_have_the_same_proofs(self):
        from cemm_grounded.reasoning import literal_query_roots
        member = Ref('marked', 'entity')
        place = Ref('room', 'entity')
        variable = Var('visitor', 'entity')
        domain = Ref('person', 'kind')
        def root(key, node):
            return Root(key, 'observer', key, node)
        def damp(subject):
            return atom('damp', subject=subject)
        def enters(subject):
            return atom('enters', subject=subject, object=place)
        def located(subject):
            return atom('in', subject=subject, object=place)
        roots = [
            root('class', atom('isa', subject=member, kind=domain)),
            root('observation', Form('and', (damp(member), atom('bright', subject=place)))),
            root('first rule', Form('forall', (Form('if', (damp(variable), enters(variable))),), variable, domain)),
            root('second rule', Form('if', (enters(member), located(member)))),
            root('denial', negate(located(member))),
            root('quoted', Form('possible', (atom('fictitious', subject=member),))),
        ]
        noisy = roots + [root('noise' + str(i), atom('unrelated', subject=Ref(str(i), 'entity')))
                         for i in range(1050)]
        baseline = Reasoner(roots, max_work=16000)
        for question in (located(member), negate(located(member)), located(Var('who','entity')),
                         atom('fictitious', subject=member)):
            with self.subTest(question=question):
                focused = Reasoner(literal_query_roots(noisy, question), max_work=16000)
                expected, result = baseline.query(question), focused.query(question)
                self.assertEqual((result.status, result.complete, result.bindings, result.proof),
                                 (expected.status, expected.complete, expected.bindings, expected.proof))
                self.assertTrue(all(focused.verify(p) for p in result.proof))
        self.assertEqual(baseline.query(located(member)).status, 'conflict')
        relevant = literal_query_roots(noisy, atom('unrelated', subject=Var('x', 'entity')))
        limited = Reasoner(relevant, max_work=16000)
        self.assertFalse(limited.complete)
        self.assertIn('fact_budget_exhausted', limited.reasons)
