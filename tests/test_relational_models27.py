"""Role-bound source learning, native effects and uncertainty invariants."""
import copy
import unittest
from cemm_grounded import Engine,Ref,Number,Gap,Form,atom
from cemm_grounded.model import decode

R=Ref
K=lambda n:Ref(n,'kind')
def values(result):return {(decode(x['subject']).name,x['dimension']):decode(x['value']) for x in result['state']}
def snapshot(e):return copy.deepcopy((e.seq,e.w.claims,e.w.entities,e.w.events,e.w.history,e.w.gaps,e.w.invalidations,e.lessons))
BASE='A narl is a device. A velt is a container. '
TRANSFER='A narl is a container. A velt is a container. If a narl is active, it transfers 500 mL to a velt.'

class RelationalModels(unittest.TestCase):
    def test_cross_bearer_chain_and_conjunction(self):
        for clause in ('If a narl is active, a velt becomes hot. If a velt is hot, a narl becomes online.',
                       'If a narl is active and a velt is cold, a velt becomes hot and a narl becomes online.'):
            with self.subTest(clause=clause),Engine() as e:
                e.read(BASE+clause);before=snapshot(e)
                r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt'},initial=[(R('a'),'active',True),(R('b'),'cold',True)])
                self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['a','online']);self.assertTrue(values(r)['b','hot']);self.assertNotIn(('a','hot'),values(r));self.assertEqual(before,snapshot(e))
                self.assertTrue(all(m['source_proof'] and m['source_trace'] for m in r['learned_model']['models']))
    def test_inferred_other_bearer_does_not_write(self):
        with Engine() as e:
            e.read(BASE+'If a narl is active, a velt is hot. If a velt is hot, a narl becomes online.')
            r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt'},initial=[(R('a'),'active',True)])
            self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['a','online']);self.assertNotIn(('b','hot'),values(r))
            self.assertTrue(any(decode(x['subject'])==R('b') and x['proof_verified'] for rec in r['learned_model']['inference_receipts'] for x in rec['results']))
    def test_ambiguous_pairing_no_cross_product(self):
        with Engine() as e:
            e.read(BASE+'If a narl is active, a velt becomes hot.')
            options=dict(learned=True,participants={'a':'narl','b':'velt','c':'narl','d':'velt'},initial=[(R('a'),'active',True),(R('c'),'active',False)])
            r=e.simulate_sequence([],**options)
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['learned_model']['questions'][0]['reason'],'ambiguous_model_binding');self.assertNotIn(('b','hot'),values(r));self.assertNotIn(('d','hot'),values(r))
            r=e.simulate_sequence([],**options,model_groups=[{'narl':'a','velt':'b'},{'narl':'c','velt':'d'}])
            self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['b','hot']);self.assertNotIn(('d','hot'),values(r))
            with self.assertRaises(Gap):e.simulate_sequence([],**options,model_groups=[{'narl':'b','velt':'a'}])
    def test_missing_participant_type(self):
        with Engine() as e:
            e.read(BASE+'If a narl is active, a velt becomes hot.')
            r=e.simulate_sequence([],learned=True,participants={'a':'narl'},initial=[(R('a'),'active',True)])
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['learned_model']['questions'][0]['reason'],'missing_model_participants')
    def test_native_action_guard_asks_correct_bearer(self):
        with Engine() as e:
            e.read('A narl is a door. If a person is active, the person opens the narl.')
            args=dict(learned=True,participants={'a':'person','b':'narl'})
            r=e.simulate_sequence([],**args,initial=[(R('a'),'active',True)])
            self.assertEqual(r['status'],'underdetermined');q=r['learned_model']['questions'][0];self.assertEqual(decode(q['participant']),R('b'));self.assertEqual(q['dimension'],'locked');self.assertNotIn(('b','open'),values(r))
            r=e.simulate_sequence([],**args,initial=[(R('a'),'active',True),(R('b'),'locked',False)])
            self.assertEqual(r['status'],'compatible');self.assertTrue(values(r)['b','open']);self.assertFalse(e.w.events or e.w.entities)
            r=e.simulate_sequence([],**args,initial=[(R('a'),'active',True),(R('b'),'locked',True)])
            self.assertEqual(r['status'],'incompatible');self.assertNotIn(('b','open'),values(r))
    def test_prose_quantitative_transfer_conservation_and_once(self):
        with Engine() as e:
            e.read(TRANSFER);self.assertFalse(e.w.gaps);before=snapshot(e)
            options=dict(learned=True,participants={'a':'narl','b':'velt','p':'person'},initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L'))])
            r=e.simulate_sequence([atom('activate',subject=R('p'),object=R('a'))],**options)
            self.assertEqual(r['status'],'compatible');self.assertEqual(values(r)['a','volume'],Number('3/2','L'));self.assertEqual(values(r)['b','volume'],Number('1/2','L'))
            self.assertEqual(sum(len(x.get('native_actions',[])) for x in r['learned_model']['rounds']),1);self.assertEqual(before,snapshot(e))
    def test_missing_volume_and_insufficient_resource(self):
        with Engine() as e:
            e.read(TRANSFER);kw=dict(learned=True,participants={'a':'narl','b':'velt'})
            r=e.simulate_sequence([],**kw,initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L'))]);self.assertEqual(r['status'],'underdetermined');q=r['learned_model']['questions'][0];self.assertEqual(decode(q['participant']),R('b'));self.assertEqual(q['dimension'],'volume');self.assertEqual(values(r)['a','volume'],Number(2,'L'))
            initial=[(R('a'),'active',True),(R('a'),'volume',Number(100,'ml')),(R('b'),'volume',Number(0,'L'))]
            r=e.simulate_sequence([],**kw,initial=initial);self.assertEqual(r['status'],'incompatible');self.assertEqual(values(r)['a','volume'],Number('1/10','L'));self.assertEqual(values(r)['b','volume'],Number(0,'L'))
    def test_simultaneous_overlapping_action_writes_are_not_coalesced(self):
        with Engine() as e:
            e.read(TRANSFER+' A gral is a container. If a narl is active, it transfers 500 mL to a gral.')
            self.assertFalse(e.w.gaps)
            r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt','c':'gral'},initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L')),(R('c'),'volume',Number(0,'L'))])
            self.assertEqual(r['status'],'disputed');self.assertEqual(values(r)['a','volume'],Number(2,'L'));self.assertEqual(values(r)['b','volume'],Number(0,'L'));self.assertEqual(values(r)['c','volume'],Number(0,'L'))
    def test_pending_transfer_cannot_be_ignored(self):
        with Engine() as e:
            e.read(TRANSFER+' A gral is a container. If a gral is active, a narl transfers 500 mL to a gral.')
            self.assertFalse(e.w.gaps)
            r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt','c':'gral'},initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L')),(R('c'),'volume',Number(0,'L'))])
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(values(r)['a','volume'],Number(2,'L'));self.assertEqual(values(r)['b','volume'],Number(0,'L'))
    def test_withdrawn_model_not_reused(self):
        with Engine() as e:
            e.read(TRANSFER);e.withdraw(3)
            r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt'},initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L'))])
            self.assertFalse(r['learned_model']['available']);self.assertEqual(values(r)['a','volume'],Number(2,'L'))
    def test_scope_does_not_license_native_action(self):
        with Engine() as e:
            e.read('A narl is a container. A velt is a container.')
            condition=atom('state',subject=K('narl'),dimension='active',value=True);action=atom('transfer_volume',source=K('narl'),destination=K('velt'),quantity=Number(500,'ml'))
            e.observe(Form('if',(condition,Form('possible',(action,)))))
            r=e.simulate_sequence([],learned=True,participants={'a':'narl','b':'velt'},initial=[(R('a'),'active',True),(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L'))])
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(values(r)['a','volume'],Number(2,'L'));self.assertFalse(r['learned_model']['models'])

if __name__=='__main__':unittest.main()
