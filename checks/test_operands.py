from types import SimpleNamespace as Obj
import unittest
from cemm_sapiens.cardinality import (stock_request,confirmed_delta,outgoing,
    known_stock,frequency,single_extent)

class Operands(unittest.TestCase):
    def test_question_dimension(self):
        self.assertTrue(stock_request({'own_state','locate'}))
        self.assertTrue(stock_request({'own'}))
        self.assertFalse(stock_request({'own','locate'}))
        self.assertFalse(stock_request({'move_item','possession'}))
        self.assertFalse(stock_request({'transfer'}))
    def test_update_scope(self):
        self.assertTrue(confirmed_delta(1,'actual','past','',None))
        for x in [(-1,'actual','','',''),(1,'actual','','ctx',''),
                  (1,'actual','','','alt'),(1,'attempted','','',''),
                  (1,'ongoing','','',''),(1,'actual','future','','')]:
            self.assertFalse(confirmed_delta(*x))
    def test_unique_basis(self):
        z=Obj(subject='z',exact=True)
        self.assertIs(known_stock([(z,1)],'z'),z)
        self.assertIsNone(known_stock([(z,1)],'a'))
        self.assertIsNone(known_stock([(z,.5),(z,.5)],'z'))
        z.exact=False
        self.assertIsNone(known_stock([(z,1)],'z'))
    def test_transfer_direction(self):
        tags={'pass','transfer','motion'}
        self.assertTrue(outgoing(tags,'x','k',None))
        self.assertFalse(outgoing(tags,'x','k','x'))
        self.assertFalse(outgoing(tags|{'acquire'},'x','k','y'))
        self.assertFalse(outgoing(tags,'x',None,'y'))
    def test_additional_vs_total(self):
        pool={'a':Obj(start=1,roles={'frequency':'f'}),
              'b':Obj(start=2,roles={'frequency':'g','frequency_modifier':'m'})}
        w={'f':2,'g':4}
        self.assertEqual(frequency('bab',pool,w),6)
        self.assertIsNone(frequency('b',pool,w))
        self.assertIsNone(frequency('ab',pool,{'f':2}))
        pool['a'].start=2
        self.assertIsNone(frequency('ab',pool,w))
    def test_single_requires_identity_time_and_stock(self):
        plan=single_extent('r','m','x','i','u')
        self.assertIn(('role','?event','item','i'),plan)
        self.assertIn(('event','?event','m'),plan)
        self.assertIn(('stamp','?event','?boundary'),plan)
        self.assertIn(('compute','equal','?answer',1,True),plan)

