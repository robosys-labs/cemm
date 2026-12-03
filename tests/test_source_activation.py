"""Source activation must not conflate lexical familiarity, hypotheses and facts."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text);return s


def positive(a):
    return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class SourceActivation(unittest.TestCase):
    def test_mentions_survive_unknown_operation_and_knowledge_revision(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog blarked a norvel. A child had norvel.')
            q='Did the child have norvel?'
            self.assertTrue(positive(s.converse(q)))
            self.assertNotEqual(s.converse(q)['evidence_level'],'closed_agreement')
            self.assertFalse(positive(s.converse('Does the child have norvel?')))
            self.assertFalse(positive(s.converse('Is a norvel a device?')))
            self.assertTrue(any(m['reference']['name']=='norvel' and 0 in m.get('prior_units',[]) for m in s.inspect()['units'][1]['source_activation']['mentions']))
            lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}])
            self.assertEqual(len(lesson['categories']),1)
            self.assertEqual(s.converse(q)['evidence_level'],'closed_agreement')
            e.withdraw(lesson['categories'][0]['step'])
            self.assertTrue(positive(s.converse(q)))
            self.assertNotEqual(s.converse(q)['evidence_level'],'closed_agreement')
            self.assertFalse(e.w.events)

    def test_counted_source_reference_activates_native_role_without_assertion(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A person blarked three norvels. They lived with a child in a room.')
            chart=s.inspect()['units'][1]['source_activation']
            self.assertTrue(any(not f['asserted'] and any(0 in c['prior_units'] for c in f['roles']['subject']['candidates']) and any(c['reference']['name']=='room' and c['marker']=='in' for c in f['roles']['place']['candidates']) for f in chart['open_contracts'] if f['frame']=='live'))
            self.assertFalse(positive(s.converse('Did a norvel live in a room?')))
            self.assertFalse(e.w.events)

    def test_historical_wh_binds_source_relation_not_occurrence(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'Rabbits lived in a sand-bank.')
            a=s.converse('Where did the rabbits live?')
            self.assertTrue(positive(a))
            self.assertTrue(any(x['answer']['name']=='sand-bank' for x in a['native_answer']['bindings']))
            self.assertFalse(positive(s.converse('Where do the rabbits live?')))
            self.assertFalse(positive(s.converse('Where did the dogs live?')))
            self.assertFalse(e.w.events)

    def test_nominal_property_local_scope(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'The warm, weathered interior wall is flarn.')
            self.assertTrue(positive(s.converse('Is the interior wall warm?')))
            self.assertNotEqual(s.converse('Is the interior wall warm?')['evidence_level'],'closed_agreement')
            self.assertFalse(positive(s.converse('Is a wall warm?')))
            for text in ('The warm, weathered interior wall might be flarn.',
                         'The warm, fictional interior wall is flarn.',
                         'The warm or cold interior wall is flarn.',
                         'The warm, weathered interior wall is not flarn.',
                         'The warm, weathered interior wall is flarn. The cold, painted interior wall is glorp.'):
                self.assertFalse(positive(reader(e,text).converse('Is the interior wall warm?')),text)
            self.assertFalse(e.w.events)
