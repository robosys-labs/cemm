import unittest, json
from engine import Machine
from bilateral import Reader
from scoring import norm
T="Mara carried a lantern. She placed it on the desk."
Q="What did Mara place on the desk?"
class Bind(unittest.TestCase):
    def check(self,t,q,**kw):
        m=Machine();m.retain(t);before=m.dump()
        z=Reader(**kw).read(m,q)
        self.assertEqual(m.dump(),before)
        return z
    def test_pair(self):
        z=self.check(T,Q)
        self.assertEqual(z.metrics['route'],'meaning')
        self.assertEqual(z.metrics['sites'],[1,2])
        self.assertEqual(norm(z.reply.a),'lantern')
        self.assertEqual(z.metrics['projection']['binding7']['outcome'],'resolved')
    def test_remove(self):
        m=Machine();m.retain(T);old=m.dump()
        for k in [1,2]:
            n=Machine.load(old);n.withdraw(k,'document')
            self.assertNotEqual(Reader().read(n,Q).metrics['route'],'meaning')
            self.assertEqual(Reader().read(n,Q,asof=2).metrics['sites'],[1,2])
    def test_unknown(self):
        self.assertEqual(self.check("She placed it on the desk.",Q).reply.status,"clarify")
    def test_place(self):
        z=self.check(T,"Where did Mara place the lantern?")
        self.assertEqual(z.metrics["sites"],[1,2])
        self.assertEqual(norm(z.reply.a),'desk')
    def test_reject(self):
        for t in ["Mara carried a lantern. Mara carried a vase. She placed it on the desk.",
            "Mara did not carry a lantern. She placed it on the desk.",
            "Mara carried a lantern. She did not place it on the desk.",
            "If Mara carried a lantern, she smiled. She placed it on the desk."]:
            with self.subTest(t=t):
                self.assertNotEqual(self.check(t,Q).metrics['route'],'meaning')
    def test_wrong_anchor(self):
        self.assertNotEqual(self.check(T,Q.replace('Mara','Sam')).metrics['route'],'meaning')
    def test_review(self):
        from interpretation7 import Reviews
        h=Reviews();z=self.check(T,Q,reviews=h,domain='lab')
        h.reject(z,'r1','lab')
        other="Tina carried a parcel. She placed it on the desk."
        q=Q.replace('Mara','Tina')
        self.assertEqual(self.check(other,q,reviews=Reviews.load(h.dump()),domain='lab').reply.status,'clarify')
        self.assertEqual(self.check(other,q,reviews=h,domain='other').metrics['route'],'meaning')
        h.revoke('r1')
        self.assertEqual(self.check(other,q,reviews=h,domain='lab').metrics['route'],'meaning')
    def test_isolated(self):
        self.assertNotEqual(self.check(T,Q,interpretations=False).metrics['route'],'meaning')
    def test_student(self):
        from student7 import Interpreter
        import torch
        torch.set_num_threads(1)
        net=Interpreter(20).eval()
        x=torch.ones((1,10,10),dtype=torch.long)
        y=net(x,x)
        self.assertEqual([tuple(t.shape) for t in y],[(1,10,3),(1,10,7),(1,10,32)])

    def test_location_direction(self):
        for t in ['in','near','at','to']:
            self.assertNotEqual(self.check(T,Q.replace('on the',t+' the')).metrics['route'],'meaning')
    def test_type_address(self):
        z=self.check('Mara is a pilot. '+T,Q.replace('Mara','the pilot'))
        self.assertEqual(z.metrics['sites'],[1,2,3])
        self.assertEqual(norm(z.reply.a),'lantern')
    def test_category(self):
        z=self.check("Mara was a pilot. She carried a lantern. She placed it on the desk.","Which pilot placed the lantern on the desk?")
        self.assertEqual(z.metrics['sites'],[1,2,3])
        self.assertEqual(z.reply.a,'Mara')
    def test_competing_names(self):
        z=self.check('Ben looked at Tara. '+T,Q)
        self.assertNotEqual(z.metrics['route'],'meaning')
    def test_plural_learning(self):
        from interpretation7 import Reviews
        h=Reviews();kw=dict(reviews=h,domain='study')
        t='Nora found the keys. She hid them.';q='What did Nora hide?'
        z=self.check(t,q,**kw)
        self.assertEqual(z.metrics['projection']['binding7']['outcome'],'uncertain')
        h.teach(z,'plus','study',True)
        t='Tina found some books. She packed them.';q='What did Tina pack?'
        a=self.check(t,q,**kw)
        self.assertEqual(a.metrics['route'],'meaning')
        self.assertEqual(a.metrics['sites'],[1,2])
        self.assertNotIn('Nora',h.dump())
        h.reject(a,'minus','study')
        self.assertEqual(self.check(t,q,**kw).metrics['projection']['binding7']['outcome'],'review conflict')
        h.revoke('minus')
        n=Machine();n.retain(t);r=Reader(**kw)
        self.assertNotEqual(r.read(n,q,asof=n.clock).metrics['route'],'meaning')
        with self.assertRaises(ValueError):h.teach(z,'plus','study',True)
    def test_passive(self):
        z=self.check('Ira carried a box. It was painted by Lena.','What did Lena paint?')
        self.assertEqual(norm(z.reply.a),'box')
        self.assertEqual(z.metrics['sites'],[1,2])

    def test_pair_subject(self):
        z=self.check('Lena and Ben walked to school. They carried books in the park.','What did Lena and Ben carry in the park?')
        self.assertEqual(z.metrics['sites'],[1,2])
        self.assertEqual(z.metrics['route'],'meaning')
        self.assertEqual(norm(z.reply.a),'books')
    def test_pair_confounds(self):
        q='What did Lena and Ben carry in the park?'
        for head in ('Lena and Vera walked to school.', 'Lena or Ben walked to school.', 'Lena met Ben at school.','Lena and Ben met two boys.','Lena and Ben and Jane walked to school.'):
            with self.subTest(head=head):
                self.assertNotEqual(self.check(head+' They carried books in the park.',q).metrics['route'],'meaning')
