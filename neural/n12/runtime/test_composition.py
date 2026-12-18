from unittest import TestCase
from engine import Machine
from composition import compose_checks
from prose import words

class Composition(TestCase):
    def setUp(self):self.m=Machine()
    def inspect(self,q,at=0,asof=None,scope='local'):
        v=self.m.view(at,asof)
        ws=words([d.event for d in v.decisions.values() if d.observation])
        proofs,mandatory,plural=compose_checks(v,ws,q,scope)
        def text(p):
            return ' '.join(t.raw for t in ws[p.l:p.r+1])
        return [(text(p),p.sites) for p in proofs],mandatory,plural

    def test_pronominal_location_and_inverse(self):
        a,b=self.m.retain('Lina owns a blue skiff. It is in New Town.')
        self.assertEqual(self.inspect("Where is Lina's blue skiff?"),([('New Town',(b,a))],True,False))
        self.assertEqual(self.inspect('Who owns the blue skiff in New Town?'),([('Lina',(a,b))],True,False))
        self.assertEqual(self.inspect('Who owns the blue skiff in Accra?')[0],[])
        self.m.withdraw(a,source='document')
        self.assertEqual(self.inspect("Where is Lina's blue skiff?"),([],True,False))
        self.assertEqual(self.inspect("Where is Lina's blue skiff?",asof=b)[0],[('New Town',(b,a))])

    def test_pronominal_transfer_three_sites(self):
        a,b,c=self.m.retain('Lina owns a toy. She gave it to Amos. Amos moved to Ketu.')
        self.assertEqual(self.inspect("Who received Lina's toy?")[0],[('Amos',(b,a))])
        self.assertEqual(self.inspect('Who received the toy?')[0],[('Amos',(b,a))])
        self.assertEqual(self.inspect('Who gave the toy to Amos?')[0],[('Lina',(a,b))])
        self.assertEqual(self.inspect('Who gave the toy to Lina?')[0],[])
        self.assertEqual(self.inspect('Where did the recipient of the toy move?')[0],[('Ketu',(c,b,a))])
        self.assertEqual(self.inspect('Where did the person who received the toy go?')[0],[('Ketu',(c,b,a))])
        self.m.withdraw(b,source='document')
        self.assertEqual(self.inspect('Where did the recipient of the toy move?'),([],True,False))

    def test_no_hidden_ownership_or_movement(self):
        a,b,c=self.m.retain('Nne owns a car. Nne moved to Lagos. The car is in Abuja.')
        self.assertEqual(self.inspect("Where is Nne's car?")[0],[('Abuja',(c,a))])
        self.assertEqual(self.inspect('Where did the owner of the car go?')[0],[('Lagos',(b,a))])
        self.assertEqual(self.inspect("Where did Nne's car go?"),([],True,False))
        self.assertEqual(self.inspect("Who owns the car in Lagos?"),([],True,False))

    def test_does_not_conflate_person_and_object(self):
        self.m.retain('Nne owns a car. Nne moved the car to Lagos.')
        self.assertEqual(self.inspect('Where did the owner of the car go?'),([],True,False))
        self.assertEqual(self.inspect("Where is Nne's car?"),([],True,False))

    def test_duplicate_anchor_and_conflicting_ownership(self):
        for x in ('a','b'):self.m.entity(x,'Lina','person')
        self.m.retain('Lina owns the toy. The toy is in Kano.')
        self.assertEqual(self.inspect("Where is Lina's toy?"),([],True,False))
        self.m=Machine()
        self.m.retain('Lina owns a van. Ken owns a van. The van is in Kano.')
        self.assertEqual(self.inspect("Where is Lina's van?"),([],True,False))

    def test_branch_modal_withdrawn_antecedent(self):
        for sentence in ('Lina may own a car. It is in Zaria.', 'Lina owns a car. It is not in Zaria.',
                         'Lina owns a car and Ken owns a toy. It is in Zaria.',
                         'Lina owns a car. Ken owns a toy. It is in Zaria.',
                         'Lina owns a car. It might be in Zaria.'):
            self.m=Machine()
            self.m.retain(sentence)
            self.assertEqual(self.inspect("Where is Lina's car?"),([],True,False),sentence)
        self.m=Machine()
        a,b,c=self.m.retain('Lina owns a car. Ken owns a toy. It is in Zaria.')
        self.m.withdraw(b,source='document')
        self.assertEqual(self.inspect("Where is Lina's car?"),([],True,False))

    def test_cross_document_refusal(self):
        self.m.retain('Lina owns a car.',source='X')
        self.m.retain('It is in Zaria.',source='X')
        self.assertEqual(self.inspect("Where is Lina's car?"),([],True,False))

    def test_alias_and_scope(self):
        self.m.entity('box1','case',aliases=['box'])
        a,b=self.m.retain('Lina owns a box. The case is in Jos.')
        self.assertEqual(self.inspect("Where is Lina's box?")[0],[('Jos',(b,a))])
        self.assertFalse(self.inspect("Where is Lina's box?",scope='other')[0])

    def test_holder_is_not_owner_and_transfers_can_be_ambiguous(self):
        a,b,c,d=self.m.retain('Ike owns the key. Ava holds the key. Ava moved to Onitsha. Ike moved to Kano.')
        self.assertEqual(self.inspect('Where did the holder of the key move?')[0],[('Onitsha',(c,b))])
        self.assertEqual(self.inspect('Where did the owner of the key move?')[0],[('Kano',(d,a))])
        self.m=Machine()
        self.m.retain('Ike gave a key to Ava. Bex gave a key to Lea. Ava moved to Uyo.')
        self.assertEqual(self.inspect('Where did the recipient of the key move?'),([],True,False))

    def test_conflicting_referents(self):
        self.m.retain('Ike owns a car. Ava owns a boat. It is in Kano.')
        self.assertEqual(self.inspect("Where is Ava's boat?"),([],True,False))
        self.assertEqual(self.inspect("Where is Ike's car?"),([],True,False))

    def test_live_three_site_proof_and_dependency_retraction(self):
        from questions import ask
        q='Where did the recipient of the toy move?'
        for revoked in (1,2,3):
            m=Machine()
            m.retain('Lina owns a toy. She gave it to Amos. Amos moved to Ketu.',source='K')
            before=m.dump()
            reply=ask(m,q,0)
            self.assertEqual(reply.a,'Ketu')
            self.assertEqual(reply.details['candidates'][0]['support'],[3,2,1])
            self.assertEqual(m.dump(),before)
            m.withdraw(revoked,source='K')
            self.assertNotEqual(ask(m,q,0).status,'guess')
            self.assertEqual(ask(m,q,0,asof=3).a,'Ketu')
            self.assertFalse(m.view(0).history)

    def test_live_holder_swap(self):
        from questions import ask
        for who,where in (('Ari','Yola'),('Ada','Lokoja')):
            m=Machine()
            m.retain(f'Rui owns the key. {who} holds the key. {who} moved to {where}. Rui moved to Enugu.')
            self.assertEqual(ask(m,'Where did the holder of the key move?',0).a,where)
            self.assertEqual(ask(m,'Where did the owner of the key move?',0).a,'Enugu')
            self.assertEqual(ask(m,"Where is Rui's key?",0).status,'clarify')

    def test_verb_and_pronoun_are_jointly_bound(self):
        from questions import ask
        q='Where did Bea deliver the parcel?'
        for revoke in (1,2):
            m=Machine()
            m.retain('Bea acquired a parcel. She delivered it to New Hope.')
            r=ask(m,q,0)
            self.assertEqual((r.a,r.details['candidates'][0]['support']),('New Hope',[2,1]))
            self.assertEqual(ask(m,'Where did Bea acquire the parcel?',0).status,'clarify')
            m.withdraw(revoke,source='document')
            self.assertNotEqual(ask(m,q,0).status,'guess')
        self.m.retain('Bea acquired a parcel and Ido acquired a box. She delivered it to New Hope.')
        self.assertFalse(self.inspect(q)[0])

    def test_owner_constraint_preserves_full_nominal(self):
        self.m.retain('The large engine belongs to Ali. The black switch starts the large engine. '
                      'The white switch starts the tiny engine.')
        q="Which switch starts Ali's engine?"
        self.assertEqual(self.inspect(q)[0],[('black switch',(2,1))])
        self.assertFalse(self.inspect("Which switch starts Ali's tiny engine?")[0])
        self.m.retain('The tiny engine belongs to Ali.')
        self.assertFalse(self.inspect(q)[0])

    def test_same_container_and_temporal_order(self):
        q='Who shipped the case containing the ring to Oslo?'
        for event in ('The ring is inside a case.', 'Inka packed a ring in a case.'):
            self.m=Machine()
            self.m.retain(event+' Lars shipped the case to Oslo. Kim shipped a crate to Perth.')
            self.assertEqual(self.inspect(q)[0],[('Lars',(2,1))])
            self.assertFalse(self.inspect(q.replace('Oslo','Perth'))[0])
            self.assertFalse(self.inspect(q.replace('ring','bracelet'))[0])
        self.m=Machine()
        self.m.retain('Lars shipped the case to Oslo. Inka packed a ring in a case.')
        self.assertFalse(self.inspect(q)[0])

    def test_adjunct_is_directional(self):
        self.m.retain('Anya owns a blue kite. The blue kite is above a wall.')
        self.assertEqual(self.inspect('Who owns the blue kite above the wall?')[0],[('Anya',(1,2))])
        self.assertFalse(self.inspect('Who owns the blue kite under the wall?')[0])
