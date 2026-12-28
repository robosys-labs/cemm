from unittest import TestCase
from cemm_sapiens.open_model import join,distribute,Option
from cemm_sapiens.logic import _Row
def row(**kw):return _Row(kw,{}, {},())
class Atoms(TestCase):
    def test_no_splicing(self):
        paths,cut=join([[row(e='x')],[row(e='y',a='z')],[row(e='x',b='r')]],32)
        self.assertFalse(cut)
        self.assertEqual(paths[0].matched,(0,2))
        self.assertEqual(paths[0].pending,(1,))
        self.assertFalse(any(len(p.matched)==3 for p in paths))
        self.assertTrue(any(dict(p.bindings).get('a')=='z' for p in paths))
    def test_incomplete(self):
        path=join([[row(a='x')],[]],32)[0][0]
        self.assertEqual(path.support,.5)
        self.assertEqual(join([[],[]],32)[0][0].pending,(0,1))
    def test_mass(self):
        a=Option('x',0,.5,'p',(),());b=Option('y',0,.5,'p',(),())
        d=distribute([a,a,b])
        self.assertEqual(d.residual,.5)
        self.assertIsNone(d.leader)
        self.assertAlmostEqual(sum(x.weight for x in d.options)+d.residual,1.)
        self.assertEqual(distribute([a]).leader.weight,.5)
    def test_dependency(self):
        r=_Row({'v':1},{'i':'x'},{'i':.25},())
        s=_Row({'v':1},{'i':'y'},{'i':.75},())
        self.assertAlmostEqual(join([[r],[r]],32)[0][0].likelihood,.25)
        self.assertFalse(any(len(p.matched)==2 for p in join([[r],[s]],32)[0]))
        self.assertTrue(join([[r,s]],1)[1])

class Connected(TestCase):
    def test_open_then_corroborated_then_withdrawn(self):
        from cemm_sapiens import Sapiens
        m=Sapiens().read('Ada met Jo. She laughed and smiled.',source='narrator')
        def options(d):
            return {o.value:o.weight for o in d.reasoning.distribution.options}
        q='Who laughed?'
        cutoff=m.revision
        a=m.decide(q)
        self.assertIsNone(a.estimate)
        self.assertEqual(options(a)['Ada'],options(a)['Jo'])
        m.read('Ada is a girl.',source='description')
        b=m.decide(q)
        self.assertEqual(b.estimate,'Ada')
        self.assertGreater(options(b)['Ada'],options(b)['Jo'])
        self.assertGreater(options(b)['Jo'],0)
        self.assertEqual(m.decide(q,as_of=cutoff),a)
        m.retract('description')
        self.assertEqual(m.decide(q).reasoning,a.reasoning)
    def test_known_and_open_parts_coexist(self):
        from cemm_sapiens import Sapiens
        m=Sapiens().read('Mia put a cup on the desk.')
        a=m.decide('Who put the cup on the desk?')
        b=m.decide('Who put the cup on the green desk?')
        self.assertEqual(a.value,'Mia')
        # An unevidenced descriptor restriction (shade) still blocks
        # commitment: value withheld, estimate/coverage retained.
        self.assertIsNone(b.value)
        self.assertEqual(b.estimate,'Mia')
        self.assertLess(b.coverage,a.coverage)
        # Confidence is normalized leader mass (1.0 for a single live
        # candidate by construction); coverage is the graded signal
        # that the open part lowers.
        self.assertLessEqual(b.confidence,a.confidence)
        self.assertFalse(m.verify('Who put the cup on the green desk?',b))
        self.assertTrue(any(p.pending and p.matched for t in b.reasoning.attempts for p in t.paths))
    def test_scope_and_unsupported(self):
        from cemm_sapiens import Sapiens
        for s in ['Jill wanted to open the gate.','Jill did not open the gate.']:
            d=Sapiens().read(s).decide('Who opened the gate?')
            self.assertIsNone(d.estimate)
            self.assertTrue(d.reasoning.conflicts)
            self.assertAlmostEqual(d.reasoning.distribution.residual,1.)
    def test_unparsed_material_keeps_addresses(self):
        from cemm_sapiens import Sapiens
        m=Sapiens().read('Zeffel.',source='phrase')
        self.assertIn('zeffel',m.nucleus.residuals)
        m.read('Zeffel held a box.',source='episode')
        addresses,domain=m.nucleus.residuals['zeffel']
        self.assertEqual({x[0] for x in addresses},{'r1','r2'})
        self.assertTrue(domain)
        m.retract('episode')
        self.assertFalse(m.nucleus.residuals['zeffel'][1])
        m.new_episode('separate')
        self.assertNotIn('zeffel',m.nucleus.residuals)
    def test_no_role_splice(self):
        from cemm_sapiens import Sapiens,QueryPlan
        m=Sapiens().read('Ada met Jo. She thanked her.')
        plan=QueryPlan(('?a','?b'),(('event','?e','thank'),('role','?e','actor','?a'),('role','?e','item','?b')))
        rows,_=m.nucleus.partial_bindings(plan)
        complete=[dict(r.bindings) for r in rows if not r.pending]
        self.assertTrue(complete)
        self.assertTrue(all(x['?a']!=x['?b'] for x in complete))

