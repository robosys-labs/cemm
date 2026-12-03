"""Partial role structures guide attention without establishing facts."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode, Var
from cemm_grounded.meaning_search import activate_source, addressed_roles
from cemm_grounded.grounding import constraints


def read(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s


def chart(s,i=-1):return s.inspect()['units'][i]['source_activation']

def is_positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class RoleAttentionFrontier(unittest.TestCase):
    def test_open_roles_are_native_and_not_assertions(self):
        with Engine(diagnostics=False) as e:
            s=read(e,'A child eats and drinks in a room.')
            terms=chart(s)['role_frontier']['terms']
            self.assertEqual({t['frame'] for t in terms},{'eat','drink'})
            for t in terms:
                n=decode(t['meaning']);self.assertTrue(constraints(e.w,n))
                self.assertEqual(dict(n.roles)['subject'].name,'child')
                self.assertIsInstance(dict(n.roles)['object'],Var)
                self.assertIn('object',t['open_roles']);self.assertTrue(t['scope_open'])
                self.assertFalse(t['asserted']);self.assertTrue(t['deferred'])
            self.assertFalse(is_positive(s.converse('Does a child eat food?')))
            self.assertFalse(e.w.events)

    def test_partial_source_roles_drive_spreading_before_next_proposal(self):
        with Engine(diagnostics=False) as e:
            s=read(e,'A child opens a box under a table. A child daxes a box.')
            first=s.inspect()['units'][0]
            self.assertFalse(any(a['provider']=='native_graph' for a in first['alternatives']))
            p=chart(s)['operation_predictions'];frames={a['frame']:a for a in p['alternatives']}
            self.assertIn('close',frames);self.assertGreater(frames['close']['spread_activation'],0.)
            self.assertTrue(p['unknown_alternative']);self.assertFalse(is_positive(s.converse('Does a child close a box?')))
            # Unresolved modal/negative scope cannot supply the independent role reinforcement.
            for source in ('A child might open a box under a table.', 'A child does not open a box under a table.'):
                other=read(e,source+' A child daxes a box.')
                self.assertFalse(any(a['frame']=='close' for a in chart(other)['operation_predictions']['alternatives']),source)
            self.assertFalse(e.w.events)

    def test_modal_role_familiarity_reuse_and_durable_lesson(self):
        with Engine(diagnostics=False) as e:
            s=read(e,'A person can build norvel in a territory. A child had norvel.')
            terms=chart(s,0)['role_frontier']['terms'];self.assertTrue(terms)
            self.assertEqual(decode(terms[0]['scoped_meaning']).predicate,'modal_unspecified')
            self.assertFalse(is_positive(s.converse('Does a person build norvel?')))
            q='Did the child have norvel?'
            self.assertTrue(is_positive(s.converse(q)))
            self.assertEqual(s.converse(q)['evidence_level'],'partial_agreement')
            self.assertTrue(any(n['surface']=='norvel' and n.get('activation_sources') for n in s.learning_needs()))
            lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}]);self.assertEqual(len(lesson['categories']),1)
            self.assertEqual(s.converse(q)['evidence_level'],'closed_agreement')
            e.withdraw(lesson['categories'][0]['step'])
            self.assertEqual(s.converse(q)['evidence_level'],'partial_agreement')
            self.assertFalse(e.w.events)

    def test_truncated_role_domain_supplies_no_independent_evidence(self):
        with Engine(diagnostics=False) as e:
            chart=activate_source(e.w,'A child opens a box and closes a container.',role_limit=1)
            self.assertTrue(chart['role_frontier']['exhausted'])
            self.assertFalse(list(addressed_roles(chart)))
            self.assertFalse(e.w.events)
