"""Sealed latent-world checks; no authored regression story is imported."""
from random import Random
from unittest import TestCase

from cemm_sapiens import BeliefKernel, Epistemic, GrammarMemory


SEEDS=tuple(range(100))


class GeneratedWorldAcceptance(TestCase):
    def test_state_transitions_preserve_before_now_and_prediction(self):
        for seed in SEEDS:
            r=Random(seed)
            k=BeliefKernel(); actor=k.new_entity(f'actor-{seed}')
            item=k.new_entity(f'item-{seed}')
            sites=[k.new_entity(f'site-{seed}-{i}') for i in range(4)]
            before,after=r.sample(sites,2)
            k.teach_schema('move','move',('agent','object','destination'),
                effects=(('location','object','destination'),),source=f'schema-{seed}')
            k.tick(); k.add_state('location',item,before)
            k.tick(); k.add_event('move',{'agent':actor,'object':item,'destination':after})
            old=k.state('location',item,time=1,epistemic=(Epistemic.OBSERVED,))
            now=k.state('location',item,time=2,epistemic=(Epistemic.INFERRED,))
            self.assertEqual(old[0][0],before)
            self.assertEqual(now[0][0],after)

    def test_comparison_equality_and_temporal_constraints_generalize(self):
        for seed in SEEDS:
            r=Random(seed+1000); k=BeliefKernel()
            people=[k.new_entity(f'p-{seed}-{i}') for i in range(6)]
            values=r.sample(range(10,100),len(people))
            for person,value in zip(people,values):
                k.add_state('measure',person,str(value))
            self.assertEqual(k.extrema('measure',people,'max'),
                             (people[values.index(max(values))],))
            k.add_state('code',people[0],str(seed)); k.add_state('code',people[1],str(seed))
            self.assertTrue(k.equal_by('code',people[0],people[1]))
            labels=[f't-{seed}-{i}' for i in range(5)]
            for a,b in zip(labels,labels[1:]): k.add_temporal(a,'before',b)
            shuffled=labels[:]; r.shuffle(shuffled)
            self.assertEqual(k.order(shuffled),tuple(labels))

    def test_one_example_construction_transfer_uses_new_fillers_and_operator(self):
        for seed in SEEDS:
            grammar=GrammarMemory()
            grammar.teach('nara blicked the stone',
                {'subject':'nara','operator':'blicked','object':'stone'},
                f'lesson-{seed}','svo')
            roles,_,_=grammar.parse(f'person{seed} verb{seed} the object{seed}')[0]
            self.assertEqual(roles,{
                'subject':f'person{seed}','operator':f'verb{seed}','object':f'object{seed}'})

    def test_identity_evidence_changes_belief_without_destroying_rival(self):
        for seed in SEEDS:
            r=Random(seed+2000); k=BeliefKernel()
            candidates=[k.new_entity(f'e-{seed}-{i}') for i in range(4)]
            target=r.choice(candidates)
            k.open_identity(f'm-{seed}',{x:.25 for x in candidates})
            posterior=dict(k.resolve_identity(f'm-{seed}',
                tuple((x,.95 if x==target else .05) for x in candidates)))
            self.assertEqual(max(posterior,key=posterior.get),target)
            self.assertEqual(set(posterior),set(candidates))