class RepetitionSpan(unittest.TestCase):
    def test_span(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.cardinality import repetition
        from cemm_sapiens.grounding import tokenize
        l=Sapiens().language
        for s,value,qualifier in [('Lee clapped five more times',5,'more'),
                ('Lee clapped several times',None,None),('Lee clapped twice to get help',2,None),
                ('Lee clapped and danced twice',None,None),
                ('Lee clapped three fewer times',None,'fewer')]:
            data={'op':'clap'}
            repetition(l,tokenize(l,s),data)
            self.assertEqual(data.get('_frequency_value'),value,s)
            self.assertEqual(data.get('frequency_modifier'),qualifier,s)

class Recipient(unittest.TestCase):
    def test_separate_ports(self):
        from cemm_sapiens.cardinality import measured_roles
        self.assertEqual(measured_roles({'give'},{'item':'x'},'y'),{'to':'x'})
        self.assertEqual(measured_roles({'give'},{'item':'y'},'y'),{})
        self.assertIsNone(measured_roles({'give'},{'item':'x','to':'z'},'y'))

from cemm_sapiens import Sapiens

class Reading(unittest.TestCase):
    def check(self,m,q,want):
        d=m.decide(q)
        self.assertEqual(d.value,want,(q,d.status,d.missing,d.program))
        if want is not None:self.assertTrue(m.verify(q,d))
        return d
    def test_recipient_and_direction(self):
        m=Sapiens().read('Mia gave Ana two oranges. Mia gave Ben four oranges.')
        for name,n in [('Ana',2),('Ben',4),('Sol',None)]:
            self.check(m,f'How many oranges did Mia give {name}?',n)
            self.check(m,f'How many oranges did Mia give to {name}?',n)
        self.check(m,'How many oranges did Mia send to Ben?',None)
        self.check(m,'How many oranges did Mia return?',None)
    def test_provenance_and_retraction(self):
        m=Sapiens().read('Mia had eight coins.',source='stock')
        q='How many coins did Mia keep?'
        self.check(m,q,None)
        m.read('She returned seven of them.',source='outflow')
        self.check(m,'How many coins does Mia have?',1)
        self.check(m,q,None)
        m.read('She kept the coin.',source='event')
        d=self.check(m,q,1)
        self.assertTrue({'stock','outflow','event'}<=set(d.evidence))
        m.retract('outflow')
        self.assertFalse(m.verify(q,d))
        self.check(m,'How many coins does Mia have?',8)
        self.check(m,q,None)
    def test_unwitnessed(self):
        for t in ['She will return two coins.', 'She did not return two coins.',
                  'She tried to return two coins.', 'She returned nine coins.']:
            m=Sapiens().read('Mia had eight coins. '+t)
            self.check(m,'How many coins does Mia have?',8)
    def test_recurrence(self):
        m=Sapiens().read('Lee clapped three more times.')
        q='How many times did Lee clap?'
        q2='How many more times did Lee clap?'
        self.check(m,q,None)
        self.check(m,q2,3)
        m=Sapiens().read('Lee clapped twice. He clapped three more times.')
        self.check(m,q,5)
        self.check(m,q2,3)
        for sentence in ['Lee clapped several times.','Lee clapped repeatedly.', 'Lee clapped three fewer times.']:
            self.check(Sapiens().read(sentence),q,None)
        self.check(Sapiens().read('Lee clapped four times.'),q2,None)

class ConverseAtom(unittest.TestCase):
    def test_licensed_operators(self):
        from cemm_sapiens.cardinality import transfer_readings
        lex={'converses':[{'direct':['i','r','s'],'inverse':['thing','a'],
            'to':['q'],'from':['m','z']}]}
        ports={'a':'Y','origin':'X','thing':'Q'}
        self.assertEqual(list(transfer_readings(lex,{'m','z','f'},'q',ports)),
                         [(op,{'r':'Y','s':'X','i':'Q'}) for op in ('m','z')])
        self.assertFalse(list(transfer_readings(lex,{'m','z','f'},'other',ports)))

class ConverseCheck(unittest.TestCase):
    def test_receipt_not_just_any_acquisition(self):
        m=Sapiens().read('Mia gave Leo three coins.')
        for verb,want in [('receive',3),('get',3),('buy',None),('win',None)]:
            q=f'How many coins did Leo {verb} from Mia?'
            d=m.decide(q)
            self.assertEqual(d.value,want)
            if want is not None:self.assertTrue(m.verify(q,d))

class Rebinding(unittest.TestCase):
    def test_all_dependencies_survive_head_reanalysis(self):
        from cemm_sapiens.cardinality import complements
        def parse(*edges):
            return complements([(str(i),edge,False,False) for i,edge in enumerate(edges)])
        self.assertEqual(parse('',''),{'item':'0 1'})
        self.assertEqual(parse('target','','location',''),{'to':'1','location':'3'})
        self.assertIsNone(parse('target','','target',''))
        self.assertIsNone(parse('origin'))
        self.assertIsNone(complements([('y','',False,True)]))

class OpenUnits(unittest.TestCase):
    def test_recipient_is_bound_with_unfamiliar_units(self):
        m=Sapiens().read('Tara gave Max two beads. Tara gave Jay four beads.')
        for suffix,expected in [('Max',2),('to Jay',4),('to Lee',None)]:
            q=f'How many beads did Tara give {suffix}?'
            d=m.decide(q)
            self.assertEqual(d.value,expected)
            if expected:self.assertTrue(m.verify(q,d))
