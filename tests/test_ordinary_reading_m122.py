"""Behavioral checks of ordinary-reading induction and source-owned reuse."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode
from cemm_grounded.world import Gap
from cemm_grounded.meaning_graph import interaction_evidence

A={'id':'a','text':'A box was closed. A child daxes the box. The box becomes open.'}
B={'id':'b','text':'A bottle was closed. A person daxes the bottle. The bottle becomes open.'}
FOIL={'id':'foil','text':'A bottle was closed. A person daxes the bottle. The bottle is closed.'}

def reader(e,text=None,id=None):
    r=ContinuousMeaning(e,situated=True,incremental=True,source_id=id)
    if text is not None:r.append(text)
    return r

def train(r,docs,**kw):return r.read_and_learn(docs,acquire_explicit=False,**kw)['ordinary_reading']
def deps(r):return r.inspect()['consensus']['operation_dependencies']
def matches(r):return [m for d in deps(r) for m in d.get('observational_hypotheses',[])]
def model(r,surface):return next(m for m in r.inspect()['consensus']['reading_induction']['models'] if m['surface']==surface)

class OrdinaryReading(unittest.TestCase):
    def test_reading_curve_and_native_prediction(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A box was closed. A teacher daxes the box.')
            self.assertFalse(matches(r))
            a=train(r,[A]);self.assertEqual(a['models'][0]['status'],'underdetermined')
            self.assertTrue(all(not m['applicable'] and not m['conditional_states'] for m in matches(r)))
            b=train(r,[B]);self.assertEqual(b['models'][0]['status'],'hypothesis')
            self.assertEqual(b['samples'],2)
            self.assertEqual(b['models'][0]['role_requirements'],{'object':['container','openable'],'subject':['person']})
            self.assertEqual({v['op'] for v in b['models'][0]['outcomes'][0]['alternatives']},{'assign','invert'})
            prediction=matches(r)[0];self.assertTrue(prediction['applicable'])
            self.assertEqual(prediction['conditional_states'][0]['value'],True)
            self.assertEqual(prediction['conditional_states'][0]['initial'],False)
            self.assertTrue(prediction['association_only']);self.assertFalse(prediction['support_verified'])
            self.assertEqual(r.ask('Is the box open?')['status'],'unknown')
            self.assertNotIn(r.converse('Is the box open?')['status'],{'supported','probable'})
            self.assertEqual(len(e.w.entities),0);self.assertEqual(len(e.w.events),0);self.assertEqual(len(e.w.claims),0)
            self.assertNotIn('daxes',e.w.forms)
            self.assertTrue(any(n.get('observed_associations') for n in r.learning_needs()))

    def test_contradiction_removes_prediction_and_retraction_restores(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A box was closed. A teacher daxes the box.')
            train(r,[A,B]);self.assertTrue(matches(r)[0]['conditional_states'])
            c=train(r,[FOIL]);m=c['models'][0]
            self.assertEqual(m['status'],'underdetermined');self.assertEqual(m['outcomes'][0]['observations'],3)
            self.assertEqual(m['outcomes'][0]['alternatives'],[])
            self.assertTrue(all(not x['conditional_states'] for x in matches(r)))
            train(r,[A,B],replace=True);self.assertTrue(matches(r)[0]['conditional_states'])

    def test_duplicate_text_does_not_count_twice(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher daxes a box.')
            a=train(r,[A,{**A,'id':'copy'}]);self.assertEqual(a['models'][0]['sample_count'],1)
            self.assertEqual(a['models'][0]['status'],'underdetermined')

    def test_no_input_or_divergent_start_keeps_outcome_open(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher daxes a box.');train(r,[A,B])
            self.assertTrue(matches(r));self.assertFalse(matches(r)[0]['conditional_states'])
            r2=reader(e,'A box was open. A teacher daxes the box.')
            self.assertTrue(matches(r2));self.assertFalse(matches(r2)[0]['conditional_states'])
            self.assertFalse(matches(reader(e,'A person daxes a computer.')))

    def test_scope_and_independent_identity_controls(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher daxes a box.')
            docs=[{'id':str(i),'text':t} for i,t in enumerate((
                'A box was closed. A child might dax the box. The box becomes open.',
                'A box was closed. A child did not dax the box. The box becomes open.',
                'A box was closed. Does a child dax the box? The box becomes open.',
                'A box was closed. A child daxes the box. A box is open.',
                'A box was closed. A child daxes the box. The box might be open.',
                'A box was closed. A child daxes the box. A person says the box is open.'))]
            a=train(r,docs);self.assertEqual(a['samples'],0);self.assertEqual(a['models'],[])
            train(r,[A,B],replace=True)
            for text in ('A teacher might dax a box.','A teacher does not dax a box.','A teacher wants to dax a box.'):
                s=reader(e,text);self.assertFalse(matches(s));self.assertNotIn(s.converse('Is the box open?')['status'],{'supported','probable'})

    def test_persistence_and_correction_of_approved_collection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'reading.db'
            with Engine(path,diagnostics=False) as e:
                r=reader(e,'A box was closed. A teacher daxes the box.','target')
                train(r,[A,B]);before=matches(r)[0]['model']
                self.assertEqual(len(e.records),0)
                refs=set(r.inspect()['scene_base'].entities)
            with Engine(path,diagnostics=False) as e:
                r=reader(e,id='target');self.assertEqual(matches(r)[0]['model'],before)
                self.assertEqual(set(r.inspect()['scene_base'].entities),refs)
                e.drop_support_scope('ordinary-reading');self.assertFalse(matches(r))
                self.assertNotIn('reading_induction',r.inspect()['consensus'])
                train(r,[A,B]);self.assertEqual(matches(r)[0]['model'],before)
                train(r,[A],replace=True);self.assertEqual(model(r,'daxes')['status'],'underdetermined')

    def test_post_relation_association_without_state_change(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher glents a bottle.')
            docs=[{'id':'a','text':'A child glents a box. The child has the box.'},
                  {'id':'b','text':'A person glents a bottle. The person has the bottle.'}]
            a=train(r,docs);m=a['models'][0];self.assertEqual(m['status'],'hypothesis')
            self.assertEqual(m['relational_outcomes'][0]['paired_contrasts'],0)
            self.assertTrue(matches(r)[0]['candidate_relations'])
            self.assertNotIn(r.converse('Does the teacher have the bottle?')['status'],{'supported','probable'})

    def test_intervening_operation_remains_competing_explanation(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A person bought a cup.')
            a=train(r,[{'id':'context','text':'A person bought a cup. The person paid money. The person has the cup.'}])
            self.assertEqual(a['samples'],1);m=a['models'][0]
            self.assertEqual(m['status'],'underdetermined');self.assertEqual(m['confounded_samples'],1)
            self.assertEqual(decode(m['observations'][0]['intervening'][0]['meaning']).op,'past')
            self.assertTrue(matches(r));self.assertFalse(matches(r)[0]['candidate_relations'])

    def test_provisional_roles_apply_reviewed_rule_without_proof(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher daxes a container.')
            r.acquire([{'id':'rule','text':'If a person daxes a container, the container becomes open.'}])
            d=deps(r)[0];self.assertEqual(d['status'],'partial_operation_reuse')
            self.assertTrue(d['hypothetical_role_evidence'])
            self.assertTrue(any(a[1]=='open' and a[2] is True for a in d['rehearsal']['evaluated_effects']))
            self.assertNotIn(r.converse('Is the container open?')['status'],{'supported','probable'})
            self.assertNotEqual(deps(reader(e,'A person daxes a computer.'))[0]['status'],'partial_operation_reuse')

    def test_graph_evidence_retains_original_native_roles(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child is warm. A person is blue. A box was closed. He daxes the box.')
            train(r,[A,B]);report=r.inspect();world=report['scene_base']
            candidates=[decode(d['meaning']) for d in report['consensus']['operation_dependencies']]
            observed=[row for node in candidates for row in interaction_evidence(world,node) if row.get('observational')]
            self.assertEqual(len(observed),2)
            self.assertTrue(all(row['applicable'] for row in observed))
            subjects={next(v['reference']['name'] for v in row['role_evidence'] if v['role']=='subject') for row in observed}
            self.assertEqual(len(subjects),2)
            self.assertEqual(len({next(v['reference']['name'] for v in row['role_evidence'] if v['role']=='object') for row in observed}),1)
            self.assertTrue(all(not row['asserted'] and not row['exclusive_domain'] for row in observed))

    def test_learning_collection_is_explicit_and_budgeted(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A teacher daxes a box.')
            reader(e,A['text'],'passive-a');reader(e,B['text'],'passive-b')
            self.assertFalse(matches(r))
            train(r,[A]);self.assertRaises(Gap,train,r,[{**A,'text':'Different source.'}])
            self.assertRaises(Gap,e.acquire_support,[B],source_scope='ordinary-reading')
            self.assertRaises(Gap,train,r,[{'id':'long','text':'A box is blue. '*33}])

if __name__=='__main__':unittest.main()
