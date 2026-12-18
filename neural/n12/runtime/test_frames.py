"""Adversarial inversions tested at the role constraint boundary."""
from types import SimpleNamespace
import unittest
from engine import BUILTINS, Machine
from frames import bindings

class InverseTests(unittest.TestCase):
    def setUp(self):
        self.m=Machine()

    def chart(self,parts,q,scope='local'):
        words=[]
        for j,part in enumerate(parts):
            for w in part.split():
                words.append(SimpleNamespace(raw=w,i=len(words),site=1,clause=j))
        hits,veto=bindings(self.m.view(0),words,q,scope)
        return [(' '.join(w.raw for w in words[l:r+1]),role) for l,r,role in hits],veto

    def test_invert(self):
        source=['Nell gave a red kite to Tam','Tam gave a red kite to Nell']
        for q,value,slot in [('Who gave the red kite to Nell?','Tam','actor'),
                             ('What did Nell give to Tam?','red kite','item'),
                             ('Who did Nell give the red kite to?','Tam','to'),
                             ('To whom did Nell give the red kite?','Tam','to')]:
            with self.subTest(query=q):
                self.assertEqual(self.chart(source,q),([(value,slot)],{int(slot!='actor')}))

    def test_separate_transfer_sites(self):
        self.assertEqual(self.chart(['Nell gave Tam the red kite','the red kite was given by Zed to Raj',
                                     'Raj received the red kite from Pete'],'Who gave the red kite?'),
                         ([('Nell','actor'),('Zed','actor'),('Pete','actor')],set()))

    def test_movement(self):
        self.assertEqual(self.chart(['Lin moved the box to Tam','Lin moved from Enugu to Port Harcourt',
                                     'Lin never went to Lagos','Lin might go to Jos','if Lin moved to Ono'],
                                    'Where did Lin move?'),([('Port Harcourt','to')],{0,2,3,4}))
        self.assertEqual(self.chart(['Lin moved the box to Tam','Lin moved to Lagos'],
                                    'Where did Lin move the box?'),([('Tam','to')],{1,}))

    def test_uncertain_actor(self):
        self.assertEqual(self.chart(["Pat didn't give the pen to Sam","but Mel gave the pen to Sam",
                                    'Kai will give the pen to Sam','Sam gave the pen to Pat'],
                                    'Who received the pen?'),([('Sam','to'),('Pat','to')],{0,2}))

    def test_ownership(self):
        self.assertEqual(self.chart(['The cabin was owned by Rey','Cal owns the box'],
                                    'Who owns the cabin?'),([('Rey','value')],{1}))
        self.assertEqual(self.chart(['The cabin was owned by Rey','Cal owns the box'],
                                    'What does Rey own?'),([('cabin','subject')],{1}))

    def test_taught_scope(self):
        self.m.entity('n','Nen',aliases=['Neno'])
        n=self.m.teach('hax',**BUILTINS['give'])
        ctx=['Neno hax the stone to Kel']
        q='Who did Nen give the stone to?'
        self.assertEqual(self.chart(ctx,q),([('Kel','to')],set()))
        self.assertEqual(self.chart(ctx,q,'another'),([],set()))
        self.m.withdraw(n)
        self.assertEqual(self.chart(ctx,q),([],set()))

    def test_no_general_veto(self):
        self.assertEqual(self.chart(['Lin might give a box to Jaz'],'Why was Jaz sad?'),([],set()))
        self.assertEqual(self.chart(['Lin might give a box to Jaz'],'Did Jaz move?'),([],set()))

    def test_scanner_offsets(self):
        from prose import words,split
        text="Arlo didn't go to Rim but Arlo moved to New Town last night. Arlo moved to Jur?"
        sites=[]
        for a,raw in split(text):
            n=self.m.propose('unit',{},at=0,mode='reading',raw=raw,meta=dict(start=a,tokens=[]))
            sites.append(self.m.record(n))
        ws=words(sites)
        hits,veto=bindings(self.m.view(0),ws,"Where did Arlo move?")
        self.assertEqual([(text[ws[l].start:ws[r].end],slot) for l,r,slot in hits],[('New Town','to')])
        self.assertEqual(veto,{1,3})

    def test_passive_recipient(self):
        self.assertEqual(self.chart(['Una was given a box by Bas','Una received a box from Ila'],
                                    'Who gave Una a box?'),([('Bas','actor'),('Ila','actor')],set()))
