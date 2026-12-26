import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.continuity import _guard, _separate, build
from cemm_sapiens.joint import Reading


class IdentityAtoms(unittest.TestCase):
    def test_disjoint_marginalization(self):
        weights = {'actor': {'x': 1., 'y': 1.}, 'item': {'x': 1., 'z': 1.}}
        _separate(weights, ('item',))
        self.assertEqual(weights['actor'], {'x': 1., 'y': 2.})
        self.assertEqual(weights['item'], {'x': 1., 'z': 2.})

    def test_pending_mass_and_duplicate_branches(self):
        live = Reading((('actor', 'x'),))
        open_ = Reading((('actor', 'y'),), pending=frozenset(['test']))
        denied = Reading((('actor', 'z'),), opposed=frozenset(['test']))
        priors = {'x': 1., 'y': 3., 'z': 8.}
        self.assertEqual(_guard((live, open_, denied, live), 'actor', priors),
                         (('x', .25),))
        self.assertEqual(_guard((open_, denied), 'actor', priors), ())


class Continuity(unittest.TestCase):
    def posterior(self, system, op, role='actor'):
        view = system.current
        claim, = [c for c in view.claims if c.op == op]
        table = build(view)
        if hasattr(view, 'identity_domains'):
            self.assertEqual(table, view.identity_domains)
        return {view.display(x): w for x, w in table[claim.uid][role]}

    def test_later_evidence_reweights_chain_then_withdrawal_restores_tie(self):
        s = Sapiens().read('Ada met Jo. She laughed and smiled.', source='meeting')
        tied = {'Ada': .5, 'Jo': .5}
        self.assertEqual(self.posterior(s, 'laugh'), tied)
        s.read('Ada is a girl.', source='description')
        for op in ('laugh', 'smile'):
            result = self.posterior(s, op)
            self.assertGreater(result['Ada'], result['Jo'])
            self.assertGreater(result['Jo'], 0)
        s.retract('description')
        for op in ('laugh', 'smile'):
            self.assertEqual(self.posterior(s, op), tied)
        s.read('Ada is a boy.', source='correction')
        self.assertEqual(self.posterior(s, 'smile'), {'Jo': 1.})

    def test_uniquely_grounded_agreement_is_live_evidence_not_self_corroboration(self):
        s = Sapiens(learning=False)
        s.read('Mara arrived.', source='mara')
        s.read('She laughed.', source='agreement')
        s.read('Luca arrived.', source='luca')
        s.read('Later she waved.', source='target')
        self.assertEqual(self.posterior(s, 'laugh'), {'Mara': 1.})
        self.assertEqual(self.posterior(s, 'wave'),
                         {'Mara': 4/7, 'Luca': 3/7})
        s.retract('agreement')
        self.assertEqual(self.posterior(s, 'wave'), {'Luca': .5, 'Mara': .5})

    def test_denial_and_future_introduction_cannot_supply_identity(self):
        s = Sapiens().read('Ada met Jo. She smiled. Ada was not a girl. Mia laughed.')
        self.assertEqual(self.posterior(s, 'smile'), {'Ada': .5, 'Jo': .5})

    def test_later_named_interaction_changes_prior_link_without_merging(self):
        s = Sapiens().read('Ada met Jo. She thanked Mia.', source='first')
        tied = self.posterior(s, 'thank')
        s.read('Jo thanked Mia.', source='interaction')
        meeting, ambiguous, later = s.current.claims
        jo = dict(meeting.roles)['item']
        trace = {}
        weights = dict(build(s.current, trace=trace)[ambiguous.uid]['actor'])
        self.assertEqual(trace[ambiguous.uid, 'actor', jo], (later.uid.partition('.')[0],))
        self.assertGreater(weights[jo], tied['Jo'])
        self.assertLess(weights[jo], 1.)
        s.retract('interaction')
        self.assertEqual(self.posterior(s, 'thank'), tied)

    def test_context_preserves_distinct_nominal_mentions(self):
        s = Sapiens().read('Ada took a cup. Jo took a cup. Ada held the cup.')
        v = s.current
        a, b, c = v.claims
        cups = [dict(t.roles)['item'] for t in (a, b)]
        mention = dict(c.roles)['item']
        prior = v.k.bindings[mention]
        d = dict(build(v)[c.uid]['item'])
        self.assertEqual(set(d), set(cups))
        self.assertGreater(d[cups[0]], d[cups[1]])
        self.assertGreater(d[cups[1]], 0)
        self.assertEqual(v.k.bindings[mention], prior)
        self.assertEqual(dict(v.claims[-1].roles)['item'], mention)

    def test_object_antecedents_reopened(self):
        s = Sapiens().read('A stone fell. A cup broke. Jo held it.')
        self.assertEqual(self.posterior(s, 'hold', 'item'),
                         {'cup': .75, 'stone': .25})

    def test_reflexive_and_non_reflexive_roles(self):
        s = Sapiens().read('The girl saw herself.')
        self.assertEqual(self.posterior(s, 'see', 'item'), self.posterior(s, 'see'))
        s = Sapiens().read('Ada met Jo. Ada thanked her.')
        self.assertEqual(self.posterior(s, 'thank', 'item'), {'Jo': 1.})

    def test_cross_role_and_inherited_constraints_survive_marginalization(self):
        v = Sapiens().read('Ada met Jo. She thanked her. She laughed and smiled.').current
        _, thanks, laugh, smile = v.claims
        relations = {}
        domains = build(v, relations=relations)
        self.assertEqual(domains[thanks.uid]['actor'], domains[thanks.uid]['item'])
        self.assertEqual(relations[thanks.uid, 'item'], ('distinct', 'actor'))
        self.assertEqual(relations[smile.uid, 'actor'], ('inherits', laugh.uid))
        v = Sapiens().read('The girl saw herself.').current
        relations = {}
        build(v, relations=relations)
        self.assertEqual(relations[v.claims[0].uid, 'item'], ('same', 'actor'))

    def test_guard_revision_does_not_create_a_fact(self):
        s = Sapiens()
        s.teach_transition('carry', requires=[('owner', 'item', 'actor')],
                           effects=[('carrier', 'item', 'actor')], source='rule')
        s.observe('box', 'owner', 'Ada', source='observation')
        s.read('Ada smiled. Mia laughed. She carried the box.', source='report')
        self.assertEqual(self.posterior(s, 'carry'), {'Ada': 1.})
        s.retract('observation')
        self.assertEqual(self.posterior(s, 'carry'), {})
        self.assertFalse(any(r.relation == 'carrier' for r in s.current.k.states))
