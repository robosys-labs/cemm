"""Bounded native selection, signed scope and source-owned answer identities."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine, Ref, Var, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Root, Proof, decode
from cemm_grounded.reasoning import Reasoner, verify


def roots(*nodes):
    return [Root(str(i), 'test', 'native source', node) for i, node in enumerate(nodes)]


def exists(variable, kind, body):
    return Form('exists', (body,), variable, Ref(kind, 'kind'))


def selected(answer, name='answer'):
    return {decode(row[name]) for row in answer.bindings}


class ExistentialSelection(unittest.TestCase):
    def assert_supported(self, reasoner, query, values):
        answer = reasoner.query(query)
        self.assertEqual(answer.status, 'supported', answer)
        self.assertEqual(selected(answer), set(values))
        self.assertTrue(answer.proof)
        for proof in answer.proof:
            self.assertTrue(reasoner.verify(proof), proof)
        self.assertTrue(all(set(row) == {'answer'} for row in answer.bindings))
        return answer

    def test_multiple_explicit_witnesses_and_duplicate_answers(self):
        x, answer = Var('road', 'entity'), Var('answer', 'entity')
        r1, r2, r3, river, garden = map(Ref, ('r1', 'r2', 'r3', 'river', 'garden'))
        facts = roots(atom('isa', subject=r1, kind=Ref('road', 'kind')),
                      atom('isa', subject=r2, kind=Ref('road', 'kind')),
                      atom('isa', subject=r3, kind=Ref('road', 'kind')),
                      atom('go', subject=r1, destination=river),
                      atom('go', subject=r2, destination=river),
                      atom('go', subject=r3, destination=garden),
                      atom('go', subject=Ref('untyped'), destination=Ref('sea')))
        reasoner = Reasoner(facts)
        query = exists(x, 'road', atom('go', subject=x, destination=answer))
        before = dict(reasoner.facts)
        self.assert_supported(reasoner, query, {river, garden})
        self.assertEqual(reasoner.facts, before)
        self.assertEqual(reasoner.query(exists(x, 'railway', atom('go', subject=x, destination=answer))).status, 'unknown')

    def test_nested_binders_and_signed_restrictor(self):
        road, river = Ref('road1'), Ref('river1')
        x, y, answer = Var('x', 'entity'), Var('y', 'entity'), Var('answer', 'color')
        domain = Form('and', (atom('isa', subject=x, kind=Ref('road', 'kind')),
                              Form('not', (atom('closed', subject=x),))))
        body = exists(y, 'river', Form('and', (atom('go', subject=x, destination=y),
                                               atom('state', subject=y, dimension='color', value=answer))))
        query = Form('exists', (body,), x, domain)
        facts = roots(atom('isa', subject=road, kind=Ref('road', 'kind')),
                      atom('isa', subject=river, kind=Ref('river', 'kind')),
                      atom('go', subject=road, destination=river),
                      atom('state', subject=river, dimension='color', value=Ref('blue', 'color')))
        self.assertEqual(Reasoner(facts).query(query).status, 'unknown')
        facts.append(Root('open-domain', 'test', 'explicit exclusion', Form('not', (atom('closed', subject=road),))))
        self.assert_supported(Reasoner(facts), query, {Ref('blue', 'color')})

    def test_joined_existentials_share_answer_without_sharing_witnesses(self):
        x, y, answer = Var('x', 'entity'), Var('y', 'entity'), Var('answer', 'entity')
        road, bridge, a, b = map(Ref, ('road1', 'bridge1', 'a', 'b'))
        reasoner = Reasoner(roots(atom('isa', subject=road, kind=Ref('road', 'kind')),
                                 atom('isa', subject=bridge, kind=Ref('bridge', 'kind')),
                                 atom('go', subject=road, destination=a),
                                 atom('go', subject=road, destination=b),
                                 atom('cross', subject=bridge, object=b)))
        query = Form('and', (exists(x, 'road', atom('go', subject=x, destination=answer)),
                             exists(y, 'bridge', atom('cross', subject=y, object=answer))))
        self.assert_supported(reasoner, query, {b})

    def test_lexical_binder_shadowing_does_not_capture_free_selection(self):
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        road, river, place = map(Ref, ('road1', 'river1', 'place1'))
        reasoner = Reasoner(roots(atom('isa', subject=road, kind=Ref('road', 'kind')),
                                 atom('isa', subject=place, kind=Ref('place', 'kind')),
                                 atom('go', subject=road, destination=river)))
        query = Form('and', (atom('isa', subject=x, kind=Ref('place', 'kind')),
                             exists(x, 'road', atom('go', subject=x, destination=answer))))
        result = reasoner.query(query)
        self.assertEqual(result.bindings, [{'answer': {'type': 'Ref', 'name': 'river1', 'sort': 'entity'},
                                           'x': {'type': 'Ref', 'name': 'place1', 'sort': 'entity'}}])
        self.assertTrue(all(reasoner.verify(proof) for proof in result.proof))

    def test_scoped_sources_cannot_supply_unscoped_body(self):
        road, river = Ref('road1'), Ref('river1')
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        action = atom('go', subject=road, destination=river)
        query = exists(x, 'road', atom('go', subject=x, destination=answer))
        wrappers = [Form('possible', (action,)), Form('reported', (action,)), Form('past', (action,)),
                    Form('not', (action,)), Form('if', (atom('ready', subject=road), action)),
                    Form('or', (action, atom('closed', subject=road)))]
        for wrapper in wrappers:
            with self.subTest(wrapper=wrapper.op):
                reasoner = Reasoner(roots(atom('isa', subject=road, kind=Ref('road', 'kind')), wrapper))
                self.assertEqual(reasoner.query(query).status, 'unknown')
        reasoner = Reasoner(roots(atom('isa', subject=road, kind=Ref('road', 'kind')), wrappers[0]))
        scoped = exists(x, 'road', Form('possible', (atom('go', subject=x, destination=answer),)))
        self.assert_supported(reasoner, scoped, {river})
        for scope in ('past', 'not'):
            reasoner = Reasoner(roots(atom('isa', subject=road, kind=Ref('road', 'kind')), Form(scope, (action,))))
            scoped = exists(x, 'road', Form(scope, (atom('go', subject=x, destination=answer),)))
            self.assert_supported(reasoner, scoped, {river})

    def test_anonymous_or_alternative_members_do_not_create_witnesses(self):
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        road, river = Ref('road1'), Ref('river1')
        query = exists(x, 'road', atom('go', subject=x, destination=answer))
        anonymous = exists(x, 'road', atom('go', subject=x, destination=river))
        alternative = Form('or', (atom('isa', subject=road, kind=Ref('road', 'kind')),
                                   atom('isa', subject=road, kind=Ref('bridge', 'kind'))))
        for facts in (roots(anonymous), roots(alternative, atom('go', subject=road, destination=river))):
            result = Reasoner(facts).query(query)
            self.assertEqual(result.status, 'unknown')
            self.assertEqual(result.bindings, [])

    def test_unsupported_quantifier_positions_report_reason(self):
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        body = atom('go', subject=x, destination=answer)
        queries = [Form('forall', (body,), x, Ref('road', 'kind')),
                   Form('possible', (exists(x, 'road', body),)),
                   Form('not', (exists(x, 'road', body),)),
                   Form('exists', (body,), x)]
        for query in queries:
            with self.subTest(query=query):
                result = Reasoner([]).query(query)
                self.assertEqual(result.status, 'unknown')
                self.assertFalse(result.complete)
                self.assertIn('unsupported_open_query', result.reasons)
        with Engine(diagnostics=False) as engine:
            result = engine.w.ask(queries[0])
            self.assertIn('unsupported_open_query', result['reasons'])

    def test_work_limit_retains_only_verified_partial_selection(self):
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        facts=[]
        for i in range(30):
            facts.extend(roots(atom('isa', subject=Ref('r'+str(i)), kind=Ref('road', 'kind')),
                               atom('go', subject=Ref('r'+str(i)), destination=Ref('d'+str(i)))))
        facts=[replace(root,id=str(i)) for i,root in enumerate(facts)]
        reasoner=Reasoner(facts,max_work=10000)
        reasoner.max_work=20
        result=reasoner.query(exists(x,'road',atom('go',subject=x,destination=answer)))
        self.assertFalse(result.complete)
        self.assertIn('work_budget_exhausted',result.reasons)
        self.assertTrue(all(verify(proof,facts) for proof in result.proof))

    def test_proof_requires_the_actual_typed_domain_witness(self):
        x, answer = Var('x', 'entity'), Var('answer', 'entity')
        road, river = Ref('road1'), Ref('river1')
        facts=roots(atom('isa',subject=road,kind=Ref('road','kind')),
                    atom('go',subject=road,destination=river),
                    atom('isa',subject=road,kind=Ref('bridge','kind')))
        reasoner=Reasoner(facts)
        result=self.assert_supported(reasoner,exists(x,'road',atom('go',subject=x,destination=answer)),{river})
        original=result.proof[0]
        wrong=Proof(facts[2].node,'source',(),('2',))
        forged=replace(original,premises=(wrong,original.premises[-1]),roots=('1','2'))
        self.assertFalse(reasoner.verify(forged))
        self.assertFalse(verify(original,facts[1:]))

    def test_english_native_parity_and_source_backed_binding_display(self):
        cases=[('A road goes from a house to a river.','Where does a road go?',Ref,'river'),
               ('A child went to a room.','Where did a child go?',Ref,'room'),
               ('A person causes a child to open a box.','What does a person cause?',Form,None)]
        for text,question,kind,label in cases:
            with self.subTest(question=question),Engine(diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True)
                reader.append(text)
                answer=reader.converse(question)
                self.assertEqual(answer['status'],'supported',answer)
                native=answer['native_answer']
                self.assertTrue(native['proof_verified'])
                value=decode(native['bindings'][0]['answer'])
                self.assertIsInstance(value,kind)
                self.assertEqual(reader.ask_meaning(decode(native['query']))['status'],'supported')
                if isinstance(value,Ref):
                    description=next(d for d in native['binding_references'] if decode(d['reference'])==value)
                    self.assertEqual(description['label'],label)
                    self.assertEqual(description['source']['text'],text)
                    self.assertEqual(value.sort,'entity')
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_revision_withdrawal_and_reopen_recompute_bindings(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'reading.sqlite'
            with Engine(db,diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True,source_id='routes')
                reader.append('A road goes from a house to a river.')
                first=reader.converse('Where does a road go?')['native_answer']
                reader.replace('A road goes from a house to a garden.')
                second=reader.converse('Where does a road go?')['native_answer']
                self.assertNotEqual(first['bindings'],second['bindings'])
                self.assertEqual(second['binding_references'][0]['label'],'garden')
            with Engine(db,diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True,source_id='routes')
                reopened=reader.converse('Where does a road go?')['native_answer']
                self.assertEqual(second['bindings'],reopened['bindings'])
                reader.withdraw()
                self.assertEqual(reader.converse('Where does a road go?')['status'],'unknown')
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)


if __name__=='__main__':unittest.main()
