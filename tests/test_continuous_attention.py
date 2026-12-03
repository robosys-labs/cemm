"""Attention is preference, not an independent assertion or proof."""
import unittest
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import decode
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.meaning_graph import Choice, solve, pragmatic_paths


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text);return s


def paths(s):
    g=s.inspect()['graph'];return pragmatic_paths(g,len(g['source_indices']))


class ContinuousAttention(unittest.TestCase):
    def test_topic_preference_is_prequestion_and_not_certification(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog had a bone. A child had a box. A dog went home. He went to a room.')
            g=s.inspect()['graph'];p=paths(s)
            self.assertGreater(len(p),1)
            self.assertEqual(g['winner']['choices'][-1].bindings,(('he',Ref('dog','kind')),))
            q='Did the dog go to a room?'
            self.assertEqual(s.converse(q)['status'],'probable')
            self.assertEqual(s.ask(q)['status'],'unknown')
            self.assertEqual(s.inspect()['graph']['ranked'],g['ranked'])
            self.assertFalse(e.w.events)

    def test_incremental_attention_is_replay_equivalent(self):
        with Engine(diagnostics=False) as e:
            parts=['A device is gray.','A container is blue.','It is warm.','A device is open.','It is cold.']
            s=reader(e,parts[0])
            for part in parts[1:]:s.append(part)
            a=s.inspect()['graph'];b=reader(e,' '.join(parts)).inspect()['graph']
            self.assertEqual(a['ranked'],b['ranked'])
            self.assertEqual(s.inspect()['work']['units_generated'],0)
            self.assertEqual(s.inspect()['work']['new_graph_attempts'],0)
            self.assertFalse(e.w.events)

    def test_operation_preference_is_controller_specific_and_reversible(self):
        with Engine(diagnostics=False) as e:
            who,water=Ref('child','kind'),Ref('water','kind')
            nodes={f:atom(f,subject=who,object=water) for f in ('eat','drink')}
            candidates=tuple(Choice(n,False,0.,source='An ambiguous action',selected=((0,19),)) for n in nodes.values())
            for f,n in nodes.items():
                root=Choice(n,False,0.,source='Earlier operation')
                result=solve(e.w,[(root,),candidates])
                self.assertEqual(len(result['ranked']),2)
                self.assertEqual(result['ranked'][0]['choices'][-1].node,n)
                self.assertFalse(result['support_verified'])
            self.assertFalse(e.w.events)

    def test_source_anchors_reactivate_the_same_path_state(self):
        with Engine(diagnostics=False) as e:
            who=Ref("dog","kind");obj=Ref("bone","kind");place=Ref("room","kind")
            first=Choice(atom("has",subject=who,object=obj),False,0.)
            choices=tuple(Choice(atom("go",subject=r,destination=place),False,0.,bindings=(("he",r),)) for r in (who,obj))
            # No proposition in this middle source unit, just a weak mention.
            source=[{}, {"source_activation":{"mentions":[{"reference":{"type":"Ref","name":"dog","sort":"kind"},"reasons":["lexical_kind"]}]}}, {}]
            base=solve(e.w,[(first,),(),choices]);active=solve(e.w,[(first,),(),choices],source_rows=source)
            a={r["choices"][-1].bindings[0][1]:r for r in base["ranked"]};b={r["choices"][-1].bindings[0][1]:r for r in active["ranked"]}
            self.assertEqual(set(a),set(b))
            self.assertLess(b[obj]["attention_score"],a[obj]["attention_score"])
            self.assertFalse(active["support_verified"])
            self.assertFalse(e.w.events)

    def test_failed_source_can_activate_without_claim_or_dependent_self_reward(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog blarked a norvel. A child had norvel.')
            active={decode(x['coordinate']):x['activation'] for x in s.inspect()['units'][1]['source_activation']['prior_attention']}
            self.assertIn(Ref('norvel','kind'),active)
            self.assertEqual(s.ask('Is a norvel a device?')['status'],'unknown')
            s=reader(e,'A dog had a bone. A child had a box. He went to a room.')
            p=paths(s)
            # No hypothesis earns an independent controller boost for merely
            # selecting its own pronoun antecedent.
            for path,_ in p:
                ref=path['choices'][-1].bindings[0][1]
                active={decode(x['coordinate']):x['activation'] for x in path['attention']}
                self.assertNotIn(('controller','go',ref),active)
            self.assertFalse(e.w.events)
