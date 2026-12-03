"""Native source witnesses, recursive descriptions and scope separation."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.model import Atom, Ref, decode
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.relational import description_bearer


def reader(e,text,**kw):
    r=ContinuousMeaning(e,situated=True,incremental=True,**kw)
    r.append(text)
    return r


class DescriptiveIdentityM118(unittest.TestCase):
    def yes(self,r,*qs):
        for q in qs:
            a=r.converse(q)
            self.assertEqual(a['status'],'supported',(q,a))
            self.assertTrue(a['native_answer']['proof_verified'],q)
            self.assertFalse(a['committed'])
        return a['native_answer']

    def unknown(self,r,*qs):
        for q in qs:self.assertEqual(r.converse(q)['status'],'unknown',q)

    def witnesses(self,r,kind):
        return {ref for ref,ent in r.inspect()['scene_base'].entities.items() if ent.kind==kind}

    def test_unique_bearer_and_owner(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a cup of water. The cup is blue.')
            refs=self.witnesses(r,'cup');self.assertEqual(len(refs),1)
            self.yes(r,'Is the cup blue?','Is the cup of water blue?',"Is the child's cup blue?",'Does the child have a cup?','Does the child have a blue cup of water?')
            self.unknown(r,'Is the water blue?','Does the child have water?')
            a=self.yes(r,'What does the child have?')
            self.assertEqual(len(a['bindings']),1)
            term=decode(a['bindings'][0]['answer']);self.assertEqual(term.predicate,'filled')
            self.assertIn(description_bearer(r.inspect()['scene_base'],term),refs)
            self.assertFalse(e.w.events);self.assertFalse(e.records)

    def test_equal_descriptions_not_equal_witnesses(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a cup of water. A machine has a cup of water. The cup is blue.')
            refs=self.witnesses(r,'cup');self.assertEqual(len(refs),2)
            a=self.yes(r,'What does the child have?');b=self.yes(r,'What does the machine have?')
            x=decode(a['bindings'][0]['answer']);y=decode(b['bindings'][0]['answer'])
            self.assertEqual({dict(x.roles)['subject'],dict(y.roles)['subject']},refs)
            self.unknown(r,'Is the cup blue?',"Is the child's cup blue?","Is the machine's cup blue?")

    def test_description_and_owner_resolve_same_bearer(self):
        with Engine(diagnostics=False) as e:
            for last in ['The cup of water is blue.',"The child's cup is blue."]:
                r=reader(e,'A child has a cup of water. A machine has a cup of food. '+last)
                self.assertEqual(len(self.witnesses(r,'cup')),2)
                self.yes(r,'Is the cup of water blue?',"Is the child's cup blue?")
                self.unknown(r,'Is the cup of food blue?',"Is the machine's cup blue?")

    def test_local_modifiers_and_tense(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a blue box. The box is warm.')
            self.yes(r,'Is the box blue?','Is the box warm?','Does the child have a warm blue box?')
            self.unknown(r,'Does the child have a cold blue box?')
            r=reader(e,'A child had a blue cup of water.')
            self.yes(r,'Was the cup blue?','Did the child have a blue cup of water?')
            self.unknown(r,'Is the cup blue?','Does the child have a cup?','Was the water blue?')

    def test_nested_identical_heads_are_addressed(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a cup of a cup of water.')
            refs=self.witnesses(r,'cup');self.assertEqual(len(refs),2)
            term=decode(self.yes(r,'What does the child have?')['bindings'][0]['answer'])
            outer=dict(term.roles);inner=dict(outer['content'].roles)
            self.assertEqual({outer['subject'],inner['subject']},refs)
            self.yes(r,'Does the child have a cup of a cup of water?')
            self.unknown(r,'Does the child have a cup of water?','Is the cup blue?')

    def test_nested_distinct_heads_and_referential_frame(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a box of a cup of water. The cup is blue.')
            self.yes(r,'Is the cup blue?','Does the child have a box of a cup of water?')
            self.unknown(r,'Is the box blue?')
            r=reader(e,'A child sees a box of food. The box is blue.')
            self.assertEqual(len(self.witnesses(r,'box')),1)
            self.yes(r,'Is the box blue?','Is the box of food blue?','Does the child see a box of food?')
            self.unknown(r,'Does the child have a box?')

    def test_scope_does_not_create_witness(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child might have a blue cup of water.')
            self.assertFalse(self.witnesses(r,'cup'))
            self.yes(r,'Might the child have a blue cup of water?')
            self.unknown(r,'Is the cup blue?','Does the child have a cup of water?')
            r=reader(e,'A child has a cup of water or a cup of food.')
            self.unknown(r,'Does the child have a cup of water?','Does the child have a cup of food?')
            r=reader(e,'A child does not have a blue box.')
            self.unknown(r,'Is a box blue?')

    def test_source_identity_survives_reopen_and_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'world.sqlite'
            with Engine(db,diagnostics=False) as e:
                r=reader(e,'A child has a cup of water. The cup is blue.',source_id='m118')
                refs=self.witnesses(r,'cup');self.yes(r,'Is the cup blue?')
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True,source_id='m118')
                self.assertEqual(self.witnesses(r,'cup'),refs)
                self.yes(r,'Is the cup blue?')
                r.replace('A child has a cup of food. The cup is warm.')
                self.assertEqual(self.witnesses(r,'cup'),refs)
                self.yes(r,'Is the cup warm?','Does the child have a cup of food?')
                self.unknown(r,'Is the cup blue?','Does the child have a cup of water?')
                r.withdraw();self.unknown(r,'Is the cup warm?')
                self.assertFalse(e.w.events);self.assertFalse(e.records)
