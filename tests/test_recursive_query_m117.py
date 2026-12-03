"""Native operand parity without creating a witness or joining unrelated scopes."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref
from cemm_grounded.model import decode,Form,Ref
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(e,text,**kw):
    r=ContinuousMeaning(e,situated=True,incremental=True,**kw)
    r.append(text)
    return r


class RecursiveQueryM117(unittest.TestCase):
    def supported(self,r,q):
        a=r.converse(q)
        self.assertEqual(a['status'],'supported',(q,a))
        self.assertTrue(a['native_answer']['proof_verified'])
        self.assertFalse(a['committed'])
        return a['native_answer']

    def unknown(self,r,*qs):
        for q in qs:
            self.assertEqual(r.converse(q)['status'],'unknown',q)

    def test_read_and_question_share_the_recursive_native_operand(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child had a cup of cold water.')
            root=next(decode(a['content']) for a in r.inspect()['units'][0]['alternatives'] if a['provider']=='native_graph' and a['lexical'])
            answer=self.supported(r,'Did the child have a cup of cold water?')
            from cemm_grounded.reasoning import instantiate_quantifier
            query=decode(answer['query']);self.assertEqual(query.op,'exists')
            ref=dict(dict(root.args[0].roles)['object'].roles)['subject']
            self.assertEqual(ref.sort,'entity')
            self.assertEqual(instantiate_quantifier(query,ref)[0],root)
            binding=decode(self.supported(r,'What did the child have?')['bindings'][0]['answer'])
            self.assertEqual(binding,dict(root.args[0].roles)['object'])
            self.assertEqual(binding.predicate,'filled')
            self.assertEqual(dict(binding.roles)['content'].predicate,'state_restriction')
            self.unknown(r,'Did the child have a cup of warm water?','Does the child have a cup of cold water?','Did the child have water?')
            self.assertFalse(e.w.events);self.assertFalse(e.records)

    def test_nested_operand_not_flattened(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child had a box of a cup of water.')
            self.supported(r,'Did the child have a box of a cup of water?')
            n=decode(self.supported(r,'What did the child have?')['bindings'][0]['answer'])
            self.assertEqual(n.predicate,'filled')
            self.assertEqual(dict(n.roles)['content'].predicate,'filled')
            self.unknown(r,'Did the child have a box of a cup of food?','Did the child have a box of water?')

    def test_shared_constructor_for_distinct_frames(self):
        with Engine(diagnostics=False) as e:
            for sentence,yes,no,wh in [
                ('A child drinks a cup of water.','Does the child drink a cup of water?','Does the child drink a cup of food?','What does the child drink?'),
                ('A child sees a box of food.','Does the child see a box of food?','Does the child see a box of water?','What does the child see?')]:
                r=reader(e,sentence)
                self.supported(r,yes);self.unknown(r,no)
                self.assertEqual(decode(self.supported(r,wh)['bindings'][0]['answer']).predicate,'filled')
            self.assertFalse(e.w.events);self.assertFalse(e.records)

    def test_multiword_instance_domain_is_not_a_descriptive_witness(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child opened a blue box.')
            n=decode(self.supported(r,'Did the child open a blue box?')['query'])
            self.assertEqual(n.op,'exists');self.assertEqual(n.domain,Ref('blue box','kind'))
            self.supported(r,'Did the child open a box?');self.unknown(r,'Did the child open a red box?')
            r=reader(e,'A child had a cup. The cup was blue.')
            self.unknown(r,'Did the child have a blue cup?','Does the child have a blue cup?')

    def test_owner_and_disjunct_boundaries(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child has a box of food. A machine has a box of water.')
            self.supported(r,'Does the child have a box of food?');self.supported(r,'Does the machine have a box of water?')
            self.unknown(r,'Does the child have a box of water?','Does the machine have a box of food?')
            r=reader(e,'A child has a cup of water. A child has a blue box.')
            self.supported(r,'Does a child have a cup of water?');self.unknown(r,'Does the child have a cup of water?','What does the child have?')
            r=reader(e,'A child has a box or a cup of water.')
            self.unknown(r,'Does the child have a box?','Does the child have a cup of water?')
            r=reader(e,'A child might have a cup of water.')
            self.supported(r,'Might the child have a cup of water?');self.unknown(r,'Does the child have a cup of water?','What does the child have?')

    def test_revision_reopen_and_query_has_no_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'world.sqlite'
            with Engine(db,diagnostics=False) as e:
                r=reader(e,'A child had a cup of water.',source_id='recursive-query')
                ref=r.describe('child')['reference'];self.supported(r,'Did the child have a cup of water?')
                self.assertFalse(e.w.events);self.assertFalse(e.records)
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True,source_id='recursive-query')
                self.assertEqual(r.describe('child')['reference'],ref);self.supported(r,'Did the child have a cup of water?')
                r.replace('A child had a cup of food.')
                self.assertEqual(r.describe('child')['reference'],ref);self.supported(r,'Did the child have a cup of food?')
                self.unknown(r,'Did the child have a cup of water?')
                self.assertFalse(e.w.events);self.assertFalse(e.records)
