import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from cemm_sapiens import Sapiens
from cemm_sapiens.proof import covers_question
from cemm_sapiens.constraints import check_source

class Integrated(unittest.TestCase):
    def expect(self,c,q,want):
        d=c.decide(q)
        self.assertEqual(d.value,want,(q,d.missing))
        if want is not None:self.assertTrue(c.verify(q,d))
        return d
    def test_inverse(self):
        for person,material in [('Ali','paper'),('Nora','wood')]:
            c=Sapiens().read(f'{person} made a boat out of {material}.')
            q='What was the boat made of?'
            d=self.expect(c,q,material)
            self.expect(c,'Who made the boat?',person)
            forged=tuple(tuple(tuple('actor' if x=='origin' else x for x in g)
                               for g in branch) for branch in d.program)
            self.assertFalse(covers_question(c.current,q,forged))
    def test_scope(self):
        for first,last in [('on','off'),('off','on')]:
            c=Sapiens().read(f'Sara turned {first} the light. Ben turned it {last}.')
            self.expect(c,f'Is the light {last} now?',True)
            self.expect(c,f'Is the light {first}?',False)
            self.expect(c,f'Was the light {first} at first?',True)
            self.expect(c,f'Was the light {last} at first?',False)
        c=Sapiens().read('The light was on. Ben did not turn it off.')
        self.expect(c,'Is the light on?',True)
        c=Sapiens().read('The light was not on.')
        self.expect(c,'Is the light on?',False)
        c=Sapiens().read('The kettle was on. The kettle was off.')
        self.expect(c,'Is the kettle off?',True)
        c=Sapiens().read('The kettle was on the table.')
        self.assertFalse(any(s.relation=='mode' for s in c.current.k.states))
    def test_possession(self):
        c=Sapiens().read('Ada had a book. Ada gave the book to Ben.')
        q='Who had the book at first?'
        d=self.expect(c,q,'Ada')
        self.assertFalse(covers_question(c.current,q,((d.program[0][0][:4],),)))
        self.expect(c,'Who has the book now?','Ben')
        c=Sapiens().read('The bag was red. Ben found the bag.')
        self.expect(c,'Who had the bag at first?',None)
    def test_nominal(self):
        c=Sapiens().read('Dad made two cheese sandwiches.')
        self.expect(c,'Who made the sandwiches?','Dad')
        self.expect(c,'How many sandwiches did Dad make?',2)
        self.assertEqual(len(c.current.claims),1)
    def test_reason_and_ambient(self):
        c=Sapiens().read('A truck stopped because the goat was in the way.')
        self.expect(c,'Why did the truck stop?','the goat was in the way')
        c=Sapiens().read('His train was late. It was almost dark when the train arrived.')
        self.expect(c,'Was the train late?',True)
        # The when-clause factors into its own finite clause, so
        # the ambient setting resolves instead of blocking.
        self.assertTrue(any(x.op=='arrive' for x in c.current.claims))
    def test_selection(self):
        for agent,expected in [('stone',None),('girl','girl')]:
            c=Sapiens()
            c.teach_selection('eat','actor',['person','animate'],source='guide')
            c.read(f'The {agent} ate a sandwich.')
            self.expect(c,'Who ate a sandwich?',expected)
            c.retract('guide')
            self.expect(c,'Who ate a sandwich?',agent)
    def test_attachment(self):
        c=Sapiens().read('Ada saw a boy with a bag.',source='tale')
        self.assertIsNone(c.current.attachments['r1.0'][1])
        c.read('The boy had the bag.',source='owner')
        self.assertIn('item/with',dict(c.current.claims[0].roles))
        c.retract('owner')
        self.assertIsNone(c.current.attachments['r1.0'][1])
    def test_transition_rebind_and_retract(self):
        for owner in ['Ada','Mia']:
            c=Sapiens()
            c.teach_transition('carry',requires=[('owner','item','actor')],
                               effects=[('carrier','item','actor')],source='lesson')
            c.observe('box','owner',owner,source='prior')
            c.read('Ada smiled. Mia laughed. She carried the box.',source='report')
            q='Who carried the box?'
            d=self.expect(c,q,owner)
            self.assertTrue({'prior','lesson','report'}<=set(d.evidence))
            self.assertEqual([c.current.display(s.value) for s in c.current.k.states if s.relation=='carrier'],[owner])
            with TemporaryDirectory() as folder:
                p=Path(folder)/'journal'
                c.save(p)
                c=Sapiens.load(p)
                self.expect(c,q,owner)
            c.retract('prior')
            self.assertFalse(c.verify(q,d))
            self.expect(c,q,None)
            self.assertFalse(any(s.relation=='carrier' for s in c.current.k.states))
    def test_explicit_report_conflicting_with_precondition(self):
        c=Sapiens()
        c.teach_transition('carry',requires=[('owner','item','actor')],
                           effects=[('carrier','item','actor')],source='lesson')
        c.observe('box','owner','Ada',source='prior')
        c.read('Mia carried the box.',source='report')
        self.assertTrue(any(r[-1]=='opposed' for r in c.current.blocked))
        self.assertFalse(any(s.relation in ('carrier','custody') for s in c.current.k.states))
    def test_batch(self):
        c=Sapiens().read_batch([('left','Mia took a ball.'),('right','Alex found a book.')])
        self.expect(c,'Who took a ball?','Mia')
        c.retract('left')
        self.expect(c,'Who took a ball?',None)
        self.expect(c,'Who found a book?','Alex')
    def test_independent_witness(self):
        c=Sapiens().read('Ada thanked Ben.')
        v=c.current;uid=v.claims[0].uid
        e=v.k._event_index[uid]
        self.assertTrue(check_source(v,v.records[0],uid))
        e.roles['actor'],e.roles['item']=e.roles['item'],e.roles['actor']
        self.assertFalse(check_source(v,v.records[0],uid))
    def test_event_and_phase(self):
        c=Sapiens().read('Rita and her cousin were telling stories in bed.')
        self.expect(c,'Who was telling stories with Rita?','cousin')
        c=Sapiens().read('Maya read a book. She closed it.')
        self.expect(c,'What did she close?','book')
    def test_no_unsupported_event(self):
        c=Sapiens().read('The vet pulled the thorn out with tweezers.')
        self.expect(c,'What did the vet use to pull out the thorn?','tweezers')
        self.assertEqual([x.op for x in c.current.claims],['pull'])
    def test_lexical_saturation(self):
        c=Sapiens().read('Tina played hide and seek.')
        self.expect(c,'What did Tina play?','hide and seek')
        self.assertEqual([e.op for e in c.current.claims],['play'])
        c=Sapiens().read('Jim was holding up a toy train.')
        d=self.expect(c,'What was Jim holding?','toy train')
        self.assertIn(('phase','?event','ongoing'),d.program[0])
        self.assertFalse(covers_question(c.current,'What was Jim holding?',
                         (tuple(t for t in d.program[0] if t[0]!='phase'),)))
