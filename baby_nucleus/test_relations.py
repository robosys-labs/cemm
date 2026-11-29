import unittest
from baby_nucleus.model import Mention, Frame, Reading, Goal
from baby_nucleus.relations import join


def m(label, readings=('entity',), identity=None):
 return Mention(label, readings, identity=identity)
def r(predicate, evidence, **roles):
 return Reading(Frame(predicate, tuple(roles.items())), (evidence,))
def goal(predicate, **roles):
 return Goal(predicate, tuple(roles.items()))

class EvidenceJoin(unittest.TestCase):
 def test_shared_named_entity_and_source_receipts(self):
  out=join(((r('help',1,subject=m('mira'),object=m('sol')),),
            (r('observe',2,subject=m('mira'),object=m('moon',('kind',))),)),
           (goal('help',subject='?who',object='sol'),goal('observe',subject='?who',object='moon')))
  self.assertEqual(out.status,'supported');self.assertEqual(len(out.matches),1)
  match=out.matches[0];self.assertEqual(dict(match.bindings)['?who'].label,'mira')
  self.assertEqual(match.evidence,(1,2));self.assertEqual(match.choices,((0,0),(1,0)))
 def test_same_observation_alternatives_cannot_both_occur(self):
  out=join(((r('help',1,subject=m('mira')),r('observe',1,subject=m('mira'))),),
           (goal('help',subject='?who'),goal('observe',subject='?who')))
  self.assertEqual(out.status,'open');self.assertEqual(out.matches,())
 def test_one_reading_can_support_more_than_one_constraint(self):
  out=join(((r('help',1,subject=m('mira'),object=m('sol')),),),
           (goal('help',subject='?who'),goal('help',subject='?who',object='sol')))
  self.assertEqual(out.status,'supported')
  self.assertEqual(out.matches[0].choices,((0,0),))
  self.assertEqual(out.matches[0].evidence,(1,))
 def test_indefinite_entities_not_joined_by_label(self):
  groups=((r('help',1,subject=m('bird',identity='witness:1:subject')),),
          (r('observe',2,subject=m('bird',identity='witness:2:subject')),))
  self.assertEqual(join(groups,(goal('help',subject='?x'),goal('observe',subject='?x'))).status,'open')
 def test_ambiguous_reading_may_join_only_on_shared_kind_as_candidate(self):
  groups=((r('help',1,subject=m('bird',('entity','kind'),identity='witness:1:subject')),),
          (r('observe',2,subject=m('bird',('kind',))),))
  out=join(groups,(goal('help',subject='?x'),goal('observe',subject='?x')))
  self.assertEqual(out.status,'candidate');self.assertEqual(len(out.matches),1)
  self.assertEqual(dict(out.matches[0].bindings)['?x'].readings,('kind',))
 def test_open_predicate_and_competing_alternatives_are_candidate(self):
  reading=Reading(Frame('flisk',(('subject',m('mira')),)),(1,),('flisk',))
  out=join(((reading,),),(goal('flisk',subject='?x'),))
  self.assertEqual(out.status,'candidate');self.assertEqual(out.matches[0].evidence,(1,))
  out=join(((r('help',1,subject=m('mira')),r('avoid',1,subject=m('mira'))),),
           (goal('help',subject='?x'),))
  self.assertEqual(out.status,'candidate')
 def test_scope_and_bounded_work(self):
  neg=Reading(Frame('help',(('subject',m('mira')),),scope='negated'),(1,))
  self.assertEqual(join(((neg,),),(goal('help',subject='mira'),)).status,'open')
  out=join(((r('help',1,subject=m('mira')),),),(goal('help',subject='?x'),),max_work=1)
  self.assertEqual(out.status,'exhausted');self.assertTrue(out.exhausted);self.assertFalse(out.matches)
 def test_named_entity_and_kind_do_not_merge(self):
  groups=((r('help',1,subject=m('light')),),
          (r('move',2,subject=m('light',('kind',))),))
  out=join(groups,(goal('help',subject='?x'),goal('move',subject='?x')))
  self.assertEqual(out.status,'open')

if __name__=='__main__':unittest.main()
