"""Opt-in excerpt ranking on small, original reports."""
from dataclasses import replace
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from cemm_sapiens import Decision, Sapiens
from cemm_sapiens.proposals import propose, retrieve

REPORT = 'The lantern was made of paper.'
QUESTION = 'What material was used to make the lantern?'


@skipUnless(find_spec('numpy'), 'optional NumPy ranker')
class Proposals(TestCase):
    def test_native_unknown_remains_unknown_and_span_is_literal(self):
        story = 'Zoë arrived.\n   ' + REPORT
        m = Sapiens().read(story, source='notebook')
        d = m.decide(QUESTION)
        before = m.revision, m.current.world_hash
        self.assertEqual(d.status, 'unknown')
        for method, route in ((propose, 'ranked'), (retrieve, 'retrieval')):
            t = method(m.current, QUESTION, d)
            self.assertEqual((t.status, t.route, t.value), ('tentative', route, 'paper'))
            self.assertEqual(t.evidence, ('notebook',))
            self.assertEqual(t.spans, (('r2', story.index('paper'), story.index('paper') + 5),))
            self.assertEqual(t.alternatives[0], t.value)
            self.assertNotEqual(t.candidate_hash, d.candidate_hash)
            self.assertEqual((t.plan_hash, t.program, t.missing), (d.plan_hash, d.program, d.missing))
            self.assertFalse(t.proofs or t.proof_hash or t.positive or t.negative or t.probabilities)
            self.assertFalse(m.verify(QUESTION, t))
            self.assertEqual(t, method(m.current, QUESTION, d))
        self.assertEqual(m.predict(QUESTION), propose(m.current, QUESTION, d))
        self.assertEqual(m.decide(QUESTION), d)
        self.assertEqual((m.revision, m.current.world_hash), before)
        self.assertIsNone(m.choose(QUESTION, ['paper', 'wood']).index)

    def test_live_sources_retraction_revision_and_document_scope(self):
        m = Sapiens().read(REPORT, source='book')
        original = m.predict(QUESTION)
        self.assertEqual(original.value, 'paper')
        self.assertEqual(m.predict(QUESTION, source='other').status, 'unknown')
        m.correct('r1', 'The lantern was made of silk.', source='errata')
        revised = m.predict(QUESTION)
        self.assertEqual((revised.value, revised.evidence), ('silk', ('errata',)))
        self.assertNotEqual(original.candidate_hash, revised.candidate_hash)
        self.assertEqual(original, m.predict(QUESTION, as_of=1))
        m.withdraw('r3')
        self.assertEqual(m.predict(QUESTION).status, 'unknown')
        m.new_episode('blank')
        self.assertEqual(m.predict(QUESTION).status, 'unknown')

    def test_only_unknown_native_decisions_are_eligible(self):
        m = Sapiens().read(REPORT)
        d = m.decide(QUESTION)
        for method in (propose, retrieve):
            for status in ('supported', 'assumed', 'contradicted', 'unresolved',
                           'disputed', 'tentative', 'incomplete', 'hypothesis'):
                guard = replace(d, status=status)
                self.assertIs(method(m.current, QUESTION, guard), guard)
            for guard in (replace(d, alternatives=('a', 'b')), replace(d, truncated=True),
                          replace(d, semantic_hash='different'), replace(d, negative=('r1',))):
                self.assertIs(method(m.current, QUESTION, guard), guard)

    def test_no_swaps_denials_or_unrelated_text(self):
        cases = [('Alice hit Bob.', 'Who hit Alice?'),
                 ('Alice hit Bob.', 'What did Bob hit?'),
                 ('Alice hit Bob.', 'Who built the chapel?'),
                 ('The lantern was not made of paper.', QUESTION),
                 ('The lantern wasn’t made of paper.', QUESTION),
                 ('Tina denied the lantern was made of paper.', QUESTION),
                 (REPORT, 'What was the lantern not made of?')]
        for report, question in cases:
            with self.subTest(report=report, question=question):
                m = Sapiens().read(report)
                d = m.decide(question)
                for method in (propose, retrieve):
                    self.assertIs(method(m.current, question, d), d)

    def test_no_simulations_or_ambiguous_proposals(self):
        for report in ('If it rains, the lantern was made of paper.',
                       'The lantern may be made of paper.',
                       'The lantern was made of paper or glass.',
                       REPORT + ' The lantern was made of glass.'):
            with self.subTest(report=report):
                m = Sapiens().read(report)
                self.assertEqual(m.predict(QUESTION), m.decide(QUESTION))
        fork = Sapiens().read(REPORT).fork('simulation')
        self.assertEqual(fork.predict(QUESTION), fork.decide(QUESTION))
        fork.read('Mira slept.')
        d = fork.decide(QUESTION)
        for method in (propose, retrieve):
            self.assertIs(method(fork.current, QUESTION, d), d)

    def test_retrieval_is_distinct_and_constrained_by_time_domain(self):
        m = Sapiens().read('The depot was constructed in 1871.')
        q = 'What year was the depot completed?'
        d = m.decide(q)
        self.assertEqual(d.status, 'unknown')
        self.assertIs(propose(m.current, q, d), d)
        r = retrieve(m.current, q, d)
        self.assertEqual((r.value, r.route, r.status), ('1871', 'retrieval', 'tentative'))
        self.assertFalse(m.verify(q, r))

    def test_empty_question_and_no_live_text(self):
        d = Decision('unknown')
        for method in (propose, retrieve):
            for text in ('', '   ', '???', 'What?'):
                self.assertIs(method(Sapiens().read(REPORT).current, text, d), d)
            self.assertIs(method(Sapiens().current, QUESTION, d), d)
