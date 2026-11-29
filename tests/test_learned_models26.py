"""Native invariants: executable results, learned conditional models, uncertainty."""
import copy
import unittest
from cemm_grounded import Engine, Ref, Form, Number, atom, Gap, verify_transitions
from cemm_grounded.model import decode

K=lambda name:Ref(name,'kind')

def state(subject,slot,value=True):
    return atom('state',subject=subject,dimension=slot,value=value)

def change(subject,slot,value=True):
    return atom('acquire_state',subject=subject,condition=state(subject,slot,value))

def values(r):
    return {(decode(row['subject']).name,row['dimension']):decode(row['value']) for row in r['state']}

def snapshot(e):
    return copy.deepcopy((e.seq,e.w.claims,e.w.entities,e.w.events,e.w.history,e.w.gaps,e.w.invalidations))

class LearnedModels(unittest.TestCase):
    def test_explicit_result_is_native_actual_effect(self):
        with Engine(chronological=True) as e:
            x=e.introduce('sample','water')
            e.observe(state(x,'active'))
            e.observe(change(x,'cold'),occurrence=True)
            self.assertEqual(e.w.values(x,'cold')[0][0],True)
            self.assertEqual(e.w.values(x,'active')[0][0],True)
            self.assertFalse(e.w.gaps)
            self.assertTrue(e.verify(e.ask_meaning(state(x,'cold'))))
            self.assertTrue(verify_transitions(e.w)['valid'])
            corrupted=e.w.fork();row=corrupted.history[x,'cold'][0]
            corrupted.history[x,'cold'][0]=(row[0],False,row[2])
            self.assertFalse(verify_transitions(corrupted)['valid'])

    def test_disjunctive_result_is_not_a_selected_write(self):
        x=Ref('x')
        q=atom('acquire_state',subject=x,condition=Form('or',(state(x,'hot'),state(x,'cold'))))
        with Engine() as e:
            r=e.simulate_sequence([q],participants={'x':'device'},initial=[(x,'active',True)])
            self.assertEqual(r['status'],'underdetermined')
            self.assertNotIn(('x','hot'),values(r));self.assertNotIn(('x','cold'),values(r))

    def test_two_new_instances_are_independent(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it becomes hot. If a narl is hot, it becomes online.')
            before=snapshot(e);a,b,p=Ref('a'),Ref('b'),Ref('p')
            r=e.simulate_sequence([atom('activate',subject=p,object=a)],learned=True,
               participants={'a':'narl','b':'narl','p':'person'},initial=[(a,'active',False),(b,'active',False),(a,'hot',False),(b,'hot',False)])
            self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['a','online']);self.assertNotIn(('b','online'),values(r));self.assertFalse(values(r)['b','hot'])
            self.assertEqual(len(r['learned_model']['models']),2)
            self.assertTrue(all(m['source_proof'] and m['source_trace'] for m in r['learned_model']['models']))
            self.assertEqual(before,snapshot(e));self.assertFalse(e.w.entities or e.w.events)
            self.assertEqual(e.ask_meaning(state(K('narl'),'online'))['status'],'unknown')

    def test_inference_is_not_a_slot_write(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it is hot. If a narl is hot, it becomes online.')
            before=snapshot(e);x=Ref('x');r=e.simulate_sequence([],participants={'x':'narl'},initial=[(x,'active',True)],learned=True)
            self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['x','online']);self.assertNotIn(('x','hot'),values(r))
            self.assertTrue(any(p['proof_verified'] for rec in r['learned_model']['inference_receipts'] for p in rec['results']))
            self.assertEqual(snapshot(e),before)

    def test_competing_writes_and_logical_conflict(self):
        for verb in ('becomes','is'):
            with self.subTest(verb=verb),Engine() as e:
                e.read(f'A narl is a device. If a narl is active, it {verb} red. If a narl is active, it {verb} blue.')
                r=e.simulate_sequence([],participants={'x':'narl'},initial=[(Ref('x'),'active',True)],learned=True)
                self.assertEqual(r['status'],'disputed');self.assertNotIn(('x','color'),values(r));self.assertFalse(r['learned_model']['state_is_final_for_selected_model'])
                if verb=='becomes':self.assertEqual(len(r['learned_model']['rounds'][-1]['conflicts'][0]['alternatives']),2)

    def test_cycle_is_not_a_final_state(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it becomes inactive. If a narl is not active, it becomes active.')
            r=e.simulate_sequence([],participants={'x':'narl'},initial=[(Ref('x'),'active',True)],learned=True)
            self.assertEqual(r['status'],'disputed');self.assertEqual(r['learned_model']['rounds'][-1]['reason'],'model_cycle')
            self.assertFalse(r['learned_model']['state_is_final_for_selected_model'])

    def test_questions_prioritize_upstream_unknown(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it is hot. If a narl is hot, it becomes online.')
            r=e.simulate_sequence([],participants={'x':'narl'},learned=True)
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(len(r['learned_model']['questions']),1)
            self.assertEqual(r['learned_model']['questions'][0]['dimension'],'active');self.assertEqual(len(r['learned_model']['open_guards']),2)
            r=e.simulate_sequence([],participants={'x':'narl'},learned=True,question_budget=0)
            self.assertEqual(r['learned_model']['questions'],[]);self.assertEqual(r['status'],'underdetermined')

    def test_conjunction_and_missing_guard(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active and it is hot, it becomes connected.')
            x=Ref('x');kw={'participants':{'x':'narl'},'learned':True}
            r=e.simulate_sequence([],initial=[(x,'active',True)],**kw);self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['learned_model']['questions'][0]['dimension'],'hot')
            r=e.simulate_sequence([],initial=[(x,'active',True),(x,'hot',True)],**kw);self.assertTrue(values(r)['x','connected'])
            r=e.simulate_sequence([],initial=[(x,'active',False)],**kw);self.assertEqual(r['status'],'compatible');self.assertNotIn(('x','connected'),values(r))

    def test_no_execution_of_unmodeled_or_scoped_knowledge(self):
        with Engine() as e:
            e.read('A narl is a device used to heat water. If a narl is active, it becomes hot or cold.')
            r=e.simulate_sequence([],participants={'x':'narl'},initial=[(Ref('x'),'active',True)],learned=True)
            self.assertEqual(r['status'],'underdetermined');self.assertFalse(r['learned_model']['models']);self.assertTrue(r['learned_model']['omitted'])
            self.assertNotIn(('x','hot'),values(r));self.assertNotIn(('x','cold'),values(r))

    def test_historical_view_and_withdrawal(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it becomes hot.')
            kw={'participants':{'x':'narl'},'initial':[(Ref('x'),'active',True)],'learned':True}
            self.assertTrue(values(e.simulate_sequence([],**kw))['x','hot'])
            self.assertFalse(e.simulate_sequence([],at=1,**kw)['learned_model']['available'])
            e.withdraw(2)
            self.assertNotIn(('x','hot'),values(e.simulate_sequence([],**kw)))

    def test_exact_quantity_guard_and_assignment(self):
        with Engine() as e:
            e.read('A narl is a container.')
            k=K('narl');x=Ref('x')
            # Native input: this test verifies the algebra, not English parsing.
            e.observe(Form('if',(state(k,'volume',Number(500,'mL')),change(k,'volume',Number(1,'L')))))
            r=e.simulate_sequence([],participants={'x':'narl'},initial=[(x,'volume',Number('1/2','L'))],learned=True)
            self.assertEqual(r['status'],'compatible');self.assertEqual(values(r)['x','volume'],Number(1,'L'))
            r=e.simulate_sequence([],participants={'x':'narl'},initial=[(x,'volume',Number(2,'L'))],learned=True)
            self.assertEqual(values(r)['x','volume'],Number(2,'L'))
            with self.assertRaises(Gap):e.simulate_sequence([],participants={'x':'narl'},initial=[(x,'volume',Number(1,'kg'))],learned=True)

    def test_round_budget_is_not_success(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it becomes hot. If a narl is hot, it becomes online.')
            r=e.simulate_sequence([],participants={'x':'narl'},initial=[(Ref('x'),'active',True)],learned=True,max_rounds=1)
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['learned_model']['rounds'][-1]['reason'],'model_round_budget')
            self.assertNotIn(('x','online'),values(r))

if __name__=='__main__':unittest.main()
