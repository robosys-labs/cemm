"""Semantic integrity of source-conditioned native role closure."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import constraints
from cemm_grounded.model import decode


def read(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text)
    return s


def positive(a):
    return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class JointActivation(unittest.TestCase):
    def test_conditional_source_group_and_temporal_boundary(self):
        with Engine(diagnostics=False) as e:
            s=read(e,'A person blarked three norvels. They lived with a child in a room.')
            q='Where did the norvels live?'
            a=s.converse(q)
            self.assertTrue(positive(a))
            self.assertFalse(a['support_verified'])
            self.assertTrue(a['reference_dependencies'])
            self.assertFalse(positive(s.ask(q)))
            self.assertFalse(positive(s.converse('Where do the norvels live?')))
            self.assertFalse(positive(s.converse('Where did norvels live?')))
            self.assertFalse(positive(s.converse('Did a norvel live in a room?')))
            self.assertFalse(e.w.events)
            # Subsequent competing introductions reopen the address.
            s.append('A person blarked two norvels.')
            self.assertFalse(positive(s.converse(q)))

    def test_nonasserting_scope_and_partial_coordination(self):
        with Engine(diagnostics=False) as e:
            s=read(e,'A kennel is a room. Dogs live, eat, and flarn inside these rooms.')
            joint=s.inspect()['units'][1]['source_activation']['joint']
            self.assertTrue(joint['alternatives'])
            for a in joint['alternatives']:
                self.assertTrue(constraints(e.w,decode(a['meaning'])))
                self.assertFalse(a['asserted'])
                self.assertTrue(any(o['open_roles'] for o in a['operations']))
                self.assertTrue(a['deferred'])
            self.assertFalse(positive(s.converse('Where do dogs live?')))
            self.assertFalse(e.w.events)
            for source in ('A person blarked three norvels. They did not live with a child in a room.',
                           'A person blarked three norvels. They might live with a child in a room.',
                           'A person did not blark three norvels. They lived with a child in a room.',
                           'A person blarked three norvels. A person blarked two flarns. They lived with a child in a room.'):
                self.assertFalse(positive(read(e,source).converse('Where did the norvels live?')),source)
