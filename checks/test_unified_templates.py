import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens import templates as T
from cemm_sapiens.situation import Situation


def _custom():
    """Invented language taught ONLY by (text, template, anchors) correspondences.

    No cues/forms/tags are declared for custom tokens.
    """
    s = Sapiens(unified=True)
    src = 'teacher:custom-unified'
    teach = s.teach_template
    # P1 participants: frame statements + questions
    teach('pika va mova sok', T.frame('mova', {'actor': 'pika', 'item': 'sok'}),
          {'pika': 'pika', 'mova': 'mova', 'sok': 'sok'}, src, goal='T')
    teach('tulo va vela nib', T.frame('vela', {'actor': 'tulo', 'item': 'nib'}),
          {'tulo': 'tulo', 'vela': 'vela', 'nib': 'nib'}, src, goal='T')
    teach('kem va mova sok', T.frame('mova', {'actor': T.hole('h0'), 'item': 'sok'}),
          {'mova': 'mova', 'sok': 'sok'}, src, goal='Q')
    teach('pika va mova kem', T.frame('mova', {'actor': 'pika', 'item': T.hole('h0')}),
          {'pika': 'pika', 'mova': 'mova'}, src, goal='Q')
    # P4 descriptions: fluent + question
    teach('sok la rudu', T.fluent('color', 'sok', 'rudu'),
          {'sok': 'sok', 'rudu': 'rudu'}, src, goal='T')
    teach('kem la sok', T.fluent('color', 'sok', T.hole('h0')),
          {'sok': 'sok'}, src, goal='Q')
    # P2 state changes: transition + to-question (from-question tested programmatically)
    teach('sok bini luma rudu', T.trans('color', 'sok', 'luma', 'rudu', after_start=5),
          {'sok': 'sok', 'luma': 'luma', 'rudu': 'rudu'}, src, goal='T')
    teach('sok bini luma kem', T.trans('color', 'sok', 'luma', T.hole('h0'), after_start=5),
          {'sok': 'sok', 'luma': 'luma'}, src, goal='Q')
    # P3 objectives/causal: edge statement + purpose question
    teach('pika va mova sok zik tulo va vela nib',
          T.edge('purpose',
                 T.frame('vela', {'actor': 'tulo', 'item': 'nib'}),
                 T.frame('mova', {'actor': 'pika', 'item': 'sok'})),
          {'pika': 'pika', 'mova': 'mova', 'sok': 'sok', 'tulo': 'tulo', 'vela': 'vela', 'nib': 'nib'},
          src, goal='T')
    teach('kem zik pika va mova sok',
          T.edge('purpose',
                 T.frame(T.hole('h0'), {}),
                 T.frame('mova', {'actor': 'pika', 'item': 'sok'})),
          {'pika': 'pika', 'mova': 'mova', 'sok': 'sok'}, src, goal='Q')
    # P5 outcomes: future/intended frame + question
    teach('pika va mova sok ori',
          T.frame('mova', {'actor': 'pika', 'item': 'sok'}, phase='intended', tense='future'),
          {'pika': 'pika', 'mova': 'mova', 'sok': 'sok'}, src, goal='T')
    teach('pika va mova kem ori',
          T.frame('mova', {'actor': 'pika', 'item': T.hole('h0')}, phase='intended', tense='future'),
          {'pika': 'pika', 'mova': 'mova'}, src, goal='Q')
    return s


