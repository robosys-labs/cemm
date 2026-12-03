"""Source-addressed native reference construction across partial prose."""
from pathlib import Path
import json
import tempfile
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode
from cemm_grounded.reasoning import free_vars


def source(engine,text='',**kwargs):
    reader=ContinuousMeaning(engine,situated=True,incremental=True,
                             relational_composition=True,**kwargs)
    if text:reader.append(text)
    return reader


def graphs(reader,index=-1):
    return [row for row in reader.inspect()['units'][index]['alternatives']
            if row['provider']=='native_graph']


class SourceContextM121(unittest.TestCase):
    def test_historical_association_selects_same_member_without_current_possession(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child had a box. His own box fell to a room.')
            report=reader.inspect();world=report['scene_base']
            child=next(r for r,e in world.entities.items() if e.label=='child')
            box=next(r for r,e in world.entities.items() if e.label=='box')
            self.assertEqual(sum(e.label=='box' for e in world.entities.values()),1)
            answer=reader.converse('Where did the box fall?')
            self.assertEqual(answer['status'],'supported')
            self.assertTrue(answer['native_answer']['proof_verified'])
            self.assertEqual(reader.ask_meaning(atom('has',subject=child,object=box))['status'],'unknown')
            node=graphs(reader)[0]
            self.assertEqual(node['binding_spans'][0][0],[0,11])
            dependency=node['reference_dependencies'][0]
            self.assertEqual(dependency[0],0)
            self.assertEqual(decode(dependency[1]),child)
            self.assertEqual(decode(dependency[2]),box)
            self.assertEqual(dependency[3][:2],['form','past'])
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_multiple_mentions_have_distinct_binding_addresses(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child has a box. He carries his box to a room.')
            self.assertEqual(reader.converse('Where does the child carry the box?')['status'],'supported')
            row=graphs(reader)[0]
            self.assertEqual([part[0] for part in row['binding_spans']],[[0,2],[11,18]])
            self.assertNotEqual(row['binding_spans'][0][2],row['binding_spans'][1][2])
            reader.replace('A child has a box. An adult has a cup. He opens a door and he goes home.')
            alternatives=graphs(reader)
            assignments={tuple(decode(b[2]) for b in row['binding_spans']) for row in alternatives}
            self.assertEqual(len(assignments),4)
            self.assertTrue(any(a!=b for a,b in assignments))
            for actor in ('child','adult'):
                self.assertEqual(reader.ask(f'Does the {actor} go home?',mode='strict')['status'],'unknown')

    def test_missing_association_is_open_not_evidence_against_owner(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child had a box. An adult had a cup. His box fell to a room.')
            self.assertEqual(reader.ask('Where did the box fall?',mode='strict')['status'],'unknown')
            alternatives=graphs(reader)
            self.assertTrue(any(row['scope_open'] and not row['lexical'] for row in alternatives))
            self.assertTrue(any(row.get('reference_dependencies') for row in alternatives))
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_sparse_context_answers_remain_qualified_by_open_units(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child had a box. Quux. His box fell to a room.')
            self.assertEqual(reader.ask('Where did the box fall?',mode='strict')['status'],'unknown')
            answer=reader.converse('Where did the box fall?')
            self.assertEqual(answer['status'],'probable')
            self.assertEqual(answer['reason'],'retained_context_across_open_units')
            self.assertEqual(answer['open_units'],[1])
            self.assertIsNone(answer['interpretation']['unobserved_antecedent_weight'])
            self.assertTrue(answer['bindings'])
            self.assertFalse(answer['support_verified'])

    def test_quoted_matrix_owner_survives_without_promoting_quoted_witnesses(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,"'A child has a box,' said old Dr. Kemi one morning. She goes home.")
            world=reader.inspect()['scene_base']
            self.assertEqual({e.label for e in world.entities.values()},{'dr. kemi'})
            self.assertEqual(reader.converse('Does Dr. Kemi go home?')['status'],'supported')
            self.assertEqual(reader.converse('Does a child have a box?')['status'],'unknown')
            owner=next(iter(world.entities))
            self.assertEqual(reader.ask_meaning(atom('isa',subject=owner,kind=Ref('person','kind')))['status'],'unknown')
            roots=[decode(row['content']) for row in graphs(reader,0)]
            self.assertTrue(any(a.predicate=='say' for n in roots for a in atoms(n)))
            self.assertTrue(any(a.predicate=='unresolved_fragment' and
                                dict(a.roles).get('reason')=='attribution_modifier_scope'
                                for n in roots for a in atoms(n)))

    def test_native_completion_preserves_whole_purpose_scope(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'Beavers build dams to increase depth of water.')
            roots=graphs(reader)
            self.assertEqual(len(roots),1)
            root=decode(roots[0]['content'])
            self.assertEqual(root.op,'purpose')
            self.assertTrue(all(n.predicate=='qualified' for n in root.args))
            self.assertEqual(reader.converse('Why do beavers build dams?')['status'],'probable')

    def test_generic_plural_continuity_keeps_categories_and_alternatives(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'Devices use energy. They use carbon.')
            self.assertEqual(reader.converse('Do devices use carbon?')['status'],'supported')
            self.assertFalse(reader.inspect()['scene_base'].entities)
            root=decode(graphs(reader)[0]['content'])
            self.assertEqual(dict(root.roles)['subject'],Ref('device','kind'))
            reader.replace('Devices use energy. Plants use water. They use carbon.')
            for category in ('devices','plants'):
                self.assertEqual(reader.ask(f'Do {category} use carbon?',mode='strict')['status'],'unknown')
            self.assertEqual(len(graphs(reader)),2)
            self.assertFalse(reader.inspect()['scene_base'].entities)
            reader.replace('A child has a box. They use carbon.')
            self.assertEqual(reader.converse('Does the child use carbon?')['status'],'unknown')

    def test_binding_dependencies_replay_and_withdraw_with_the_source(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Path(folder)/'context.db'
            with Engine(database,diagnostics=False) as engine:
                reader=source(engine,'A child had a box. His box fell to a room.',source_id='reference-flow')
                box=reader.describe('box')['reference']
                self.assertEqual(reader.converse('Where did the box fall?')['status'],'supported')
            with Engine(database,diagnostics=False) as engine:
                reader=source(engine,source_id='reference-flow')
                self.assertEqual(reader.describe('box')['reference'],box)
                self.assertEqual(reader.converse('Where did the box fall?')['status'],'supported')
                reader.replace('A child had a cup. His cup fell to a room.')
                self.assertEqual(reader.converse('Where did the box fall?')['status'],'unknown')
                self.assertEqual(reader.converse('Where did the cup fall?')['status'],'supported')
                reader.withdraw()
                self.assertEqual(reader.converse('Where did the cup fall?')['status'],'unknown')
                self.assertFalse(reader.inspect()['scene_base'].entities)
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_factored_references_retain_local_roles_without_selecting_identities(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child has a box. An adult has a cup. A dog has a ball. '
                          'He opens his box and he goes home. A rock is blue.')
            report=reader.inspect();unit=report['units'][3]
            review=unit['graph_diagnostics']['native_reference_domains']
            self.assertEqual(review['status'],'native_root_retained')
            self.assertEqual(review['joint_assignments_searched'],0)
            self.assertTrue(unit['graph_diagnostics']['native_reference_deferred'])
            self.assertFalse(unit['graph_exhausted']);self.assertFalse(report['source_complete'])
            alternatives=graphs(reader,3)
            self.assertEqual(len(alternatives),1)
            root=alternatives[0]
            self.assertTrue(root['scope_open'])
            self.assertEqual(len(free_vars(decode(root['content']))),3)
            domains=[d for d in report['consensus']['semantic_dependencies']['reference_domains']
                     if d['unit']==3 and d.get('basis')=='native_factored_reference']
            self.assertEqual({tuple(d['span']) for d in domains},{(0,2),(9,12),(21,23)})
            self.assertTrue(all(len(d['candidates'])>1 and not d['identity_resolved'] for d in domains))
            child=reader.describe('child')
            candidate_roles=[r for r in child['roles'] if r['unit']==3]
            self.assertEqual({(r['predicate'],r['role']) for r in candidate_roles},
                             {('open','subject'),('possessed','owner'),('go','subject')})
            self.assertTrue(all(r['candidate_only'] and r['conditional'] and r['open'] for r in candidate_roles))
            questions=reader.clarifications('child',limit=32)
            spans={tuple(q['dependency']['span']) for q in questions if q['dependency']['kind']=='identity'}
            self.assertEqual(spans,{(0,2),(9,12),(21,23)})
            for actor in ('child','adult','dog'):
                self.assertEqual(reader.ask(f'Does the {actor} go home?',mode='strict')['status'],'unknown')
            self.assertEqual(reader.ask('Is the rock blue?',mode='strict')['status'],'supported')
            self.assertEqual(reader.converse('Is the rock blue?')['status'],'supported')
            reader.replace('A child has a box. He goes home.')
            self.assertEqual(reader.ask('Does the child go home?',mode='strict')['status'],'supported')
            self.assertFalse(any(d.get('basis')=='native_factored_reference'
                                 for d in reader.inspect()['consensus']['semantic_dependencies']['reference_domains']))
            reader.withdraw()
            self.assertFalse(reader.inspect()['scene_base'].entities)
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.claims);self.assertFalse(engine.w.events)

    def test_unexpanded_reference_domains_are_explicit_and_local(self):
        with Engine(diagnostics=False) as engine:
            reader=source(engine,'A child has a box. An adult has a cup. A dog has a ball. '
                          'Then he saw that the other dog had lost his piece, too. A rock is blue.')
            report=reader.inspect();unit=report['units'][3]
            self.assertTrue(unit['graph_exhausted'])
            self.assertTrue(unit['graph_diagnostics']['native_reference_exhausted'])
            self.assertEqual(unit['graph_diagnostics']['native_reference_domains']['status'],'unexpanded')
            domains=[d for d in report['consensus']['semantic_dependencies']['reference_domains']
                     if d['unit']==3 and d.get('basis')=='native_factored_reference']
            self.assertEqual(len(domains),2)
            self.assertTrue(all(d['status']=='unexpanded' and not d['native_root_retained'] for d in domains))
            self.assertFalse(report['source_complete'])
            self.assertEqual(reader.ask('Is the rock blue?',mode='strict')['status'],'supported')
            self.assertEqual(reader.converse('Is the rock blue?')['status'],'supported')
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_single_and_multiple_reference_domains_survive_more_than_local_branch_limit(self):
        from cemm_grounded.meaning_graph import complete_native_island
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.situated_reading=True
            refs=tuple(world.introduce('child '+str(i),'child',text='A child.') for i in range(9))
            before=(dict(world.entities),dict(world.claims),dict(world.history),list(world.events))
            for text,count in [('He goes home.',1),('He opens a door and he closes a window.',2)]:
                with self.subTest(text=text):
                    choices,review=complete_native_island(world,text,(),{'he':refs},partial=True)
                    self.assertEqual(len(choices),1)
                    self.assertEqual(review['native_attempted'],1)
                    self.assertEqual(review['native_reference_domains']['status'],'native_root_retained')
                    self.assertFalse(review.get('native_completion_exhausted',False))
                    self.assertEqual(len(choices[0].reference_domains),count)
                    self.assertTrue(all(len(d.candidates)==9 for d in choices[0].reference_domains))
                    self.assertEqual(len(free_vars(choices[0].node)),count)
                    self.assertTrue(choices[0].scope_open)
            self.assertEqual(before,(dict(world.entities),dict(world.claims),dict(world.history),list(world.events)))

    def test_original_dog_multi_reference_source_retains_complete_scoped_native_tree(self):
        manifest=Path(__file__).resolve().parents[1]/'evaluation'/'realistic91_manifest.json'
        case=next(c for c in json.loads(manifest.read_text()) if c['id']=='dog_shadow')
        text=' '.join(case['paragraphs'])
        with Engine(diagnostics=False) as engine:
            reader=source(engine,text)
            report=reader.inspect();unit=report['units'][8]
            self.assertEqual(reader.text,text)
            self.assertTrue(unit['text'].startswith('As quick as thought he snapped'))
            review=unit['graph_diagnostics']['native_reference_domains']
            self.assertEqual(review['status'],'native_root_retained')
            self.assertEqual(review['joint_assignments_searched'],0)
            root=graphs(reader,8)[0]
            self.assertTrue(root['scope_open']);self.assertFalse(report['source_complete'])
            native=decode(root['content']);native_atoms=tuple(atoms(native))
            self.assertEqual(len(root['reference_domains']),4)
            self.assertEqual(len(free_vars(native)),4)
            self.assertTrue({'open','motion','possessed','modal_unspecified','unresolved_action'}<=
                            {a.predicate for a in native_atoms})
            self.assertTrue(any(a.predicate=='unresolved_fragment' and
                                dict(a.roles).get('reason')=='nominal_relation_unresolved' and
                                dict(a.roles).get('surface')=='of the stream' for a in native_atoms))
            self.assertTrue(any(a.predicate=='unresolved_fragment' and
                                dict(a.roles).get('reason')=='comparison_adjunct_unresolved' for a in native_atoms))
            self.assertFalse(any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in native_atoms))
            domains=[d for d in report['consensus']['semantic_dependencies']['reference_domains']
                     if d['unit']==8 and d.get('basis')=='native_factored_reference']
            self.assertEqual(len(domains),4)
            self.assertTrue(all(d['native_uses'] and not d['identity_resolved'] for d in domains))
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.claims);self.assertFalse(engine.w.events)


if __name__=='__main__':unittest.main()
