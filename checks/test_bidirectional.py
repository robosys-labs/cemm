"""End-to-end tests of the same kernel operations through natural text."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from cemm_sapiens import Sapiens,BeliefKernel
from cemm_sapiens.proof import validate

class Integrated(unittest.TestCase):
    def expect(self,c,q,value):
        d=c.decide(q)
        self.assertEqual(d.value,value,(q,d.missing,d.alternatives))
        if value is not None:self.assertTrue(c.verify(q,d))
        else:self.assertIn(d.status,('unknown','unresolved'))
        return d

    def test_collective(self):
        c=Sapiens().read('Mara and her aunt walked to the bakery. They bought a cake.')
        v=c.current
        a,b=(dict(x.roles)['actor'] for x in v.claims)
        self.assertEqual(a,b)
        self.assertEqual({v.display(x) for x,_ in v.k.collection_members(a)},{'Mara','aunt'})
        self.expect(c,'Who walked with Mara?','aunt')
        self.expect(c,'Where did Mara walk?','bakery')
        self.expect(c,'What did they buy?','cake')
        self.expect(c,'Who walked with Tom?',None)

    def test_nested(self):
        c=Sapiens().read('The kitten slept on a rug near the fire.')
        self.expect(c,'Where is the rug?','near fire')
        self.expect(c,'Did the kitten sleep near the rug?',None)
        self.expect(c,'Did the kitten sleep on the rug?',True)
        self.expect(c,'Where did the kitten sleep?','rug')

    def test_derived_state(self):
        c=Sapiens().read('A ball is in a bag under the desk.')
        self.expect(c,'Where is the bag?','under desk')
        self.expect(c,'Where is the ball?','bag')
        self.expect(c,'Is the ball in the bag?',True)

    def test_clause_boundaries(self):
        c=Sapiens().read('A dog ran under the table and the boy closed the gate.')
        self.expect(c,'Where did the dog run?','under table')
        self.expect(c,'Who closed the gate?','boy')
        self.expect(c,'Did the dog close the gate?',None)
        self.assertTrue(all(c.nucleus.reconstruct(x.uid)['complete'] for x in c.current.claims))

    def test_result(self):
        c=Sapiens().read('Iris was cold, so she closed the window.')
        self.expect(c,'What did Iris close?','window')
        self.expect(c,'Why did Iris close the window?','Iris was cold')

    def test_reverse_and_unsupported(self):
        c=Sapiens().read('Tom filled a pot with milk.')
        q='What did Tom fill with milk?'
        d=self.expect(c,q,'pot')
        self.expect(c,'What did Tom fill with sand?',None)
        k=c.nucleus
        uid=c.current.claims[0].uid
        roles=k._event_index[uid].roles
        roles['item'],roles['actor']=roles['actor'],roles['item']
        self.assertFalse(k.reconstruct(uid)['complete'])
        self.assertFalse(validate(c.current,d))

    def test_compound_persistence_and_retraction(self):
        c=Sapiens().read('Tara waited at the train station with her father.',source='book')
        q='Where did Tara wait?'
        self.expect(c,'Who waited with Tara?','father')
        d=self.expect(c,q,'train station')
        uid=c.current.claims[0].uid
        k=BeliefKernel.load(json.loads(json.dumps(c.nucleus.export())))
        self.assertEqual(k.reconstruct(uid),c.nucleus.reconstruct(uid))
        k.readings[uid]['anchors'].pop()
        self.assertFalse(k.reconstruct(uid)['complete'])
        self.assertNotEqual(k.readings,c.nucleus.readings)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'record'
            c.save(path)
            c=Sapiens.load(path)
            self.expect(c,q,'train station')
            c.retract('book')
            self.assertFalse(c.verify(q,d))
            self.assertFalse(c.nucleus.readings)
            self.expect(c,q,None)

    def test_coordination_requires_local_evidence(self):
        c=Sapiens().read('Jane followed the rabbit all the way home.')
        self.expect(c,'What did Jane follow?','rabbit')
        self.assertFalse(c.nucleus.collections)
        # The trailing locative (``home``) attaches as the event's
        # location instead of being left unattached.
        self.assertIn('location',dict(c.current.claims[0].roles))
        c=Sapiens().read('Kim carried a bag and a bottle.')
        self.expect(c,'What did Kim carry?','bag and bottle')
        group=dict(c.current.claims[0].roles)['item']
        self.assertEqual(len(c.nucleus.collection_members(group)),2)

    def test_tentative_identity(self):
        c=Sapiens().read('A little boy named Jim was hungry. He found a banana in the kitchen.')
        self.expect(c,'What did Jim find?','banana')
        self.assertEqual(c.current.resolve('Jim'),(dict(c.current.last[-1].roles)['actor'],))

    def test_agent_cannot_drop(self):
        c=Sapiens().read('May lifted a shoe. Jo lifted a cup.')
        d=self.expect(c,'What did May lift?','shoe')
        self.assertTrue(any(t[0]=='role' and t[2]=='actor' for t in d.program[0]))
        self.expect(c,'What did Jo lift?','cup')

    def test_instrument_is_incident_specific(self):
        c=Sapiens().read('Dad wiped the floor with a towel. Lilly wiped the wall with a cloth.')
        d=self.expect(c,'What did Dad use to wipe the floor?','towel')
        self.expect(c,'What did Lilly use to wipe the floor?',None)
        self.expect(c,'What did Dad use to wipe the wall?',None)
        from cemm_sapiens.proof import covers_question
        self.assertFalse(covers_question(c.current,'What did Lilly use to wipe the floor?',d.program))
