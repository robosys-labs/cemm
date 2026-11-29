"""Semantic contracts across independently reviewed lexical adapters."""
import tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,atom,Gap
from cemm_grounded.grounding import constraints
K=lambda x:Ref(x,'kind')
def supported(e,q):
    a=e.ask_meaning(q) if not isinstance(q,str) else e.ask(q)
    return a.get('status')=='supported' and e.verify(a)
def bind(e,w,typ,**kw):e.bind_word(w,{'type':typ,**kw})
class NativeLexical(unittest.TestCase):
    def test_direct_acquisition_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'journal.db')
            with Engine(path,language_adapter='native') as e:
                r=e.introduce('vega','router');e.read('Vega zeni.')
                q=e.clarifications()[0];self.assertEqual(q['surface'],'zeni')
                e.respond(q,{'piece':{'type':'property','dimension':'online','value':True}})
                n=atom('state',subject=r,dimension='online',value=True)
                self.assertTrue(supported(e,n));a=e.ask('zeni Vega?');self.assertTrue(e.verify(a));self.assertTrue(a['learning_evidence'])
            with Engine(path) as e:
                self.assertTrue(supported(e,n));self.assertTrue(supported(e,'zeni Vega?'))
                e.unbind_word('zeni');self.assertFalse(supported(e,n));self.assertTrue(e.clarifications())
    def test_typed_roles_not_word_order(self):
        with Engine(language_adapter='native') as e:
            p=e.introduce('mia','person');d=e.introduce('tora','door');bind(e,'kşra','action',frame='open')
            e.read('Tora kşra Mia.')
            self.assertTrue(supported(e,atom('open',subject=p,object=d)))
            self.assertTrue(supported(e,'kşra Mia Tora?'));self.assertFalse(supported(e,atom('open',subject=d,object=p)))
    def test_roles_not_arbitrarily_chosen(self):
        with Engine(language_adapter='native') as e:
            a=e.introduce('mina','person');b=e.introduce('nira','person');bind(e,'ruma','action',frame='use')
            e.read('mina ruma nira.');self.assertFalse(any(getattr(n,'predicate',None)=='use' for n,_ in e.w.claims.values()));self.assertEqual(e.w.gaps[0]['reason'],'native_roles_ambiguous')
    def test_no_english_fallback(self):
        with Engine(language_adapter='native') as e:
            e.read('water is hot.');self.assertFalse(e.w.claims);self.assertEqual(len(e.clarifications()),3)
    def test_native_scope_and_completion(self):
        with Engine(language_adapter='native') as e:
            p=e.introduce('mia','person');d=e.introduce('tora','door');bind(e,'kran','action',frame='open',completed=True);bind(e,'nek','operator',op='not')
            e.read('nek Tora kran Mia.')
            self.assertFalse(e.w.events);self.assertFalse(supported(e,Form('past',(atom('open',subject=p,object=d),))))
    def test_unknown_state_retains_known_positive_conjunct(self):
        with Engine() as e:
            r=e.introduce('account','account');e.read('The account is locked and unfamiliar.')
            a=e.ask_meaning(atom('state',subject=r,dimension='locked',value=True));self.assertEqual(a['status'],'supported');self.assertTrue(a['proof_verified']);self.assertFalse(a['complete']);self.assertTrue(e.clarifications())
        with Engine() as e:
            r=e.introduce('account','account');e.read('The account is locked or unfamiliar.')
            self.assertFalse(supported(e,atom('state',subject=r,dimension='locked',value=True)))
    def test_intended_roles_not_actual_event(self):
        with Engine() as e:
            e.read('Like your refrigerator, heat pumps use electricity to transfer heat from a cool space to a warm space.')
            for q in ['What do heat pumps use?','What do heat pumps transfer?','Why do heat pumps use electricity?']:self.assertTrue(supported(e,q),q)
            self.assertFalse(e.w.events);self.assertFalse(supported(e,'What did heat pumps transfer?'))
            a=e.ask('What do heat pumps transfer?');self.assertEqual(a['bindings'][0]['answer']['name'],'heat');self.assertEqual(a['bindings'][0]['@mode'],'intended')
    def test_state_restriction_owner(self):
        with Engine() as e:
            n=atom('state_restriction',subject=K('space'),condition=atom('state',subject=K('water'),dimension='thermal_level',value=Ref('warm','thermal_level')))
            self.assertFalse(constraints(e.w,n))
if __name__=='__main__':unittest.main()
