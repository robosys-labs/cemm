"""Focused acceptance checks for actual learning, source identity and transfer."""
import unittest,json
from cemm import Nucleus,Kind,Learner,Scene,Reading,T,U
from joint_demo import probe
from planning import Planner
from intervention import Directory

def case(who='object',power=True):
    return Scene('zink',{'first':who},[('seal',who,False),('power',who,power)],[('seal',who)])

class Learning(unittest.TestCase):
    def test_proposal_is_not_observation(self):
        l=Learner()
        unknown=l.ask(case())
        self.assertEqual(unknown.answers,(None,))
        with self.assertRaises(TypeError):l.observe(case(),unknown)
        l.observe(case(),Reading((True,),'Alice'))
        self.assertEqual(l.ask(case('B',False)).statuses,('ambiguous',))
        copied=json.dumps(l.events)
        for _ in range(3):l.ask(case('C',False))
        self.assertEqual(copied,json.dumps(l.events))
        with self.assertRaises(ValueError):l.withdraw(1,'Eve')
        l.observe(case('D',False),Reading((False,),'Bob'))
        self.assertEqual(l.ask(case('E',False)).answers,(False,))
        self.assertEqual(l.ask(case('E',False)).sources,(1,2))
        saved=Learner(json.loads(json.dumps(l.events)))
        saved.withdraw(2,'Bob')
        self.assertEqual(saved.ask(case('E',False)).statuses,('ambiguous',))
        self.assertEqual(saved.ask(case('E',False),asof=2),l.ask(case('E',False)))
        saved.observe(case('D',False),Reading((True,),'Bob'))
        self.assertEqual(saved.ask(case('E',False)).answers,(True,))
        self.assertNotIn(2,saved.ask(case('E',False)).sources)
        self.assertEqual(saved.ask(case('E',False),asof=2).answers,(False,))

    def test_no_invented_success_and_no_order_dependence(self):
        l=Learner()
        l.observe(case('B',False),Reading((False,),'world'))
        self.assertEqual(l.ask(case('new')).answers,(None,))
        l.observe(case(),Reading((True,),'world'))
        self.assertEqual(l.ask(case('new')).answers,(True,))
        self.assertEqual(l.ask(case('new',False)).answers,(False,))
        with self.assertRaises(ValueError):l.observe(case(),Reading(('True',),'world'))

    def test_missing_context_and_reinspection(self):
        l=Learner()
        for person,result in [('first',True),('second',False)]:
            l.observe(Scene('link',{'x':person},[('status',person,False)],[('status',person)]),Reading((result,),'world'))
        def query(on):
            return Scene('link',{'x':'new'},[('status','new',False),('visible','new',on)],[('status','new')])
        self.assertIsNone(l.ask(query(True)).answers[0])
        l.inspect(1,[('visible','first',True)],'lens')
        l.inspect(2,[('visible','second',False)],'lens')
        self.assertEqual(l.ask(query(True)).answers,(True,))
        self.assertEqual(l.ask(query(False)).answers,(False,))
        self.assertEqual(l.ask(query(False)).sources,(1,2,3,4))
        bad=l.inspect(1,[('visible','first',False)],'conflicting')
        self.assertEqual(l.ask(query(True)).statuses,('conflict',))
        l.withdraw(bad,'conflicting')
        self.assertEqual(l.ask(query(False)).answers,(False,))
        l.withdraw(1,'world')
        self.assertIsNone(l.ask(query(True)).answers[0])

    def test_ambiguous_trials_are_separate(self):
        a=probe();b=probe(True)
        self.assertEqual([v['log'] for v in a],['ambiguous','supported','ambiguous','supported'])
        self.assertEqual(a[1],a[-1]);self.assertTrue(a[1]['cited'])
        self.assertEqual(b[1]['log'],'ambiguous')

    def test_planner_and_hypothetical_trials(self):
        l=Learner()
        l.observe(case(),Reading((True,),'world'))
        k,models,_=l.fit()
        p=Planner(k)
        f,b,read,_=case('new',False).bind(k)
        self.assertEqual({p.predict(m,f,b,read) for m in p.models},{(k.v(True),),(k.v(False),)})
        self.assertEqual(len(l.events),1)
        with self.assertRaises(ValueError):l.design(case(),{('seal','object'):[True]},case())
        self.assertIsNone(l.design(case(),{},case())[0])
        self.assertEqual(l.run({},lambda *_:self.fail('unexpected action'),2),[])

    def test_two_forms_one_learned_effect(self):
        k=Nucleus()
        a,t=k.entity('Ada'),k.entity('ticket')
        f=k.shape('dax',{'left':a,'right':t})
        k.introduce(f)
        def addr(obj):return k.address('owner',obj)
        k.contrast(f,{addr(t):k.entity('none')},{addr(t):a})
        def scenario(verb,reverse):
            owner,item=k.entity('fresh'),k.entity('fresh')
            context=k.a.new(Kind.CONTEXT,'scenario')
            form=k.shape(verb,{'left':item if reverse else owner,'right':owner if reverse else item})
            event,_,_=k.record_form(form,1,ctx=context)
            def ask(at):return k.ask([k.state(addr(item),owner)],t=1,ctx=context,asof=at)
            return ask,event,context
        primary,_,_=scenario('dax',False)
        alias,_,_=scenario('nuri',True)
        self.assertEqual(primary(1).status,'supported')
        self.assertNotEqual(alias(1).status,'supported')
        meaning=k.shape('assign',{'agent':a,'item':t})
        anchor=k.teach(f,meaning,total=True,recorded=2)
        alias_anchor=k.teach(k.shape('nuri',{'left':t,'right':a}),meaning,total=True,recorded=2)
        learned=alias(2)
        self.assertEqual(learned.status,'supported')
        self.assertTrue(all({anchor,alias_anchor}<=why for why in learned.bindings[()]))
        k.withdraw(alias_anchor,3)
        self.assertNotEqual(alias(3).status,'supported')
        self.assertEqual(primary(3).status,'supported')
        self.assertEqual(alias(2).bindings,learned.bindings)
        k.withdraw(anchor,4)
        self.assertEqual(primary(4).status,'supported')

    def test_no_silent_limit(self):
        l=Learner(limit=1)
        l.observe(case(),Reading((True,),'sensor'))
        self.assertEqual(l.ask(case()).statuses,('limit',))
        calls=[]
        with self.assertRaises(OverflowError):
            l.run({0:case('B')},lambda *args:calls.append(args),1)
        self.assertFalse(calls)

if __name__=='__main__':unittest.main()
