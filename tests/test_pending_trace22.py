"""Retained dependency diagnostics identify the actual source and native role."""
import unittest

from cemm_grounded import Engine


class PendingTrace(unittest.TestCase):
    def test_trace_identifies_scoped_dependency_without_assertion_credit(self):
        text = 'A machine does not move through blorpy space.'
        with Engine() as engine:
            engine.read(text)
            trace = engine.decoding_trace(engine.records[-1]['id'])
            obligations = trace['diagnosis']['pending_operands']
            self.assertEqual(len(obligations), 1)
            dependency = obligations[0]
            self.assertIn(['not[0]', 'motion.route'], dependency['paths'])
            span = dependency['source_span']
            self.assertEqual(text[span['start']:span['end']], 'blorpy space')
            self.assertEqual(span['text'], 'blorpy space')
            self.assertTrue(any(item['predicate'] == 'motion' and item['role'] == 'route'
                                for item in dependency['requirements']))
            events = {event['id']: event for event in trace['events']}
            self.assertTrue(dependency['origin_events'])
            for event_id in dependency['origin_events']:
                self.assertEqual(events[event_id]['value'], dependency['operand'])
                self.assertEqual(events[event_id]['disposition'], 'selected')
            self.assertFalse(trace['source_claims'])
            self.assertEqual(trace['word_integration']['integrated_words'], 0)
            dependency['paths'].clear()
            self.assertTrue(engine.decoding_trace(engine.records[-1]['id'])
                            ['diagnosis']['pending_operands'][0]['paths'])

    def test_trace_budget_does_not_drop_the_native_dependency(self):
        text = 'Blorpy air travels through space.'
        with Engine(trace_limit=1) as engine:
            engine.read(text)
            trace = engine.decoding_trace(engine.records[-1]['id'])
            self.assertTrue(trace['truncated'])
            dependency = trace['diagnosis']['pending_operands'][0]
            self.assertEqual(dependency['paths'], [['motion.subject']])
            self.assertEqual(dependency['source_span']['text'], 'Blorpy air')
            self.assertEqual(dependency['origin_events'], [])
            self.assertFalse(trace['source_claims'])

    def test_scoped_definition_does_not_credit_a_candidate_head_as_grounded(self):
        text = 'A zorb is a process in which blorpy air travels through space.'
        with Engine() as engine:
            engine.read(text)
            trace = engine.decoding_trace(engine.records[-1]['id'])
            self.assertTrue(trace['source_claims'])  # retained scoped description
            self.assertTrue(trace['diagnosis']['pending_operands'])
            words = {row['word']: row for row in trace['word_integration']['words']}
            self.assertTrue(words['air']['available'])
            self.assertFalse(words['air']['integrated'])  # only a candidate head
            self.assertFalse(words['blorpy']['integrated'])
            self.assertTrue(words['space']['integrated'])  # independently bound route
            self.assertTrue(words['travels']['integrated'])
            self.assertFalse(engine.w.events)


if __name__ == '__main__':
    unittest.main()
