"""Regression and counterexample tests. No runtime dependency on this module."""
from unittest import TestCase
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
from cemm_sapiens import Sapiens
from cemm_sapiens.proof import covers_question, validate

class Validation(TestCase):
    def check(self,c,q,expected):
        d=c.decide(q)
        self.assertEqual(d.value,expected,(q,d.status,d.value,d.missing))
        if expected is not None:self.assertTrue(c.verify(q,d))
        else:self.assertIn(d.status,('unknown','unresolved'))
        return d

class Connected(Validation):
    def test_preserve_governor(self):
        c=Sapiens().read('Ada put a coin in the cup. Mia put a ring in the box.')
        d=self.check(c,'What did Ada put in the cup?','coin')
        self.check(c,'What did Mia put in the cup?',None)
        self.check(c,'What did Ada put under the cup?',None)
        self.assertFalse(covers_question(c.current,'What did Mia put in the cup?',d.program))
        self.assertFalse(covers_question(c.current,'What did Ada put in the cup?',
                            ((('qualified','location','?answer','e2','in'),),)))
        self.assertFalse(validate(c.current,replace(d,program=((('event','?event','put'),),))))
    def test_history_distinct_from_location(self):
        c=Sapiens().read('Mia put a coin in the cup. Mia moved the coin to the bed.')
        self.check(c,'What did Mia put in the cup?','coin')
        self.check(c,'Where is the coin now?','bed')
        self.check(c,'Is the coin still in the cup?',False)
    def test_restrict_landmark(self):
        c=Sapiens().read('Oli put a key in a big bag. Oli put a coin in a small bag.',source='story')
        self.check(c,'What did Oli put in the small bag?','coin')
        self.check(c,'What did Oli put in the big bag?','key')
        self.check(c,'What did Oli put in the tall bag?',None)
    def test_scope(self):
        c=Sapiens().read('Ben thought the coin was in the cup. The coin was in the box.')
        self.check(c,'Where did Ben think the coin was?','cup')
        self.check(c,'Did Ben think the coin was in the cup?',True)
        self.check(c,'Did Ben think the coin was in the box?',False)
        self.check(c,'Where is the coin really?','box')
        d=c.decide('Where is the coin really?')
        self.assertFalse(covers_question(c.current,'Where did Ben think the coin was?',d.program))
    def test_quantity_is_not_action(self):
        c=Sapiens().read('Ada had five apples. Ada gave two apples to Ben.')
        self.check(c,'How many apples did Ada eat?',None)
        self.check(c,'How many apples did Ada give to Ben?',2)
        self.check(c,'How many apples does Ada have now?',3)
        self.check(c,'How many apples did Ada have at first?',5)
        self.check(c,'Did Ada give three apples to Ben?',False)
    def test_named_cut(self):
        c=Sapiens().read('In the morning the ball was red. At lunch Ada painted it blue. In the evening Ada painted the ball green.')
        self.check(c,'What color was the ball before breakfast?',None)
        self.check(c,'What color was the ball before lunch?','red')
        self.check(c,'What color was the ball just before the evening?','blue')
        self.check(c,'What color was the ball after lunch?','blue')
    def test_witnessed_cause(self):
        for s in ['Ada opened the door because Leo knocked.','Because Leo knocked, Ada opened the door.']:
            c=Sapiens().read(s,source='book')
            self.check(c,'Why did Ada open the door?','Leo knocked')
            self.check(c,'Why did Ada open the gate?',None)
        c=Sapiens().read('When Leo knocked, Ada opened the door.')
        self.assertFalse(c.nucleus.causes)
        self.check(c,'Why did Ada open the door?',None)
    def test_control(self):
        c=Sapiens().read('Ada wanted to eat the cake.')
        self.check(c,'Did Ada want to eat the cake?',True)
        self.check(c,'Did Ada eat the cake?',None)
    def test_coordination(self):
        for link in (' and ','. Leo '):
            c=Sapiens().read('Leo found the ball under a chair'+link+'gave it back to Mia.')
            self.check(c,'Who found the ball?','Leo')
            d=c.decide('What did Leo give to Mia?')
            # A uniquely centred patient is now an executable discourse
            # constraint.  The locative rival remains visible probabilistically
            # without preventing the grammatically grounded answer.
            self.assertEqual((d.status,d.value),('supported','ball'))
            self.assertGreater(dict(d.probabilities)['chair'],0.)
            self.assertTrue(c.verify('What did Leo give to Mia?',d))
            self.assertFalse(any(c.current.display(dict(x.roles).get('actor'))=='chair' for x in c.current.claims))
    def test_enclosure(self):
        c=Sapiens().read('Ada put a ring in a cup. Ada put the cup in a box.')
        self.check(c,'Is the ring inside the box?',True)
        c.read('Ada moved the cup to the shelf.')
        self.check(c,'Is the ring inside the box?',None)

class Learning(Validation):
    # Single episode with a novel predicate. All transitions are supplied in prose.
    facts=['Ada nalled a cup to Ben.','After that Ben had the cup and Ada did not.',
           'Mia nalled a ball to Leo.','After that Leo had the ball and Mia did not.',
           'Today Kofi nalled a shell to Eva.']
    query='Who had the shell after Kofi nalled it?'
    def test_delivery(self):
        for sentence in (False,True):
            for named in (False,True):
                c=Sapiens()
                for s in self.facts if sentence else [' '.join(self.facts)]:
                    c.read(s,source='story' if named else None)
                self.check(c,self.query,'Eva')
    def test_dependency_cut(self):
        for i in range(1,5):
            c=Sapiens().read(' '.join(self.facts),source='one')
            d=self.check(c,self.query,'Eva')
            c.withdraw(i)
            self.check(c,self.query,None)
            self.assertFalse(c.verify(self.query,d))
    def test_correction_save_and_reteach(self):
        c=Sapiens().read(' '.join(self.facts))
        c.correct(2,'Ada kept the cup.',source='revision')
        self.check(c,self.query,None)
        with TemporaryDirectory() as d:
            path=Path(d)/'session'
            c.save(path)
            c=Sapiens.load(path)
            self.check(c,self.query,None)
            c.retract('revision')
            self.check(c,self.query,'Eva')
            c.save(path)
            c=Sapiens.load(path)
            self.check(c,self.query,'Eva')
            c.retract('r4')
            self.check(c,self.query,None)
    def test_nonindependent(self):
        c=Sapiens()
        for label in ['copy1','copy2']:
            c.read(' '.join(self.facts[:2]),source=label)
        c.read(self.facts[-1])
        self.check(c,self.query,None)
