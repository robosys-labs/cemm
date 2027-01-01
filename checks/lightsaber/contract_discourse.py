"""Development controls. All surface descriptions are external data."""
from dataclasses import replace
import json
from pathlib import Path
import re
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

ROOT = Path(__file__).parent
SCENE = json.loads((ROOT / 'additional.json').read_text())
D = json.loads((ROOT / 'development' / 'discourse.json').read_text())
D.update(json.loads((ROOT / 'development' / 'discourse_controls.json').read_text()))
LEFT, RIGHT = D['documents']
A, B = SCENE['ordinary']
CHANGED = RIGHT.rsplit('. ', 1)[0] + '. ' + D['changed']


def read_both(*, documents=(LEFT, RIGHT), seed=SCENE['seed'], **kwargs):
    r = Reader(seed=seed)
    for i, text in enumerate(documents):
        r.ingest(text, root=str(i), family=str(i), **kwargs)
    return r


class Discourse(unittest.TestCase):
    def test_unchanged_probes_validate_at_current_revision(self):
        r = read_both()
        cut = r.snapshot()
        for text, answer in ((A, D['first_answer']), (B, D['owner_answer'])):
            p = r.ask(text)
            self.assertEqual(p.best, answer)
            self.assertFalse(p.validation.open_dependencies)
            self.assertEqual(p.observation_roots, {'0','1'})
            self.assertEqual(validate(cut, p.request, p.solution, p.binding), p.validation)
            self.assertEqual(r.interpret(text), p)
            self.assertEqual(Reader.replay(r.journal()).ask(text).best, answer)
        self.assertEqual(cut, r.snapshot())
        self.assertEqual(len(r.learning_events()), 2)
        self.assertFalse(any(e.score is not None for e in r.learning_events()))

    def test_two_facts_one_key_and_reference_spans(self):
        s = read_both().snapshot()
        e = s.analyze(A.splitlines()[0])
        self.assertEqual([(rel,key,val) for _,rel,key,val in e.facts], [
            (SCENE['seed'][i][1][0],D['object_answer'],D[k]) for i,k in
            ((2,'first_answer'),(0,'prior_answer'),(1,'owner_answer'))])
        self.assertEqual(len(e.references), 2)
        for link in e.references:
            self.assertEqual(link.candidates, (D['object_answer'],))
            self.assertEqual(A[link.address.start:link.address.end], link.surface)
            self.assertEqual(A[link.antecedent.start:link.antecedent.end], D['object_answer'])
        self.assertNotEqual(e.facts[0][0], e.facts[1][0])

    def test_learn_embedded_alignment_in_isolation(self):
        r = read_both(documents=(D['clause_only'],))
        self.assertEqual(r.ask(D['prior']).best, D['prior_answer'])
        self.assertIsNone(r.ask(D['malformed']).best)
        r.ingest(D['alt_clause'], root='x', family='x')
        self.assertIsNone(r.ask(D['prior']).best)
        r.retract('x')
        self.assertEqual(r.ask(D['prior']).best, D['prior_answer'])
        r.correct('0', D['anti'], new_root='y')
        self.assertIsNone(r.ask(D['prior']).best)

    def test_matrix_and_fillers_can_change(self):
        r = read_both()
        for prompt, label in (('prior','prior_answer'), ('other_frame','prior_answer'),
                              ('swap','swap_answer'), ('other_owner','other_answer'),
                              ('reverse','prior_answer')):
            with self.subTest(prompt=prompt):
                self.assertEqual(r.ask(D[prompt]).best, D[label])
        self.assertIs(r.ask(D['fixed']).best, False)

    def test_scope_and_teaching_disabled(self):
        for opts in ({'force':Force(-1)}, {'learn':False}):
            r = read_both(**opts)
            for text in (A, B, D['prior']):
                self.assertIsNone(r.ask(text).best)
            self.assertFalse(r.snapshot().views['references'])
            self.assertFalse(r.snapshot().views['clauses'])

    def test_ambiguous_antecedents_remain_visible(self):
        r = read_both()
        for key in ('ambiguous','overlap'):
            p = r.ask(D[key])
            self.assertIsNone(p.best)
            self.assertIn(('identity',), p.validation.open_dependencies)
            self.assertEqual(len(r.snapshot().analyze(p.request.prefix).references[0].candidates), 2)
        self.assertIsNone(r.ask(D['missing']).best)
        self.assertEqual(r.ask(D['other_target']).best, D['owner_answer'])

    def test_unexplained_intervention_never_preserves_by_default(self):
        r = read_both()
        for key in ('unseen','unknown_later','between'):
            with self.subTest(key=key):
                p = r.ask(D[key])
                self.assertIsNone(p.best)
                self.assertIn(('interference',), p.validation.open_dependencies)

    def test_two_witnessed_interventions_follow_one_another(self):
        r = read_both()
        p = r.ask(D['double'])
        self.assertEqual(p.best, D['owner_answer'])
        self.assertFalse(p.validation.open_dependencies)
        self.assertEqual(len(p.validation.reconstruction[2].steps), 2)
        self.assertAlmostEqual(p.score(p.best), r.ask(B).score(p.best))
        r.retract('1')
        self.assertIsNone(r.ask(D['double']).best)

    def test_changing_only_the_outcome_changes_the_program(self):
        r = read_both()
        s = r.snapshot()
        p = r.ask(B)
        self.assertEqual(p.best,D['owner_answer'])
        r.correct('1', CHANGED, new_root='change')
        self.assertEqual(r.ask(B).best,D['first_answer'])
        self.assertEqual(r.ask(D['other_owner']).best,D['swap_answer'])
        self.assertEqual(validate(s,p.request,p.solution,p.binding),p.validation)
        with self.assertRaises(ValueError):
            validate(r.snapshot(),p.request,p.solution,p.binding)
        self.assertEqual(r.semantic_snapshot(),Reader.replay(r.journal()).semantic_snapshot())

    def test_contradictory_outcomes_preserve_rivals(self):
        r = read_both()
        r.ingest(CHANGED, root='change', family='independent')
        p = r.ask(B)
        self.assertGreater(p.score(D['first_answer']), 0)
        self.assertAlmostEqual(p.score(D['first_answer']), p.score(D['owner_answer']))
        self.assertIsNone(p.best)
        r.retract('change')
        self.assertEqual(r.ask(B).best,D['owner_answer'])

    def test_repeated_delivery_cannot_establish_rebinding(self):
        r = read_both(documents=(RIGHT,))
        self.assertEqual(r.ask(D['no_pronoun']).best, D['owner_answer'])
        self.assertIsNone(r.ask(B).best)
        r.ingest(RIGHT,root='copy',family='1')
        self.assertIsNone(r.ask(B).best)
        r.ingest(LEFT,root='a',family='new')
        self.assertEqual(r.ask(B).best, D['owner_answer'])
        r.retract('a')
        self.assertIsNone(r.ask(B).best)
        self.assertFalse(r.snapshot().views['references'])

    def test_opaque_renaming_and_document_order(self):
        for i in range(8):
            mapping = {}
            def opaque(s):
                def token(m):
                    return mapping.setdefault(m.group().casefold(), f'x{i}q{len(mapping)}')
                return re.sub(r'\w+', token, s)
            seed = [(opaque(t),tuple(map(opaque,f))) for t,f in SCENE['seed']]
            texts = tuple(map(opaque,(LEFT,RIGHT)))
            r = read_both(documents=texts[::(-1)**i],seed=seed)
            for text, answer in ((A,D['first_answer']),(B,D['owner_answer']),
                                 (D['prior'],D['prior_answer'])):
                self.assertEqual(r.ask(opaque(text)).best, opaque(answer))

    def test_different_word_order_and_participant_reference(self):
        for key in ('reversed_syntax','participant'):
            d = D[key]
            p = read_both(**{k:d[k] for k in ('documents','seed')}).ask(d['question'])
            self.assertEqual(p.best, d['answer'])
            self.assertFalse(p.validation.open_dependencies)

    def test_remove_one_premise_at_a_time(self):
        for docs,probe in (((D['embedding_absent'], RIGHT), A),
                           ((D['reference_absent'], RIGHT), A),
                           ((LEFT,D['unseen_effect']), B)):
            with self.subTest(documents=docs):
                self.assertIsNone(read_both(documents=docs).ask(probe).best)

    def test_conflicting_state_does_not_get_overwritten_silently(self):
        r = read_both()
        self.assertIsNone(r.ask(D['prior_conflict']).best)
        later = r.ask(D['later'])
        self.assertEqual(later.best, D['other_answer'])
        self.assertEqual(r.ask(D['attested']).best, D['owner_answer'])

    def test_reconstruction_is_a_validation_obligation(self):
        r = read_both()
        p = r.ask(A)
        facts, links, site = p.validation.reconstruction
        self.assertEqual(site.targets, (D['object_answer'],))
        self.assertEqual(site.before, (D['prior_answer'],))
        self.assertEqual(site.arguments, (D['prior_answer'],D['first_answer']))
        forged = replace(p.solution, reconstruction=(facts, links[:1], site))
        with self.assertRaises(ValueError):
            validate(r.snapshot(), p.request, forged, p.binding)