class SoftPlans(TestCase):
    """Defeasible soft terms: unknown degrades, contradicted demotes,
    hard terms never relax (AGENTS 'Query plans are defeasible')."""
    def _ids(self, m, label):
        return next(i for i, x in m.current.names.items() if x == label)

    def test_unknown_modifier_never_blocks(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read('Mia put a cup on the desk.')
        cup = m.current.names['cup'][0]
        plan = QueryPlan(('?answer',), (
            ('event', '?event', 'put'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'item', cup),
        ), soft=(('soft', 'state', 'color', cup, 'green'),))
        rows = m.current.k.solve_partial(plan)
        self.assertTrue(rows)
        self.assertEqual(m.current.display(rows[0].value), 'Mia')
        cov = dict(rows[0].coverage)
        self.assertEqual(cov[plan.soft[0]], 'unknown')

    def test_contradicted_modifier_is_violated_not_satisfied(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read('Mia put a cup on the green desk.')
        desk = m.current.names['desk'][0]
        cup = m.current.names['cup'][0]
        plan = QueryPlan(('?answer',), (
            ('event', '?event', 'put'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'item', cup),
        ), soft=(('soft', 'state', 'color', desk, 'blue'),))
        rows = m.current.k.solve_partial(plan)
        self.assertTrue(rows)
        cov = dict(rows[0].coverage)
        self.assertEqual(cov[plan.soft[0]], 'violated')

    def test_satisfied_modifier_reports_satisfied(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read('Mia put a cup on the green desk.')
        desk = m.current.names['desk'][0]
        cup = m.current.names['cup'][0]
        green = m.current.names['green'][0]
        plan = QueryPlan(('?answer',), (
            ('event', '?event', 'put'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'item', cup),
        ), soft=(('soft', 'state', 'color', desk, green),))
        rows = m.current.k.solve_partial(plan)
        self.assertTrue(rows)
        cov = dict(rows[0].coverage)
        self.assertEqual(cov[plan.soft[0]], 'satisfied')

    def test_legacy_solve_ignores_soft_terms(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read('Mia put a cup on the desk.')
        cup = m.current.names['cup'][0]
        plan = QueryPlan(('?answer',), (
            ('event', '?event', 'put'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'item', cup),
        ), soft=(('soft', 'state', 'color', cup, 'green'),))
        rows = m.current.k.solve(plan)
        self.assertTrue(rows)
        self.assertEqual(rows[0].coverage, ())

    def test_hard_terms_still_never_relax(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read('Mia put a cup on the desk.')
        plan = QueryPlan(('?answer',), (
            ('event', '?event', 'put'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'item', '*absent*'),
        ), soft=(('soft', 'state', 'color', '*absent*', 'green'),))
        self.assertEqual(m.current.k.solve_partial(plan), ())

    def test_label_role_satisfied_violated_unknown(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.nucleus import QueryPlan
        m = Sapiens().read("The city's residents fled to the north.")
        north = m.current.names['north'][0]
        base = (
            ('event', '?event', 'flee'),
            ('role', '?event', 'actor', '?answer'),
            ('role', '?event', 'to', north),
        )
        hit = QueryPlan(('?answer',), base,
                        soft=(('soft', 'label_role', '?event', 'actor', 'resident'),))
        rows = m.current.k.solve_partial(hit)
        self.assertTrue(rows)
        self.assertEqual(dict(rows[0].coverage)[hit.soft[0]], 'satisfied')
        self.assertIn('residents', m.current.display(rows[0].value))

        miss = QueryPlan(('?answer',), base,
                         soft=(('soft', 'label_role', '?event', 'actor', 'visitor'),))
        rows = m.current.k.solve_partial(miss)
        self.assertTrue(rows)
        self.assertEqual(dict(rows[0].coverage)[miss.soft[0]], 'violated')

        absent = QueryPlan(('?answer',), base,
                           soft=(('soft', 'label_role', '?event', 'instrument', 'banner'),))
        rows = m.current.k.solve_partial(absent)
        self.assertTrue(rows)
        self.assertEqual(dict(rows[0].coverage)[absent.soft[0]], 'unknown')

    def test_unresolved_description_answers_by_label_evidence(self):
        # The claim is perfectly comprehended (flee -> north) but the
        # question's actor description ('residents of Antioch') never
        # unifies with the claim's 'city's residents' entity.  Label
        # evidence bridges it in the native compiler (Phase 2).
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'During 1348 the disease reached Antioch. '
            'The residents of the city fled to the north.')
        d = m.decide('Where did the residents of Antioch flee to?')
        self.assertEqual(d.value, 'north')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_coordinated_soft_terms_are_partitioned(self):
        # A coordinated-event route must carry its soft label terms in
        # plan.soft, never inside hard constraints: a soft tuple in
        # constraints is executed as a hard relation and the whole
        # plan silently dies.  The ungrounded conjunct surface ('fan')
        # degrades to a soft label term; the grounded one ('book')
        # stays a hard reference.  Violated soft evidence (carried a
        # book/purse, not a fan) must still withhold the answer.
        from cemm_sapiens import Sapiens
        from cemm_sapiens.questions import Compiler
        m = Sapiens().read('Toni and Mary went to the park. '
                           'Mary carried a book. Toni carried a purse.')
        comp = Compiler(m.current)
        reqs = list(comp.compile('Who went to the park and carried the fan?'))
        coord = [r for r in reqs if any(len(t) == 3 and t[0] == 'event' and t[2] == 'carry'
                                        for t in r.plan.constraints)]
        self.assertTrue(coord)
        for r in coord:
            self.assertFalse(any(t and t[0] == 'soft' for t in r.plan.constraints))
        self.assertTrue(any(r.plan.soft for r in coord))
        self.assertEqual(m.decide('Who went to the park and carried the book?').value, 'Mary')
        self.assertIsNone(m.decide('Who went to the park and carried the fan?').value)

    def test_answer_port_substitution_by_witnessed_role(self):
        # The compiled answer port (item) is not carried by the
        # witnessed stay claim (location); the ladder retries the
        # answer on the witnessed locative role as a soft term.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The Panthers stayed at the San Jose Marriott.')
        d = m.decide("In what city's Marriott did the Panthers stay?")
        self.assertIn('San Jose', str(d.value))
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_onset_time_answer_on_item_port(self):
        # An onset-class operator witnessed with its time fill on
        # the item port answers a when-question through the
        # time->item substitution, while a proper place fill on
        # the same port does not.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The movement began in the mid-18th century.')
        d = m.decide('When did the movement begin?')
        self.assertEqual(d.value, 'mid-18th')
        self.assertIn(d.status, ('supported', 'hypothesis'))
        m2 = Sapiens().read(
            'The movement that would become The United Methodist Church '
            'began in England in the mid-18th century.')
        self.assertIsNone(m2.decide('When did the movement begin?').value)

    def test_modal_question_answers_hypothetical_claim(self):
        # A modal statement is witnessed as a hypothetical frame;
        # a modal question about it executes through the
        # frame+phase reading and answers as a hypothesis.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Protests may serve as propaganda.')
        d = m.decide('What may protests serve as?')
        self.assertEqual(d.value, 'propaganda')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_reported_embedded_question_route(self):
        # A reporting matrix in the question does not consume
        # the wh-phrase: the embedded predicate compiles with
        # its own subject and the wh slot.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Protests may serve as propaganda.')
        d = m.decide('Bedau notes that protests may serve as what purpose?')
        self.assertEqual(d.value, 'propaganda')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_descriptor_chain_actor_evidence(self):
        # Nested PP complements of the subject head are retained
        # as an ordered descriptor chain, and an embedded
        # question naming the complement nominal answers through
        # the chain's label evidence.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'The harmlessness of such illegal protests toward public '
            'policy goals may serve a propaganda purpose.')
        d = m.decide('Bedau notes that illegal protests towards public '
                     'policy may serve as what purpose?')
        self.assertEqual(d.value, 'propaganda')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_nominal_matrix_child_is_actual_but_belief_child_scoped(self):
        # A nominal matrix continuing the subject NP ("the
        # historical measure ... was its duty") asserts its
        # copular complement; an attitude matrix ("believes")
        # keeps the complement scoped hypothetical.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'The historical measure of a steam engine efficiency was its duty.')
        states = [c for c in m.current.claims if c.op == 'state']
        self.assertTrue(states)
        self.assertTrue(all(c.phase == 'actual' for c in states),
                        [(c.phase, dict(c.roles)) for c in states])
        m2 = Sapiens().read('Mia believes the box is heavy.')
        states2 = [c for c in m2.current.claims if c.op == 'state']
        self.assertTrue(states2)
        self.assertTrue(all(c.phase == 'hypothetical' for c in states2),
                        [(c.phase, dict(c.roles)) for c in states2])

    def test_chart_question_in_situ_wh(self):
        # Wh in situ compiles from the declarative chart frame:
        # the wh part's role becomes the answer slot.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The cat chased the mouse.')
        d = m.decide('The cat chased what?')
        self.assertEqual(d.value, 'mouse')
        self.assertIn(d.status, ('supported', 'hypothesis'))
        m2 = Sapiens().read('Greta kept coins in her right pocket.')
        d2 = m2.decide('Greta kept coins in what?')
        self.assertIn('pocket', str(d2.value))
        self.assertIn(d2.status, ('supported', 'hypothesis'))

    def test_chart_question_after_preposition(self):
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Some boxes are inlaid with mother-of-pearl objects.')
        d = m.decide('Some boxes are inlaid with what objects?')
        self.assertEqual(d.value, 'mother-of-pearl objects')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_chart_question_by_agent(self):
        from cemm_sapiens import Sapiens
        m = Sapiens().read('The miniseries was based on a novel by Alex Haley.')
        d = m.decide('The miniseries was based on a novel by what author?')
        self.assertEqual(d.value, 'Alex Haley')
        self.assertIn(d.status, ('supported', 'hypothesis'))

    def test_chart_question_wh_outside_retained_parts(self):
        # The wh phrase head may be trimmed from the frame's
        # retained parts (subject-span trimming drops the
        # wh-modifier part); the slot falls back to the first
        # retained part at or after the wh token.
        from cemm_sapiens import Sapiens
        from cemm_sapiens.questions import Compiler
        m = Sapiens().read('The halftime performer headlined the Super Bowl.')
        comp = Compiler(m.current)
        plans = list(comp._chart_question(
            'What halftime performer previously headlined Super Bowl?'))
        self.assertTrue(plans)
        self.assertTrue(any(
            len(t) == 4 and t[2] == 'actor' and t[3] == '?answer'
            for r in plans for t in r.plan.constraints))

    def test_possessor_chain_labels_do_not_block_hypothesis(self):
        # Possessor-chain label terms describe provenance of the
        # bound referent (the museum collection behind the
        # boxes); their violation or absence does not block a
        # hypothesis whose hard core executed.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Some museum boxes are inlaid with '
                           'mother-of-pearl objects.')
        d = m.decide("Some of the museum's collection of Korean boxes "
                     "are inlaid with what objects?")
        self.assertEqual(d.value, 'mother-of-pearl objects')
        self.assertEqual(d.status, 'hypothesis')

    def test_later_evidence_revalues_earlier_candidates(self):
        # A later independent sentence corroborating one rival
        # reading of an earlier ambiguous sentence raises that
        # candidate's stored quality (and only that candidate's):
        # uncertainty actively drives learning, retrospectively.
        from cemm_sapiens import Sapiens
        m = Sapiens()
        m.read('A Lion was awakened from sleep by a Mouse running '
               'over his face.')
        def _quality(suffix):
            for exp in m.language.exposures.values():
                for cand in exp.get('candidates', []):
                    if str(cand.get('interpretation', '')).endswith(suffix):
                        return cand.get('quality', 0.)
            return None
        before = _quality(':h0')
        self.assertIsNotNone(before)
        self.assertIsNotNone(_quality(':h1'))
        rival_before = _quality(':h1')
        m.read('The Mouse awakened the Lion.')
        self.assertGreater(_quality(':h0'), before)
        self.assertEqual(_quality(':h1'), rival_before)

    def test_unknown_operator_accumulates_cross_episode_evidence(self):
        # Two independent transfer episodes with a novel verb
        # give it graded operator evidence: its posterior gains
        # the known transfer meaning from shared consequences,
        # without any lesson naming the verb.
        from cemm_sapiens import Sapiens
        m = Sapiens()
        m.read('Mia gave the book to Ana.')
        m.read('Ana kept the book.')
        m.read('Mia glipped the cup to Leo.')
        m.read('Leo kept the cup.')
        m.read('Ana glipped the cup to Mia.')
        m.read('Mia kept the cup.')
        meanings = dict(m.language.probable_operator_meanings('glipped'))
        self.assertIn('give', meanings)
        self.assertGreater(meanings['give'], meanings.get('glipped', 0.))
        # The learned alignment is executable: the known verb
        # addresses the novel verb's events in the kernel.
        d = m.decide('Who gave the cup to Leo?')
        self.assertEqual(d.value, 'Mia')

    def test_possessive_owner_span_stays_inside_nominal(self):
        # A possessive pronoun keeps its owner span inside one
        # nominal constituent: intervening clause material before
        # an interrogative placeholder leaves it a standalone
        # participant, while an intervening intensifier before a
        # descriptive modifier stays inside the nominal.
        from cemm_sapiens import Sapiens
        lex = Sapiens().language.lexicon
        def parts(text):
            return lex.parts(lex.chunks(text)[0])
        predicative = parts('her just what any other goose would be')
        self.assertEqual(predicative[0].word.form, 'her')
        self.assertIsNone(predicative[0].owner)
        placeholder = next(p for p in predicative
                           if p.word.has('interrogative'))
        self.assertIsNone(placeholder.owner)
        delimited = parts('her, golden goose')
        self.assertEqual(delimited[0].word.form, 'her')
        self.assertIsNone(delimited[0].owner)
        possessed = parts('her very golden goose')
        self.assertEqual(len(possessed), 1)
        self.assertEqual(possessed[0].word.form, 'goose')
        self.assertEqual([m.form for m in possessed[0].mods], ['golden'])
        self.assertEqual(possessed[0].owner.form, 'her')

    def test_tied_root_prefers_attested_lead_relative(self):
        # When morphology ties, the highest-ranked reversal is
        # the lead: an attested lexeme prefix-related to it
        # resolves the form even if other attested variants
        # (plurals) exist.  Unattested ties keep current forms.
        from cemm_sapiens import Sapiens
        lang = Sapiens().language
        self.assertEqual(lang.lemma('watering'), 'water')
        self.assertEqual(lang.lemma('stamping'), 'stamp')
        self.assertEqual(lang.lemma('walking'), 'walk')
        self.assertEqual(lang.lemma('gnawed'), 'gnawe')
        self.assertEqual(lang.lemma('killed'), 'killed')

    def test_later_base_form_attests_earlier_stem(self):
        # A base form encountered in later independent text is
        # discourse attestation for the earlier past form's stem:
        # the earlier claim recanonicalizes to the encountered
        # base, and retracting that episode withdraws it.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Mia gnawed the rope.')
        self.assertEqual(m.language.lemma('gnawed'), 'gnawe')
        m.read('Mia will gnaw the rope.', source='base-episode')
        self.assertEqual(m.language.lemma('gnawed'), 'gnaw')
        self.assertIn('gnaw', {c.op for c in m.current.claims})
        m.retract('base-episode')
        self.assertEqual(m.language.lemma('gnawed'), 'gnawe')

    def test_participial_actor_phrase_is_event_typed(self):
        # A participial phrase used as an actor surface is an event
        # description, not a discourse referent: its entity carries
        # the event type so pronoun binding/focus skip it as a person.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'He killed the Goose, and cutting her open, found her '
            'just what any other goose would be.')
        v = m.current
        actors = {x for c in v.claims if c.op == 'open'
                  for r, x in c.roles if r == 'actor'}
        self.assertTrue(actors)
        self.assertTrue(all('event' in v.k.entities[x].types
                            for x in actors if x in v.k.entities))

    def test_embedded_modal_does_not_set_matrix_phase(self):
        # A future/modal token inside an embedded predicative
        # clause does not make the matrix event intended: the
        # matrix finding is executed, so a direct question about
        # what was found is answered.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'He killed the Goose, and cutting her open, found her '
            'just what any other goose would be.')
        finds = [c for c in m.current.claims if c.op == 'find']
        self.assertTrue(finds)
        self.assertTrue(all(c.phase not in ('intended', 'hypothetical')
                            for c in finds))
        self.assertEqual(m.decide('What did he find?').value, 'other goose')

    def test_fortune_purpose_actualizes_without_opportunity(self):
        # The fortune host actualizes its purpose complement in
        # curriculum data (purpose_wrapper actualizers), so the
        # possession is an actual event; an opportunity host does
        # not, and the complement stays attempted.
        from cemm_sapiens import Sapiens
        lucky = Sapiens().read(
            'A man had the good fortune to possess a Goose.')
        possess = [c for c in lucky.current.claims if c.op == 'possess']
        self.assertTrue(possess)
        self.assertTrue(all(c.phase == 'actual' for c in possess))
        self.assertEqual(lucky.decide('Who possessed the goose?').value,
                         'man')
        opportunistic = Sapiens().read(
            'A man had the opportunity to possess a Goose.')
        possess = [c for c in opportunistic.current.claims
                   if c.op == 'possess']
        self.assertTrue(possess)
        self.assertTrue(all(c.phase == 'attempted' for c in possess))
        self.assertIsNone(
            opportunistic.decide('Who possessed the goose?').value)

    def test_relative_reconstruction_keeps_coordinated_object(self):
        # Reconstructing the matrix clause around a parenthetic
        # relative must not re-segment the intact subject clause:
        # a coordinated nominal object stays one object span with
        # its possessor, instead of severing at the conjunction.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Hare one day ridiculed the short feet and slow pace '
            'of the Tortoise, who replied, laughing.')
        rid = [c for c in m.current.claims if c.op == 'ridicule']
        self.assertTrue(rid)
        v = m.current
        self.assertTrue(any(
            'pace' in v.labels.get(dict(c.roles).get('item'), '')
            for c in rid))
        self.assertTrue(any(
            v.labels.get(x, '') == 'Tortoise'
            for c in rid for r, x in c.roles
            if 'possessor' in r))
        # The possessor chain on the ridiculed attributes bears the
        # label evidence for the ridiculed party in soft execution.
        self.assertEqual(
            m.decide('Who ridiculed the Tortoise?').value, 'Hare')

    def test_inside_location_evidence_borne_by_target_port(self):
        # A finding witnessed with the opened container on its
        # target port satisfies soft location evidence for an
        # "inside" question: the location label matches through
        # the spatial port family, and the unevidenced relation
        # qualifier does not block a satisfied location.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A certain man had the good fortune to possess a Goose '
            'that laid him a Golden Egg every day. But dissatisfied '
            'with so slow an income, and thinking to seize the whole '
            'treasure at once, he killed the Goose, and cutting her '
            'open, found her just what any other goose would be.')
        d = m.decide('What did the man find inside the goose?')
        self.assertEqual(d.value, 'other goose')

    def test_temporal_pp_is_not_a_particle_port(self):
        # A verb-particle-shaped marker governing a temporal nominal
        # ("in the end") is a temporal adjunct, not a phrasal
        # particle: no compiled plan carries a particle term for it.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Crow, having stolen a bit of flesh, perched in a '
            'tree, and held it in her beak. A Fox, seeing her, '
            'longed to possess himself of the flesh, and by a wily '
            'stratagem succeeded. This he said deceitfully. But '
            'the Crow, all her vanity aroused by the cunning '
            'flattery, and anxious to refute the reflection cast '
            'upon her voice, set up a loud caw, and dropped the '
            'flesh. The Fox quickly picked it up.')
        from cemm_sapiens.questions import Compiler
        plans = list(Compiler(m.current).compile(
            'Who got the flesh in the end?'))
        self.assertTrue(plans)
        self.assertTrue(all(
            not any(t[0] == 'role' and t[2] == 'particle'
                    for t in r.plan.constraints)
            for r in plans))

    def test_wanting_verb_does_not_steal_subject(self):
        # In "What did the fox long to possess?" the subject span
        # contains the wanting verb before the infinitive head: the
        # proposal actor is the nominal before that verb, not the
        # verb token itself.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Crow, having stolen a bit of flesh, perched in a '
            'tree, and held it in her beak. A Fox, seeing her, '
            'longed to possess himself of the flesh, and by a wily '
            'stratagem succeeded.')
        proposals = m.language.questions(
            'What did the fox long to possess?')
        self.assertTrue(proposals)
        self.assertEqual(dict(proposals[0].roles).get('actor'), 'fox')
        self.assertEqual(
            m.decide('What did the fox long to possess?').value, 'flesh')

    def test_think_frame_plan_has_no_duplicate_item_port(self):
        # An attitude frame's overt item is its embedded content,
        # not an entity filler: the intended-frame plan must not
        # bind the item port to both the overt embedded subject
        # and the answer.
        from cemm_sapiens import Sapiens
        from cemm_sapiens.questions import Compiler
        m = Sapiens().read(
            'A Maid was carrying her pail of milk to the '
            'farm-house, when she fell a-musing. "The money for '
            'which this milk will be sold will buy at least three '
            'hundred eggs."')
        plans = list(Compiler(m.current).compile(
            'What did the maid think the money from the milk '
            'would buy?'))
        for r in plans:
            items = [t[3] for t in r.plan.constraints
                     if len(t) == 4 and t[0] == 'frame_role'
                     and t[2] == 'item']
            self.assertLessEqual(len(items), 1, r.plan.constraints)

    def test_relative_clause_does_not_steal_matrix_subject(self):
        # The subject span of the matrix predicate contains a
        # relative clause with its own finite predicate: the
        # matrix subject is the nominal before the relative
        # clause, not the relative predicate token.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            '"The money for which this milk will be sold will buy '
            'at least three hundred eggs."')
        buys = [c for c in m.current.claims if c.op == 'buy']
        self.assertTrue(buys)
        v = m.current
        self.assertTrue(any(
            v.labels.get(dict(c.roles).get('actor'), '') == 'money'
            for c in buys))

    def test_quote_records_link_to_speech_parent(self):
        # Quoted records following a speech claim link as its
        # content children, so the quoted consideration frame is
        # addressable through the speaker's content edge.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Crow, having stolen a bit of flesh, perched in a '
            'tree, and held it in her beak. A Fox, seeing her, '
            'longed to possess himself of the flesh. "How handsome '
            'is the Crow," he exclaimed, "in the beauty of her '
            'shape! Oh, if her voice were only equal to her '
            'beauty, she would deservedly be considered the Queen '
            'of Birds!"')
        v = m.current
        links = [(l.parent, l.child)
                 for l in getattr(v.k, 'content_links', ())]
        self.assertTrue(links)
        preds = {(v.k._event_index.get(p.removeprefix('frame:')).operator,
                  v.k._event_index.get(c.removeprefix('frame:')).operator)
                 for p, c in links
                 if v.k._event_index.get(p.removeprefix('frame:'))
                 and v.k._event_index.get(c.removeprefix('frame:'))}
        self.assertTrue(any(child == 'considere'
                            for _, child in preds))

    def test_copular_content_question_answers_child_item(self):
        # "What would the crow be?" over a speech parent asks for
        # the predicate nominal inside the quoted content frame,
        # not for a child predicate name.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Crow, having stolen a bit of flesh, perched in a '
            'tree, and held it in her beak. A Fox, seeing her, '
            'longed to possess himself of the flesh. "How handsome '
            'is the Crow," he exclaimed, "in the beauty of her '
            'shape! Oh, if her voice were only equal to her '
            'beauty, she would deservedly be considered the Queen '
            'of Birds!"')
        self.assertEqual(
            m.decide('What did the fox say the crow would be if '
                     'her voice equaled her beauty?').value,
            'Queen of Birds')

    def test_adjunct_infinitive_attaches_as_purpose(self):
        # An adjectival infinitive adjunct ("anxious to refute...")
        # before the matrix predicate attaches as that predicate's
        # purpose, so a why-question resolves through purpose_of.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Crow, having stolen a bit of flesh, perched in a '
            'tree, and held it in her beak. A Fox, seeing her, '
            'longed to possess himself of the flesh. "How handsome '
            'is the Crow," he exclaimed. But the Crow, all her '
            'vanity aroused by the cunning flattery, and anxious '
            'to refute the reflection cast upon her voice, set up '
            'a loud caw, and dropped the flesh.')
        self.assertEqual(
            m.decide('Why did the crow set up a loud caw?').value,
            'refute voice')

    def test_thinking_adjunct_attaches_as_purpose(self):
        # A participle infinitive adjunct ("thinking to seize...")
        # before the matrix predicate attaches as its purpose even
        # when the adjunct's carried actor surface garbles, so the
        # why-question resolves through purpose_of.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A certain man had the good fortune to possess a Goose '
            'that laid him a Golden Egg every day. But '
            'dissatisfied with so slow an income, and thinking to '
            'seize the whole treasure at once, he killed the '
            'Goose.')
        self.assertEqual(
            m.decide('Why did the man kill the goose?').value,
            'seize treasure')

    def test_following_purpose_clause_attaches_backwards(self):
        # A following purpose clause ("that mice, being warned ...,
        # might run away") attaches its head as the purpose of the
        # preceding matrix claim, surviving productive joins.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'The Mice summoned a council to decide how they might '
            'best devise means for obtaining notice of the '
            'approach of their great enemy the Cat. Among the many '
            'plans devised, the one that found most favor was the '
            'proposal to tie a bell to the neck of the Cat, that '
            'the mice, being warned by the sound of the tinkling, '
            'might run away and hide themselves in their holes.')
        self.assertEqual(
            m.decide('Why did the mice want to tie a bell to the '
                     'cat?').value, 'run away')

    def test_musing_quote_answers_think_question(self):
        # "fell a-musing" keeps its subject (the maid, not the
        # finite fall verb), the quoted buying links under it as
        # content, and the think question resolves through it.
        from cemm_sapiens import Sapiens
        m = Sapiens().read(
            'A Maid was carrying her pail of milk to the '
            'farm-house, when she fell a-musing. "The money for '
            'which this milk will be sold will buy at least three '
            'hundred eggs. The eggs, allowing for all mishaps, '
            'will produce two hundred and fifty chickens."')
        musings = [c for c in m.current.claims
                   if c.op in ('a-musing', 'fall')]
        self.assertTrue(musings)
        v = m.current
        self.assertTrue(any(
            v.labels.get(dict(c.roles).get('actor'), '') == 'Maid'
            for c in musings))
        self.assertEqual(
            m.decide('What did the maid think the money from the '
                     'milk would buy?').value,
            'eggs')
        self.assertEqual(
            m.decide('What did the maid think the eggs would '
                     'produce?').value, 'chickens')

    def test_degradable_surface_boundaries(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.questions import Compiler
        from cemm_sapiens.nested import degradable_surface
        m = Sapiens().read('Erin Bailey carried a basket.')
        comp = Compiler(m.current)
        # Structural question vocabulary degrades.
        self.assertTrue(degradable_surface(comp, 'name'))
        self.assertTrue(degradable_surface(comp, 'year'))
        # Proper referents (full and bare first name) never degrade.
        self.assertFalse(degradable_surface(comp, 'Erin'))
        self.assertFalse(degradable_surface(comp, 'Bailey'))
        # Referential/particle/color surfaces never degrade.
        self.assertFalse(degradable_surface(comp, 'her'))
        self.assertFalse(degradable_surface(comp, 'on'))
        self.assertFalse(degradable_surface(comp, 'blue'))
        self.assertFalse(degradable_surface(comp, 'pears'))

    def test_two_quantities_carry_owned_tuples(self):
        # FDD-1R probe: both measured parts decode in one claim.  Flat
        # fields used to collide (last-wins amount '3' paired with
        # first-wins unit 'meters'); tuples must retain each amount
        # with its own unit and owning native role, in source order.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Mia cut a rope 5 meters long and a ribbon '
                           '3 kilograms.')
        claim = m.current.claims[0]
        self.assertEqual(claim.quantities,
                         (('item', '5', 'meters'),
                          ('item', '3', 'kilograms')))
        self.assertEqual(claim.attributes, (('item', 'long'),))
        roles = dict(claim.roles)
        # Flat compatibility fields derive from the first quantity.
        self.assertEqual(m.current.display(roles['amount']), '5')
        self.assertEqual(m.current.display(roles['unit']), 'meters')
        frame = m.current.k.frames['frame:' + claim.uid]
        self.assertEqual(frame.quantities, claim.quantities)
        self.assertEqual(frame.attributes, claim.attributes)

    def test_two_quantities_write_owned_fluent(self):
        # FDD-3R probe (see test_two_quantities_carry_owned_tuples):
        # the one-claim text decodes both tuples but only one 'item'
        # filler (rope; 'ribbon' never becomes an entity), and before
        # FDD-3R only the first quantity reached the kernel.  The
        # two-sentence form decodes both subjects distinctly, one
        # tuple per claim.  Assert at kernel level, not decide tier.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Mia cut a rope 5 meters long and a ribbon '
                           '3 kilograms.')
        claim = m.current.claims[0]
        item = dict(claim.roles)['item']
        fluents = {(q.dimension, q.unit, q.value): q
                   for q in m.current.k.quantities}
        self.assertEqual(set(fluents),
                         {('meter', 'meter', 5.),
                          ('kilogram', 'kilogram', 3.)})
        for q in fluents.values():
            self.assertEqual(q.subject, item)
            self.assertEqual(q.event, claim.uid)
            self.assertEqual(q.role, 'item')
        m = Sapiens().read('Mia cut a rope 5 meters long. '
                           'Mia cut a ribbon 3 kilograms.')
        by_dim = {q.dimension: q for q in m.current.k.quantities}
        self.assertEqual(set(by_dim), {'meter', 'kilogram'})
        rope_q, ribbon_q = by_dim['meter'], by_dim['kilogram']
        self.assertEqual(m.current.display(rope_q.subject), 'rope')
        self.assertEqual((rope_q.unit, rope_q.value), ('meter', 5.))
        self.assertEqual(m.current.display(ribbon_q.subject), 'ribbon')
        self.assertEqual((ribbon_q.unit, ribbon_q.value), ('kilogram', 3.))
        self.assertEqual((rope_q.event, rope_q.role),
                         (m.current.claims[0].uid, 'item'))
        self.assertEqual((ribbon_q.event, ribbon_q.role),
                         (m.current.claims[1].uid, 'item'))
        self.assertNotEqual(rope_q.event, ribbon_q.event)

    def test_shade_bearers_come_from_tuples(self):
        # FDD-1R probe: two shaded parts in one claim used to collapse
        # to the last shade (green/desk) only.  Each shade tuple must
        # write its color onto its owning role's filler.
        from cemm_sapiens import Sapiens
        m = Sapiens().read('Mia put the red cup beside the green desk.')
        claim = m.current.claims[0]
        self.assertEqual(claim.shades,
                         (('item', 'red'), ('location', 'green')))
        colors = {(m.current.display(s.subject), m.current.display(s.value))
                  for s in m.current.k.states
                  if s.relation.split('::')[-1] == 'color'}
        self.assertEqual(colors, {('cup', 'red'), ('desk', 'green')})

    def test_arguments_filter_single_witness(self):
        # FDD-2R: nested.arguments enumerates the product of per-role
        # descriptions() candidates.  Two same-head cups (Mia's on the
        # desk, Erin's on the table) make the cross combination
        # (Erin's cup, desk) a candidate, but no single claim witnesses
        # it in those roles.  Only jointly witnessed combinations are
        # yielded; when no combination is witnessed the unfiltered
        # product is the fallback (never worse than today).
        from cemm_sapiens import Sapiens
        from cemm_sapiens.questions import Compiler
        from cemm_sapiens.nested import arguments
        m = Sapiens().read('Mia put a cup on the desk. '
                           'Erin put a cup on the table.')
        mia_cup = dict(m.current.claims[0].roles)['item']
        erin_cup = dict(m.current.claims[1].roles)['item']
        self.assertNotEqual(mia_cup, erin_cup)
        comp = Compiler(m.current)
        combos = list(arguments(comp, 'put',
                                {'actor': '?answer', 'item': 'cup',
                                 'location': 'desk'}, '?event'))
        items = {t[3] for _, terms in combos for t in terms
                 if len(t) == 4 and t[2] == 'item'}
        self.assertEqual(items, {mia_cup})
        # No single claim witnesses Mia + any cup + table: the filter
        # must fall back to the unfiltered product.
        fallback = list(arguments(comp, 'put',
                                  {'actor': 'Mia', 'item': 'cup',
                                   'location': 'table'}, '?event'))
        self.assertEqual(len(fallback), 2)
        self.assertEqual(m.decide('Who put the cup on the desk?').value,
                         'Mia')

    def test_soft_coverage_tier_shared(self):
        # FDD-4R: one coverage tier shared by decide surfacing and
        # the funnel audit.  Synthetic coverage rows replicate the
        # former decision._soft_ok_row outcomes:
        # (1) satisfied + violated non-answer label -> ok;
        # (2) violated-only label -> not ok;
        # (3) unknown descriptor on a non-participant role -> not ok;
        # (4) possessor-chain label violated-only -> ok (never blocks).
        from types import SimpleNamespace
        from cemm_sapiens.logic import soft_coverage_ok
        def L(role, token):
            return ('soft', 'label_role', '?event', role, token)
        def cov(*pairs):
            return SimpleNamespace(coverage=tuple(pairs)).coverage
        self.assertTrue(soft_coverage_ok(cov(
            (L('item', 'basket'), 'satisfied'),
            (L('location', 'shelf'), 'violated'))))
        self.assertFalse(soft_coverage_ok(cov(
            (L('item', 'basket'), 'violated'))))
        self.assertFalse(soft_coverage_ok(cov(
            (L('location_attribute', 'green'), 'unknown'))))
        self.assertTrue(soft_coverage_ok(cov(
            (L('possessor', 'collection'), 'violated'))))
        self.assertFalse(soft_coverage_ok(()))
        # A descriptor-tagged violated token blocks even beside a
        # satisfied label (the blue-basket case) when the caller
        # supplies the descriptor predicate.
        self.assertFalse(soft_coverage_ok(cov(
            (L('item', 'basket'), 'satisfied'),
            (L('item', 'blue'), 'violated')),
            descriptor_token=lambda t: t == 'blue'))


class ProjectionEvidence(TestCase):
    def test_condition_once_without_erasing_rival(self):
        from cemm_sapiens.open_model import execution_support
        values=[Option(s,0.,.7,'binding',(),(0,)) for s in ('p','q')]
        a,b=execution_support(values,'p',1.,[2])
        self.assertEqual(a.support,.7)
        self.assertLess(b.support,a.support)
        self.assertGreater(b.support,0.)
        self.assertEqual(execution_support(values,'p',0.,[2]),values)
        self.assertGreater(execution_support(values,'p',.4,[2])[1].support,b.support)
        self.assertEqual(execution_support(values,None,1.,[2]),values)