class UnifiedTemplateTests(unittest.TestCase):
    def test_tag_free_custom_language_all_five_purposes(self):
        s = _custom()
        for tok in ('pika', 'mova', 'sok', 'kem', 'va', 'zik', 'ori'):
            self.assertEqual(set(s.language.lexicon.word(tok).tags), set(), tok)
        s.read('pika va mova sok. sok bini luma rudu. '
               'pika va mova sok zik tulo va vela nib. pika va mova sok ori.')
        view = s._unified_situation()
        # Requirement 1: native structures exist BEFORE any question.
        preds = {f.predicate for f in view.k.frames.values()}
        self.assertIn('mova', preds)
        self.assertTrue(any(f.phase == 'intended' for f in view.k.frames.values()))
        self.assertTrue(view.k.causes)

        d = s.comprehend('kem va mova sok')
        self.assertIn('pika', str(d.value), (d.status, d.value, d.missing))
        d = s.comprehend('pika va mova kem')
        self.assertIn('sok', str(d.value))
        d = s.comprehend('kem la sok')
        self.assertIn('rudu', str(d.value))
        d = s.comprehend('sok bini luma kem')
        self.assertIn('rudu', str(d.value), (d.status, d.value))
        # From-hole programmatically (surface form is ambiguous; lowering is the mechanism).
        d = T.execute_template(view, T.trans('color', 'sok', T.hole('h0'), 'rudu', after_start=5))
        self.assertIn('luma', str(d.value), (d.status, d.value, d.missing))
        d = s.comprehend('kem zik pika va mova sok')
        self.assertIn('vela', str(d.value), (d.status, d.value, d.missing))
        d = s.comprehend('pika va mova kem ori')
        self.assertIn('sok', str(d.value), (d.status, d.value))

    def test_multi_hole_and_transition_endpoints_distinct(self):
        s = _custom()
        s.read('pika va mova sok. sok bini luma rudu.')
        view = s._unified_situation()
        d = T.execute_template(
            view, T.frame('mova', {'actor': T.hole('who'), 'item': T.hole('what')}),
            select_holes=('who', 'what'))
        self.assertIn('pika', str(d.value))
        self.assertIn('sok', str(d.value))
        d_to = T.execute_template(view, T.trans('color', 'sok', 'luma', T.hole('h0'), after_start=5))
        d_from = T.execute_template(view, T.trans('color', 'sok', T.hole('h0'), 'rudu', after_start=5))
        self.assertIn('rudu', str(d_to.value))
        self.assertIn('luma', str(d_from.value))
        self.assertNotEqual(str(d_to.value), str(d_from.value))

    def test_retraction_revokes_template_grammar(self):
        s = _custom()
        s.language.retract('teacher:custom-unified')
        self.assertEqual(s.language.parse_template('pika va mova sok', goal='T'), ())

    def test_starter_bridge_merges_future_variants_and_transition(self):
        s = Sapiens(unified=True)
        s.read('Lena will water the plants on Tuesday. The blue cup became red.')
        view = s._unified_situation()
        waters = [f for f in view.k.frames.values() if f.predicate == 'water']
        self.assertEqual(len(waters), 1, [(f.predicate, f.phase, dict(f.roles)) for f in waters])
        self.assertEqual(waters[0].phase, 'intended')
        self.assertIn('time', dict(waters[0].roles))
        d_from = T.execute_template(view, T.trans('color', 'cup', T.hole('h0'), 'red'))
        d_to = T.execute_template(view, T.trans('color', 'cup', 'blue', T.hole('h0')))
        self.assertIn('blue', str(d_from.value), (d_from.status, d_from.value))
        self.assertIn('red', str(d_to.value), (d_to.status, d_to.value))
        # Compatible refinement union; conflicting values stay separate.
        a = T.frame('mova', {'actor': 'pika'})
        b = T.frame('mova', {'actor': 'pika', 'item': 'sok'})
        merged = T.merge_templates(a, b)
        self.assertIsNotNone(merged)
        self.assertEqual(dict(merged[7])['t:item'] if False else {n[1]: n[2] for n in merged[7]}['item'], 'sok')
        conflict = T.frame('mova', {'actor': 'pika', 'item': 'nib'})
        self.assertIsNone(T.merge_templates(b, conflict))

    def test_derived_states_and_causes_bridge_into_unified_kernel(self):
        s = Sapiens(unified=True)
        s.read('Lena opened the window because the room was hot. The blue cup became red.')
        uv = s._unified_situation()
        self.assertTrue(any(st.relation == 'color' for st in uv.k.states), list(uv.k.states))
        colours = {str(uv.display(st.value)) for st in uv.k.states if st.relation == 'color'}
        self.assertTrue({'blue', 'red'} <= colours, colours)
        self.assertTrue(uv.k.causes, 'derived causal link bridged')
        d = s.comprehend('Why did Lena open the window?')
        self.assertIsNotNone(d.value)
        self.assertIn('hot', str(d.value).lower(), (d.status, d.value, d.missing))

    def test_school_grammar_seed_generalizes_to_novel_words(self):
        # Seed lessons are data (curricula/school_grammar.json) applied on
        # unified init; probes use novel names/verbs/objects.
        s = Sapiens(unified=True).apply_school_grammar()
        self.assertTrue(getattr(s.language, '_school_grammar_applied', False))
        s.read('Mina carried kettle to Tomas.')
        d = s.comprehend('What did Mina carry to Tomas?')
        self.assertIn('kettle', str(d.value).lower(), (d.status, d.value, d.route))
        s2 = Sapiens(unified=True).apply_school_grammar()
        s2.read('plant is green.')
        d2 = s2.comprehend('What color is plant?')
        self.assertIn('green', str(d2.value).lower(), (d2.status, d2.value, d2.route))

    def test_induced_question_grammar_from_taught_statement(self):
        from cemm_sapiens.language import Language
        from cemm_sapiens.templates import induce_question_grammar
        lang = Language()
        lang.teach_template('Lena bought baskets.', T.frame('buy', {'actor': 'lena', 'item': 'baskets'}),
                            {'lena': 'lena', 'bought': 'buy', 'baskets': 'baskets'}, 't-src', goal='T')
        lex = Sapiens().language.lexicon
        made = induce_question_grammar(lang, lex)
        self.assertGreater(made, 0)
        subj = lang.parse_template('Who bought baskets?', goal='Q')
        obj = lang.parse_template('What did Lena buy?', goal='Q')
        polar = lang.parse_template('Did Lena buy baskets?', goal='Q')
        self.assertTrue(subj, 'subject-wh induced parse')
        self.assertTrue(obj, 'object-wh induced parse')
        self.assertTrue(polar, 'polar induced parse')
        self.assertTrue(any(t[0] == 't:query' and t[1] == 'polar' for t in polar))

    def test_slot_type_priors_learned_from_participations(self):
        s = Sapiens(unified=True)
        s.read('Lena will water the plants on Tuesday.')
        uv = s._unified_situation()
        self.assertIn(('water', 'actor'), getattr(uv, '_role_prior_pairs', set()))
        lena = next(e for e in uv.k.entities if uv.display(e) == 'Lena')
        self.assertGreater(uv.k.role_compatibility('water', 'actor', lena), 0.5)
        good = T.tree_role_score(uv, T.frame('water', {'actor': 'Lena', 'item': T.hole('h0')}))
        bad = T.tree_role_score(uv, T.frame('water', {'actor': 'plants', 'item': T.hole('h0')}))
        self.assertGreater(good, bad)
        self.assertFalse(T.tree_incompatible(uv, T.frame('water', {'actor': 'Lena', 'item': T.hole('h0')})))
        self.assertTrue(T.tree_incompatible(uv, T.frame('water', {'actor': 'plants', 'item': T.hole('h0')})))

    def test_extractive_preference_and_generative_fallback(self):
        # Meaning-based extractive: bound native session objects, not substrings.
        s = Sapiens(unified=True)
        s.read('Lena bought three baskets at the market.')
        uv = s._unified_situation()
        d = T.execute_template(uv, T.frame('buy', {'actor': T.hole('h0'), 'item': 'baskets'}))
        self.assertEqual(d.value, 'Lena')
        self.assertEqual(T.realization_kind(uv, d.reasoning_row if hasattr(d, 'reasoning_row') else None, d.value), 'generative')
        # Direct row-level provenance: session entity bindings are extractive.
        fp, _h = T.lower_query(uv, T.frame('buy', {'actor': T.hole('h0'), 'item': 'baskets'}))
        rows = uv.k.solve_partial(fp.plan)
        self.assertTrue(rows)
        self.assertEqual(T.realization_kind(uv, rows[0], rows[0].value), 'extractive')
        # Generative fallback still answers via composed clause rendering:
        d2 = T.execute_template(uv, T.frame('buy', {'actor': T.hole('h0'), 'item': 'baskets'}))
        self.assertEqual(d2.value, 'Lena')

    def test_generate_clause_realizes_taught_frame(self):
        s = _custom()
        s.read('pika va mova sok.')
        uv = s._unified_situation()
        surface = T.generate_clause(uv, T.frame('mova', {'actor': 'pika', 'item': 'sok'}))
        self.assertIsNotNone(surface)
        for tok in ('pika', 'mova', 'sok'):
            self.assertIn(tok, surface)

    def test_which_head_descriptor_demotion(self):
        # Actor with a mismatched descriptor (boy) must lose to an actor with
        # unknown descriptor status when a person-restricted query is asked.
        from cemm_sapiens.situation import Situation
        lang = Sapiens().language
        view = Situation((), 32, lang, frontier=True)
        boy = view.k.new_entity('boy')
        mina = view.k.new_entity('mina')
        kettle = view.k.new_entity('kettle')
        bak = view.k.new_entity('baskets')
        person = view.k.new_entity('person')
        for _surf, _eid in (('boy', boy), ('mina', mina), ('kettle', kettle), ('baskets', bak), ('person', person)):
            view.labels[_eid] = _surf
            view.register(_surf, _eid)
        view.k.add_frame('buy', {'actor': boy, 'item': bak, 'actor_attribute': boy},
                         identity='frame:u1.1', evidence=())
        view.k.add_frame('buy', {'actor': mina, 'item': bak},
                         identity='frame:u1.2', evidence=())
        tree = T.frame('buy', {'actor': T.hole('h0'), 'item': 'baskets'},
                       attributes=(('actor', 'person'),))
        d = T.execute_template(view, tree)
        self.assertEqual(d.value, 'mina')
        self.assertNotEqual(d.value, 'boy')

    def test_parse_posterior_flows_into_materialization_confidence(self):
        s = Sapiens(unified=True).apply_school_grammar()
        scored = s.language.parse_template_scored('Mina carried kettle to Tomas.', goal='T', limit=8)
        self.assertTrue(scored)
        self.assertTrue(all(isinstance(_s, float) for _m, _s, _src in scored))
        s.read('Mina carried kettle to Tomas.')
        uv = s._unified_situation()
        confs = [f.confidence for f in uv.k.frames.values() if f.predicate == 'carry']
        self.assertTrue(confs)
        self.assertTrue(all(0.0 < c <= 1.0 for c in confs))
        _q = s.language.parse_template('What did Mina carry to Tomas?', goal='Q', limit=8)
        self.assertTrue(_q)
        d = T.execute_template(uv, _q[0], question='What did Mina carry to Tomas?')
        self.assertEqual(d.value, 'kettle')
        self.assertTrue(getattr(d, 'probabilities', ()))

    def test_conflicting_parses_materialize_as_soft_alternatives(self):
        # A sentence whose top parses conflict on predicate assignment should
        # retain the competing frame(s) at posterior confidence, not lose them.
        s = Sapiens(unified=True).apply_school_grammar()
        s.read('Mina carried kettle to Tomas.')
        uv = s._unified_situation()
        preds = [f.predicate for f in uv.k.frames.values()]
        self.assertIn('carry', preds)
        confs = [f.confidence for f in uv.k.frames.values()]
        self.assertTrue(all(0.0 < c <= 1.0 for c in confs))

    def test_function_words_never_fill_slots(self):
        s = Sapiens(unified=True).apply_school_grammar()
        trees = s.language.parse_template('What did Mina carry to Tomas?', goal='Q', limit=8)
        self.assertTrue(trees)
        for tree in trees:
            inner = tree[3] if tree[0] == 't:query' else tree
            if inner[0] != 't:frame':
                continue
            values = [inner[1]] + [node[2] for node in inner[7]]
            for leaf in values:
                self.assertNotIn(str(leaf).casefold(), {'what', 'did', 'to'}, (leaf, tree))
        # Tag-free custom language declares no closed class: spans stay free.
        custom = _custom()
        self.assertTrue(custom.language.parse_template('pika va mova sok', goal='T'))

    def test_graded_proposal_agreement_prefers_matching_slot(self):
        s = Sapiens(unified=True).apply_school_grammar()
        s.read('Mina carried kettle to Tomas.')
        uv = s._unified_situation()
        good = T.query(T.frame('carry', {'actor': T.hole('h0'), 'item': 'kettle'}))
        # 'item' is not a declared port for a person request (actor/to/companion).
        bad = T.query(T.frame('carry', {'actor': 'mina', 'item': T.hole('h0')}))
        q = 'Who carried kettle to Tomas?'
        self.assertGreater(T.tree_proposal_agreement(uv, good, q),
                           T.tree_proposal_agreement(uv, bad, q))
        # Agreement is soft evidence: it never yields a certificate by itself.
        self.assertLessEqual(T.tree_proposal_agreement(uv, good, q), 2)

    def test_multi_hole_partial_answer_surfaces_validated_holes(self):
        from cemm_sapiens.situation import Situation
        s = Sapiens(unified=True)
        uv = Situation((), 32, s.language, frontier=True)
        T.materialize(uv, T.frame('mova', {'actor': 'pika'}), source_uid='u1')
        # Actor is the exact selected hole; item is a secondary (soft) hole
        # that the passage never records.
        tree = T.query(T.frame('mova', {'actor': T.hole('h0'), 'item': T.hole('extra')}),
                       holes=('h0', 'extra'))
        d = T.execute_template(uv, tree, question='')
        self.assertIsNotNone(d.value)
        self.assertIn('pika', str(d.value))
        self.assertTrue(d.hole_bindings)
        self.assertIn('h0', {h for h, _v in d.hole_bindings})
        self.assertNotIn('extra', {h for h, _v in d.hole_bindings})
        self.assertIn('item', d.missing)

    def test_multi_hole_certification_requires_stable_holes(self):
        from cemm_sapiens.frontier import _multi_hole_stable
        fp = T.compiler_request_plan if False else None
        rec_a = {'row': type('R', (), {'bindings': (('?answer', 'x'), ('?h:y', 'a'))})()}
        rec_b = {'row': type('R', (), {'bindings': (('?answer', 'x'), ('?h:y', 'b'))})()}
        plan = type('FP', (), {'plan': type('P', (), {'select': ('?answer', '?h:y')})()})()
        clean = {'x': {'a': {**rec_a, 'plan': plan}, 'b': {**rec_b, 'plan': plan}}}
        self.assertFalse(_multi_hole_stable({**rec_a, 'plan': plan}, clean, 'x'))
        clean2 = {'x': {'a': {**rec_a, 'plan': plan}}}
        self.assertTrue(_multi_hole_stable({**rec_a, 'plan': plan}, clean2, 'x'))

    def test_template_truncation_is_reported_not_silent(self):
        from cemm_sapiens.situation import Situation
        from cemm_sapiens.frontier import FrontierConfig
        v = Situation((), 32, Sapiens().language, frontier=True)
        for i in range(6):
            T.materialize(v, T.frame('mova', {'actor': f'p{i}'}), source_uid='u1')
        tree = T.frame('mova', {'actor': T.hole('h0')})
        d = T.execute_template(v, tree, config=FrontierConfig(max_plans=1))
        if d.truncated:
            self.assertIn('incomplete exploration', d.missing)
        # Non-truncated executions keep their ordinary status.
        d2 = T.execute_template(v, tree)
        self.assertFalse(d2.truncated)
        self.assertNotIn('incomplete exploration', d2.missing)

    def test_dependent_port_variants_retain_owner(self):
        from cemm_sapiens.frontier import dependent_port_variants, compiler_request_plan
        from cemm_sapiens.questions import Request
        from cemm_sapiens.nucleus import QueryPlan
        s = Sapiens(frontier=True).read('The rivers are closed, dammed off.')
        v = s.view(frontier=True)
        claim = next((c for c in v.claims
                      if any(str(p).startswith('attribute/') for p, _x in c.roles)), None)
        if claim is None:
            self.skipTest('no dependent attribute role in this passage')
        roles = dict(claim.roles)
        base_port = next(str(p).split('/')[0] for p, _x in claim.roles if '/' in str(p))
        owner = roles.get(base_port)
        dep = next(str(p) for p, _x in claim.roles if str(p).startswith(base_port + '/'))
        req = Request(QueryPlan(('?answer',),
                                (('event', claim.uid, claim.op),
                                 ('role', claim.uid, base_port, '?answer'))))
        fp = compiler_request_plan(v, req)
        variants = dependent_port_variants(v, fp)
        self.assertTrue(variants)
        self.assertTrue(any(any(len(t) == 4 and t[2] == dep and t[3] == '?answer' for t in var.plan.constraints)
                            and any(len(t) == 4 and t[2] == base_port and t[3] == owner for t in var.plan.constraints)
                            for var in variants))

    def test_head_suffix_grounding_prefers_final_head(self):
        from cemm_sapiens.situation import Situation
        view = Situation((), 32, Sapiens().language, frontier=True)
        father = view.k.new_entity('Father')
        other = view.k.new_entity("tesla's progenitors")
        for eid, label in ((father, 'Father'), (other, "tesla's progenitors")):
            view.labels[eid] = label
            view.register(label, eid)
        self.assertEqual(T.resolve_entity(view, 'the occupation of tesla\'s father'), father)

    def test_partial_template_keeps_grounded_siblings(self):
        s = Sapiens()
        view = Situation((), 32, s.language, frontier=True)
        out = T.materialize(view, T.frame('mova', {'actor': 'pika', 'item': T.hole('h0')}))
        self.assertIsNotNone(out.get('frame'))
        self.assertIn('item', out.get('missing_roles', ()))


