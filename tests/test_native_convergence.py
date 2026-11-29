"""Native semantic and provenance invariants, not surface templates."""
import unittest
from cemm_grounded import Engine,Ref,Number,atom
from cemm_grounded.grounding import constraints
from cemm_grounded.situations import situation_source
from cemm_grounded.reasoning import semantic_key
from cemm_grounded.model import decode

K=lambda x:Ref(x,'kind')

def exact(e,n):
    a=e.ask_meaning(n)
    return a['complete'] and e.verify(a)

class NativeConvergence(unittest.TestCase):
    def test_direction_is_not_arrival(self):
        for sentence,role in [('Water flows toward the shore.','toward'),('Water flows away from the shore.','away_from')]:
            with Engine() as e:
                e.read(sentence)
                self.assertTrue(exact(e,atom('motion',subject=K('water'),**{role:K('shore')})))
                self.assertFalse(e.ask_meaning(atom('go',subject=K('water'),destination=K('shore')))['complete'])
                self.assertFalse(e.w.events)

    def test_intervals_are_unit_aware(self):
        prop=atom('property_of',subject=K('box'),property=K('length'))
        def interval(a,b):return atom('property_interval',property=prop,lower=a,upper=b)
        with Engine() as e:
            e.read('A box ranges in length from 5 cm to 1 m.')
            self.assertTrue(exact(e,interval(Number(5,'cm'),Number(1,'m'))))
            self.assertFalse(constraints(e.w,interval(Number(1,'m'),Number(5,'cm'))))
            self.assertFalse(constraints(e.w,interval(Number(5,'kg'),Number(1,'m'))))
            self.assertFalse(e.w.events)

    def test_symbolic_scale_is_not_exact_quantity(self):
        with Engine() as e:
            e.read('A box ranges in length from a few centimeters to hundreds of meters.')
            prop=atom('property_of',subject=K('box'),property=K('length'))
            scale=lambda x,u:atom('quantity_scale',scale=Ref(x,'quantity_scale'),unit=Ref(u,'unit'))
            n=atom('property_interval',property=prop,lower=scale('few','cm'),upper=scale('hundreds','m'))
            self.assertTrue(exact(e,n))
            self.assertFalse(e.ask_meaning(atom('property_interval',property=prop,lower=Number(3,'cm'),upper=Number(100,'m')))['complete'])

    def test_designation_owns_real_source_identity(self):
        with Engine() as e:
            e.read('Water flows toward the shore. This is called a current.')
            tr=next(tr for tr,(n,_) in e.w.claims.items() if getattr(n,'predicate',None)=='motion')
            self.assertTrue(exact(e,atom('designation',subject=Ref(tr,'situation'),label='current')))
            self.assertFalse(constraints(e.w,atom('designation',subject=Ref('fake','situation'),label='current')))
            self.assertFalse(e.ask_meaning(atom('designation',subject=K('this'),label='current'))['complete'])

    def test_ambiguous_situation_not_arbitrarily_named(self):
        with Engine() as e:
            e.read('Water travels toward the shore and moves away from the river. This is called a current.')
            self.assertFalse(any(getattr(n,'predicate',None)=='designation' for n,_ in e.w.claims.values()))
            self.assertTrue(e.clarifications())

    def test_open_relation_retains_functional_attachment(self):
        with Engine() as e:
            e.read('A zurp glazzes away from a blup.')
            n=decode(e.w.gaps[0]['detail']['meaning']);r=dict(n.roles)
            self.assertEqual(r['attachment'],atom('marked_argument',marker='away-from',value=K('blup')))
            self.assertEqual(r['subject'],K('zurp'));self.assertFalse(e.w.claims)
            for _ in range(3):
                q=e.clarifications()[0]
                e.respond(q,{'definition':'glazzes means travels'} if q['kind']=='action' else {'kind':{'zurp':'machine','blup':'room'}[q['subject']['name']]})
            self.assertTrue(exact(e,atom('motion',subject=K('zurp'),away_from=K('blup'))))
            self.assertFalse(e.w.gaps)

    def test_fork_does_not_mutate_live_world(self):
        with Engine() as e:
            e.introduce('device','machine');e.read('The device is hot.')
            clone=e.w.fork();self.assertIs(clone.seed,e.w.seed)
            clone.entities.clear();clone.history.clear();clone.claims.clear()
            self.assertTrue(e.w.entities);self.assertTrue(e.w.history);self.assertTrue(e.w.claims)

if __name__=='__main__':unittest.main()
