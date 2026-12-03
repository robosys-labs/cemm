"""Collective identity and role ownership; no exact score or parser-output gates."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode,Ref,Var,Number,Form,atom
from cemm_grounded.grounding import atoms


def read(e,text):
    r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);return r


def groups(r):
    return [c for u in r.inspect()['units'] if (c:=u.get('source_activation',{}).get('situated_identity',{}).get('collective'))]


def positive(answer):
    return answer['status']=='supported' or (answer['status']=='probable' and answer.get('answer_status')=='supported')


class CollectiveSituation(unittest.TestCase):
    def test_count_is_collective_not_member_witness(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'There are three children.');c,=groups(r);ref=decode(c['reference']);scene=r.inspect()['scene_base']
            self.assertEqual(len(scene.entities),1)
            self.assertEqual(scene.entities[ref].kind,'entity')
            self.assertNotEqual(scene.compatibility(ref,'child'),True)
            self.assertTrue(positive(r.converse('How many children are there?')))
            self.assertFalse(positive(r.converse('How many children were there?')))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_plural_reference_does_not_resolve_singular(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'There were three children.');ref=decode(groups(r)[0]['reference'])
            s=r.append('They lived in a room.')
            self.assertEqual(ref,decode(groups(r)[0]['reference']))
            self.assertTrue(positive(r.converse('Where did the children live?')))
            self.assertFalse(positive(r.converse('Where did the child live?')))
            self.assertFalse(positive(r.converse('Where do the children live?')))
            self.assertFalse(e.w.events)

    def test_two_groups_do_not_merge_or_choose_a_count(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'There were three children. There were two children. They lived in a room.')
            cs=groups(r);self.assertEqual(len(cs),2);refs=[decode(c['reference']) for c in cs];self.assertNotEqual(*refs)
            self.assertFalse(positive(r.converse('How many children were there?')))
            self.assertFalse(positive(r.converse('Where did the children live?')))
            # Exact native count addresses remain available independently.
            for c,n in zip(cs,(3,2)):
                q=Form('past',(atom('count',subject=decode(c['reference']),object=Ref('child','kind'),count=Number(n)),))
                self.assertTrue(positive(r.ask_meaning(q)))

    def test_nonasserting_context_does_not_introduce_collective(self):
        with Engine(diagnostics=False) as e:
            for text in ('There may be three children.','There are not three children.','A person says there are three children.','There were three children or two children.','If there were three children, a box is blue.'):
                r=read(e,text);self.assertFalse(groups(r),text);self.assertFalse(positive(r.converse('How many children were there?')),text);self.assertFalse(positive(r.converse('How many children are there?')),text)

    def test_collective_and_individual_are_distinct(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'There were three children. A child opens a box.')
            c,=groups(r);ref=decode(c['reference']);s=r.inspect();self.assertEqual(s['scene_base'].entities[ref].kind,'entity')
            self.assertTrue(positive(r.converse('Does the child open the box?')))
            self.assertFalse(positive(r.converse('Does the children open the box?')))