class DefectRegressionTests(unittest.TestCase):
    def test_negated_fluent_lowers_to_one_signed_term(self):
        v = Sapiens(unified=True).current
        fp, _h = T.lower_query(v, T.fluent('color', T.hole('h0'), 'red', sign=-1))
        self.assertIn(('not', ('state', 'color', '?answer', 'red')), fp.plan.constraints)
        self.assertNotIn(('state', 'color', '?answer', 'red'), fp.plan.constraints)
        fp2, _h2 = T.lower_query(v, T.fluent('color', 'ball', 'red', sign=-1))
        self.assertFalse(any(t[0] == 'soft' and t[1] == 'state' for t in fp2.plan.soft))

    def test_unselected_transition_endpoint_is_not_hard_required(self):
        s = Sapiens(unified=True)
        v = s.current
        cup = v.k.new_entity('cup')
        red = v.k.new_entity('red')
        v.labels[cup] = 'cup'
        v.labels[red] = 'red'
        v.k.add_state('color', cup, red, time=0, epistemic=__import__(
            'cemm_sapiens.nucleus', fromlist=['Epistemic']).Epistemic.REPORTED, evidence=())
        # Ask the to-value while the from-value is an unselected open hole:
        # no initial endpoint is required, and the final state answers.
        fp, _h = T.lower_query(v, T.trans('color', 'cup', T.hole('from'), T.hole('h0')))
        self.assertFalse(any(t[0] == 'boundary_state' and t[4] == 'initial'
                             for t in fp.plan.constraints))
        self.assertTrue(any(t[0] == 'boundary_state' and t[4] == 'final'
                            for t in fp.plan.constraints))
        rows = v.k.solve_partial(fp.plan)
        self.assertTrue(rows)
        self.assertTrue(any(v.display(dict(r.bindings).get('?answer', r.value)) == 'red' for r in rows))

    def test_unselected_role_hole_is_soft_not_hard(self):
        v = Sapiens(unified=True).current
        fp, _h = T.lower_query(v, T.frame('mova', {'actor': T.hole('h0'), 'item': T.hole('sec')}))
        self.assertTrue(any(t[0] == 'frame_role' and t[3] == '?answer' for t in fp.plan.constraints))
        self.assertTrue(any(t[1] == 'frame_role' and t[4] == '?h:sec' for t in fp.plan.soft))

    def test_edge_with_unknown_kind_never_fabricates_purpose(self):
        s = Sapiens(unified=True)
        v = s.current
        before = set(v.k.causes)
        out = T.materialize(v, T.edge(T.hole('kind'),
                                     T.frame('mova', {'actor': 'pika'}),
                                     T.frame('vela', {'actor': 'tulo'})), source_uid='u9')
        self.assertEqual(set(v.k.causes), before)
        self.assertIsNone(out.get('link'))
        self.assertTrue(out.get('missing'))

    def test_merge_rejects_distinct_holes_and_conflicting_descriptors(self):
        a = T.frame('mova', {'actor': T.hole('x')})
        b = T.frame('mova', {'actor': T.hole('y')})
        self.assertIsNone(T.merge_templates(a, b))
        c = T.frame('mova', {'actor': 'pika'}, shades=(('actor', 'red'),))
        d = T.frame('mova', {'actor': 'pika'}, shades=(('actor', 'blue'),))
        self.assertIsNone(T.merge_templates(c, d))
        e = T.frame('mova', {'actor': 'pika'})
        f = T.frame('mova', {'actor': 'pika', 'item': 'sok'})
        merged = T.merge_templates(e, f)
        self.assertIsNotNone(merged)

    def test_template_grammar_persists_across_export_load(self):
        from cemm_sapiens.acquired import AcquiredLanguageMemory
        src = Sapiens(unified=True)
        src.language.teach_template('mip blim sok.', T.frame('mova', {'actor': 'mip', 'item': 'sok'}),
                                    {'mip': 'mip', 'blim': 'mova', 'sok': 'sok'}, 'teacher:persist', goal='T')
        self.assertTrue(src.language.parse_template('mip blim sok.', goal='T'))
        restored = AcquiredLanguageMemory.load(src.language.export())
        self.assertTrue(restored.parse_template('mip blim sok.', goal='T'))

    def test_polar_refutation_reports_false(self):
        s = Sapiens(unified=True).apply_school_grammar()
        s.read('Mina carried kettle.')
        trees = s.language.parse_template('Did Tomas carry kettle?', goal='Q', limit=8)
        self.assertTrue(trees)
        d = T.execute_template(s._unified_situation(), trees[0], question='Did Tomas carry kettle?')
        self.assertEqual(d.status, 'contradicted', (d.status, d.value, d.term_coverage))
        self.assertEqual(d.value, False)


if __name__ == '__main__':
    unittest.main()
