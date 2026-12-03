"""Source-owned membership and instance reference integrity, not score gates."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import atom,decode,Form
from cemm_grounded.grounding import atoms


def identity(result,unit):
    return result['units'][unit].get('source_activation',{}).get('situated_identity',{})


def positive(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


def member_rows(result):
    return [m for u in result['units'] for m in identity(result,u['index']).get('members',[])]


class MemberSituation(unittest.TestCase):
    def test_explicit_members_have_distinct_native_addresses(self):
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True)
            s=r.append('There are two children, and their names are Alice and Bob.')
            group=decode(identity(s,0)['collective']['reference']);ms=member_rows(s)
            refs=[decode(m['reference']) for m in ms]
            self.assertEqual(len(set(refs)),2);self.assertNotIn(group,refs)
            for ref in refs:self.assertTrue(positive(r.ask_meaning(atom('part_of',subject=ref,object=group))))
            self.assertTrue(positive(r.converse('How many children are there?')))
            self.assertEqual(len(s['scene_base'].entities),3)
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_later_naming_enriches_exact_group_and_reuses_source(self):
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append('There were two children.')
            group=decode(identity(s,0)['collective']['reference']);s=r.append('Their names were Alice and Bob.')
            ms=member_rows(s);self.assertEqual(len(ms),2);self.assertGreaterEqual(s['work']['units_reused'],1)
            for m in ms:
                self.assertEqual(decode(m['collective']),group)
                q=atom('part_of',subject=decode(m['reference']),object=group)
                self.assertTrue(positive(r.ask_meaning(Form('past',(q,)))))
                self.assertFalse(positive(r.ask_meaning(q)))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_named_actions_are_not_kind_or_collective_actions(self):
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True)
            s=r.append('There are two children, and their names are Alice and Bob. Alice opens a box. Bob closes a box.')
            ms={m['label']:decode(m['reference']) for m in member_rows(s)}
            for i,who in ((1,'Alice'),(2,'Bob')):
                subjects=[decode(x['reference']) for x in identity(s,i)['role_addresses'] if x['role']=='subject']
                self.assertEqual(subjects,[ms[who]])
            self.assertTrue(positive(r.converse('Does Alice open a box?')))
            self.assertTrue(positive(r.converse('Does Bob close a box?')))
            self.assertFalse(positive(r.converse('Does Bob open a box?')))
            self.assertFalse(positive(r.converse('Does Alice close a box?')))
            self.assertFalse(positive(r.converse('Does the children open a box?')))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_partial_mismatched_or_ambiguous_lists_do_not_create_members(self):
        for text in ('There are three children, and their names are Alice and Bob.',
                     'There are two children, and their names are Alice and Alice.',
                     'There are two children. Their names might be Alice and Bob.',
                     'There are two children. There are two children. Their names are Alice and Bob.'):
            with self.subTest(text=text),Engine(diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(text)
                self.assertFalse(member_rows(s));self.assertFalse(e.w.entities)

    def test_competing_later_enumeration_does_not_invent_extra_members(self):
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True)
            s=r.append('There are two children, and their names are Alice and Bob. Their names are Cathy and Dave.')
            self.assertEqual({m['label'] for m in member_rows(s)},{'Alice','Bob'})
            self.assertFalse(e.w.entities)
