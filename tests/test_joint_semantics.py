"""Native scope and identity invariants, plus replay-verified composition.
These are safety/semantic gates, not a test requiring English parse failure.
"""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.grounding import atoms, constraints
from cemm_grounded.model import decode
from cemm_grounded.reasoning import semantic_key


def source(e):
    return [n for tr,(n,_) in e.w.claims.items() if e.w.traces[tr].rule=='source_meaning']


def state(subject,dimension,value=True):
    return atom('state',subject=subject,dimension=dimension,value=value)


def restriction():
    w=Ref('water','kind')
    return atom('restricted',subject=w,content=state(w,'cold'))


class JointMeaning(unittest.TestCase):
    def exact(self,e,expected):
        self.assertIn(semantic_key(expected),{semantic_key(n) for n in source(e)})
        a=e.ask_meaning(expected);self.assertTrue(a['complete'],a);self.assertTrue(e.verify(a))

    def test_later_role_resolves_shared_identity(self):
        with Engine() as e:
            person=e.introduce('unit','person');door=e.introduce('unit','door');target=e.introduce('target','door')
            e.read('The unit is hot and opens the target.')
            self.assertFalse(e.w.gaps)
            self.exact(e,state(person,'hot'));self.exact(e,atom('open',subject=person,object=target))
            self.assertFalse(e.ask_meaning(state(door,'hot'))['complete'])

    def test_shared_binding_without_unique_solution(self):
        with Engine() as e:
            e.introduce('unit','person');e.introduce('unit','person');e.introduce('target','door')
            e.read('The unit is hot and opens the target.')
            self.assertFalse(source(e));self.assertFalse(e.w.events)
            self.assertTrue(any(q['kind']=='reference' for q in e.clarifications()))

    def test_restriction_owns_condition(self):
        with Engine() as e:
            r=restriction();m=Ref('machine','kind')
            e.read('A machine causes water that is cold to become hot.')
            self.exact(e,atom('cause',subject=m,effect=atom('acquire_state',subject=r,condition=state(r,'hot'))))
            self.assertFalse(e.ask_meaning(state(Ref('water','kind'),'cold'))['complete'])
            self.assertFalse(e.ask_meaning(state(Ref('water','kind'),'hot'))['complete']);self.assertFalse(e.w.events)

    def test_learning_replays_owned_meaning_hole(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'k.sqlite';r=restriction();m=Ref('machine','kind')
            expected=atom('cause',subject=m,effect=atom('motion',subject=r))
            with Engine(db) as e:
                e.read('A machine causes water that is cold to glazz.')
                self.assertFalse(source(e));self.assertFalse(e.w.events)
                gap=decode(e.w.gaps[0]['detail']['meaning'])
                self.assertEqual(gap.predicate,'cause')
                self.assertEqual(dict(dict(gap.roles)['effect'].roles)['subject'],r)
                e.respond(next(q for q in e.clarifications() if q['kind']=='action'),{'definition':'glazz means moves'})
                self.exact(e,expected);self.assertFalse(e.w.events)
            with Engine(db) as e:self.exact(e,expected)

    def test_incomplete_condition_does_not_assert_consequence(self):
        with Engine() as e:
            e.read('A person heats water if foo glazzes.')
            self.assertFalse(source(e));self.assertFalse(e.w.events)
            n=decode(e.w.gaps[0]['detail']['meaning']);self.assertEqual(n.op,'if')
            self.assertEqual({a.predicate for a in atoms(n)},{'heat','unresolved_fragment'})
            self.assertFalse(e.ask_meaning(atom('heat',subject=Ref('person','kind'),object=Ref('water','kind')))['complete'])

    def test_categorical_domain_is_not_a_world_state(self):
        with Engine() as e:
            m=Ref('machine','kind');expected=atom('state_variation',subject=m,domain=Form('or',(state(m,'color',Ref('red','color')),state(m,'color',Ref('green','color')))))
            e.read('A machine changes color between red and green.')
            self.exact(e,expected);self.assertFalse(e.w.events)
            self.assertFalse(e.ask_meaning(state(m,'color',Ref('red','color')))['complete'])

    def test_domain_constraints_reject_wrong_bearer_and_values(self):
        with Engine() as e:
            m=Ref('machine','kind');w=Ref('water','kind');red=state(m,'color',Ref('red','color'))
            for other in (state(w,'color',Ref('green','color')),state(m,'phase',Ref('gas','phase')),state(m,'color',Ref('glorp','color')),red):
                n=atom('state_variation',subject=m,domain=Form('or',(red,other)))
                self.assertFalse(constraints(e.w,n));e.observe(n)
            self.assertFalse(source(e));self.assertFalse(e.w.events)

    def test_temporal_cataphora_preserves_single_bearer_and_modal_scope(self):
        with Engine() as e:
            e.read('As it moves, water can change form between liquid, solid, and gas.')
            n=source(e)[0];w=Ref('water','kind');aa=list(atoms(n))
            self.assertEqual(n.op,'generic')
            self.assertIn(atom('motion',subject=w),aa)
            domain=next(a for a in aa if a.predicate=='state_variation')
            self.assertEqual(dict(domain.roles)['subject'],w)
            self.assertEqual({dict(a.roles)['value'] for a in dict(domain.roles)['domain'].args},{Ref(x,'phase') for x in ('liquid','solid','gas')})
            self.assertTrue(any(q['kind']=='modality' for q in e.clarifications()));self.assertFalse(e.w.events)

    def test_gloss_is_native_equivalence_not_new_assertion(self):
        with Engine() as e:
            e.read('Condensation is the process that changes gaseous water (water vapour) to liquid water.')
            w=Ref('water','kind');c=Ref('condensation','kind')
            gas=atom('physical_form',subject=w,form=Ref('gas','phase'));liquid=atom('physical_form',subject=w,form=Ref('liquid','phase'))
            expected=atom('definition',subject=c,kind=Ref('process','kind'),content=atom('cause',subject=c,effect=atom('become',subject=gas,object=liquid)))
            self.exact(e,expected);self.assertEqual(len(source(e)),1);self.assertFalse(e.w.events)

    def test_lexical_sense_membership_is_not_frame_wide(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'k.sqlite';expected=atom('go',subject=Ref('water','kind'),destination=Ref('atmosphere','kind'))
            with Engine(db) as e:
                e.learn_definition('flitz means moves',exact=True);e.learn_definition('dravo means carries',exact=True)
                e.read('Water flitz to the atmosphere.')
                self.exact(e,expected)
                self.assertIn('go',e.seed['surface_alternatives']['flitz']);self.assertNotIn('go',e.seed['surface_alternatives'].get('dravo',()))
            with Engine(db) as e:
                self.exact(e,expected);self.assertNotIn('go',e.seed['surface_alternatives'].get('dravo',()))

if __name__=='__main__':unittest.main()
