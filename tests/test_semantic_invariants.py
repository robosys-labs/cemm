"""Gate native semantic invariants, not preferred English representations."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Gap, Ref, atom, Var, Form
from cemm_grounded.grounding import atoms, constraints, compose_result
from cemm_grounded.model import decode
from cemm_grounded.reasoning import semantic_key


def source_claims(engine, step=1):
    return [n for tr,(n,_) in engine.w.claims.items()
            if engine.w.traces[tr].step==step and engine.w.traces[tr].rule=='source_meaning']


def result(subject, obj, property='cold', relation='cause'):
    s,o=Ref(subject,'kind'),Ref(obj,'kind')
    c=atom('state',subject=o,dimension=property,value=True)
    if relation=='cause':return atom('cause',subject=s,effect=atom('acquire_state',subject=o,condition=c))
    return atom('maintain',subject=s,object=o,condition=c)


class MeaningInvariants(unittest.TestCase):
    def assert_claim(self,e,n,step=1):
        self.assertIn(semantic_key(n),{semantic_key(a) for a in source_claims(e,step)})
        a=e.ask_meaning(n)
        self.assertTrue(a['complete'],a)
        self.assertTrue(e.verify(a))

    def test_unknown_roles_retained_not_asserted(self):
        with Engine() as e:
            e.read('A zorb frints a blick cold.')
            self.assertFalse(source_claims(e));self.assertFalse(e.w.events)
            gap=next(g for g in e.w.gaps if g['reason']=='unknown_action:frints')
            roles=dict(decode(gap['detail']['meaning']).roles)
            self.assertEqual(roles['subject'],Ref('zorb','kind'))
            self.assertEqual(roles['object'],Ref('blick','kind'))
            self.assertEqual(dict(roles['condition'].roles)['subject'],roles['object'])
            self.assertEqual({x['relation'] for x in gap['detail']['result_interpretations']},{'cause','maintain'})
            self.assertFalse(e.ask('Is blick cold?')['complete'])
            for q in e.clarifications(limit=32):self.assertIn(q['kind'],{'action','category'})

    def test_reviewed_learning_reuses_same_native_graph(self):
        with Engine() as e:
            e.read('A zorb frints a blick cold.')
            while q:=e.clarifications(limit=32):
                t=q[0]
                reply={'kind':'machine' if t.get('subject',{}).get('name')=='zorb' else 'box'} if t['kind']=='category' else {'definition':'frints means makes'}
                e.respond(t,reply)
            self.assert_claim(e,result('zorb','blick'))
            self.assertTrue(e.verify(e.ask('Does a zorb make a blick cold?')))
            self.assertEqual(e.grounding_report()['sources'][0]['status'],'grounded')
            self.assertFalse(e.ask('Is blick cold?')['complete'])
            e.withdraw_lesson('frints')
            self.assertTrue(e.w.gaps);self.assertFalse(e.ask_meaning(result('zorb','blick'))['complete'])

    def test_unconfirmed_result_boundary_is_not_fact(self):
        with Engine() as e:
            e.read('A machine makes a zimba glava troya.')
            self.assertFalse(source_claims(e))
            self.assertFalse(e.w.events)
            q=next(q for q in e.clarifications() if q['kind']=='property')
            self.assertIn('candidate_meaning',q)
            self.assertEqual(q['surface'],'troya')
            e.respond(q,{'property':'cold'})
            q=next(q for q in e.clarifications() if q['kind']=='category')
            e.respond(q,{'kind':'box'})
            self.assert_claim(e,result('machine','zimba glava'))

    def test_property_hole_preserves_causality(self):
        with Engine() as e:
            e.read('A machine makes food frigidish.')
            n=decode(e.w.gaps[0]['detail']['meaning'])
            self.assertEqual(n.predicate,'cause');self.assertFalse(e.w.events)
            self.assertIn('unresolved_property',{a.predicate for a in atoms(n)})
            e.respond(next(q for q in e.clarifications() if q['kind']=='property'),{'property':'cold'})
            self.assert_claim(e,result('machine','food'))

    def test_alias_preserves_polysemy_and_exact_nonenglish_binding(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'knowledge.sqlite'
            with Engine(db) as e:
                e.learn_definition('crée means makes',exact=True)
                e.learn_property('froide','cold')
                e.read('A machine crée food froide.')
                self.assert_claim(e,result('machine','food'))
                self.assertIn('crée',e.seed['frames']['create']['forms'])
            with Engine(db) as e:self.assert_claim(e,result('machine','food'))

    def test_mismatch_rejected_native_and_surface_share_contract(self):
        with Engine() as e:
            s,o,other=map(lambda x:Ref(x,'kind'),('machine','food','water'))
            c=atom('state',subject=other,dimension='cold',value=True)
            invalid=atom('maintain',subject=s,object=o,condition=c)
            self.assertFalse(constraints(e.w,invalid))
            with self.assertRaises(Gap):compose_result(e.w,'maintain',s,o,c)
            e.observe(invalid);self.assertTrue(e.w.gaps);self.assertFalse(source_claims(e))

    def test_scope_never_instantiates_embedded_consequence(self):
        with Engine() as e:
            e.read('A refrigerator is a machine used for making food cold.')
            a=e.ask('Refrigerator make cold?');self.assertTrue(e.verify(a));self.assertFalse(e.w.events)
            self.assertFalse(e.ask('Is food cold?')['complete'])

    def test_known_ordered_event_still_writes_state(self):
        with Engine(chronological=True) as e:
            e.read('A person moved a box to a room.')
            self.assertEqual(len(e.w.events),1);self.assertTrue(e.verify(e.ask('Is the box in the room?')))

    def test_unsupported_prose_does_not_assert_anchor_relations(self):
        with Engine() as e:
            e.read('Energy from the sun and the force of gravity drive the continual movement of water between pools.')
            row=e.grounding_report()['sources'][0]
            self.assertGreater(row['lexical']['recognized_tokens'],0)
            # The source may eventually be decoded; no actual event or
            # detached world-state assertion follows from this generic prose.
            self.assertFalse(e.w.events)
            if row['status']!='grounded':
                self.assertFalse(any(n.predicate=='drive' for root in source_claims(e) for n in atoms(root)))

    def test_native_go_and_transitive_move_distinct(self):
        with Engine() as e:
            e.read('Water moves from the Earth’s surface to the atmosphere via evaporation.')
            node=next(n for n in source_claims(e) if n.predicate=='go')
            roles=dict(node.roles)
            self.assertEqual(roles['destination'],Ref('atmosphere','kind'))
            self.assertEqual(roles['subject'],Ref('water','kind'))
            self.assertIn('origin',roles);self.assertIn('medium',roles)
            self.assertFalse(e.w.events)
            self.assertEqual(e.grounding_report()['sources'][0]['status'],'partial')
            q=next(q for q in e.clarifications() if q['kind']=='category' and q['subject']['name']=='evaporation')
            e.respond(q,{'kind':'process'})
            self.assert_claim(e,node)

    def test_report_is_nonasserting_and_read_only(self):
        with Engine() as e:
            e.read('A zorb frints a blick cold.')
            seq=e.seq;before=e.w.gaps.copy()
            self.assertEqual(e.grounding_report(),e.grounding_report())
            self.assertEqual(seq,e.seq);self.assertEqual(before,e.w.gaps)

if __name__=='__main__':unittest.main()
