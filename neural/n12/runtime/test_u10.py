import unittest
from debug_nucleus import capture
from engine import Machine
from questions import ask
from reading import charts_for
from nucleus.atoms import Kind

class NativeReader(unittest.TestCase):
    def test_owned_topic(self):
        t='My aunt has a garden. She grows roses. She works in the greenhouse. My aunt says I could work downtown.'
        q='Where does Aunt work?'
        r=capture(t,q,['in the greenhouse'])
        self.assertTrue(r['match'])
        self.assertEqual(set(r['result']['candidates'][0]['support']),{1,2,3})
        self.assertTrue(all(c['answer']!='in the greenhouse' for c in r['cuts'] if c['site']==2))
        self.assertIn('conditional',r['result']['candidates'][0]['assumption'])
        for change in ['She might work','She does not work','If she works']:
            trial=capture(t.replace('She works',change),q,[],0)
            self.assertFalse(trial['result'].get('native',{}).get('joins'))
        conflict=capture(t.replace('She grows roses','She meets Lena'),q,[],0)
        self.assertFalse(conflict['result'].get('native',{}).get('joins'))
    q='The showcase features performances from what French violinist?'
    part='The showcase features performances from Jan Drew, Ola Wynn and Iris Fox.'
    desc='Ada Moon (born 1982), known publicly as Ola Wynn, is a French violinist.'
    def read(self,*parts):
        m=Machine()
        for t in parts:m.retain(t)
        before=m.dump()
        a=ask(m,self.q,0,audit=True)
        self.assertEqual(m.dump(),before)
        self.assertFalse(m.view(0).history)
        return m,a
    def test_address_bound(self):
        m=Machine()
        m.retain('Ada Moon is a singer. Ada Moon designed Delta.')
        v=m.view(0)
        self.assertTrue(v.a.rows[Kind.ENTITY])
        charts_for(v,'local')
        g=v.reading_graph
        rows=[a for a in g.mentions.values() if a.label=='ada moon']
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[0].ref,rows[1].ref)
        for row in rows:
            self.assertEqual(row.ref.kind,Kind.ENTITY)
            self.assertEqual(v.a.get(row.expr).args[0],v.decisions[row.site].observation)
        self.assertFalse(v.resolve('Ada Moon'))
        self.assertFalse(v.ids)
        self.assertFalse(v.history)
    def test_visibility(self):
        m=Machine()
        m.retain('Ava works in Bonn.',scope='team',source='desk',at=3)
        self.assertFalse(m.view(2).a.rows[Kind.ENTITY])
        self.assertFalse(m.view(3,source='other').a.rows[Kind.ENTITY])
        v=m.view(3)
        self.assertTrue(v.a.rows[Kind.ENTITY])
        charts_for(v,'local')
        self.assertFalse(v.reading_graph.mentions)
        charts_for(v,'team')
        self.assertEqual(len(v.reading_graph.mentions),len(v.a.rows[Kind.ENTITY]))
        m.withdraw(1,'desk')
        self.assertFalse(m.view(3).a.rows[Kind.ENTITY])
    def test_budget(self):
        from identities import ReadingGraph
        m=Machine()
        m.retain('Ava met Theo. Mara met Bill.')
        v=m.view(0)
        _,charts,_=charts_for(v,'local')
        graph=ReadingGraph(v,charts,limit=1)
        self.assertTrue(graph.incomplete)
        self.assertEqual(len(graph.mentions),1)
    def test_guarded_alias(self):
        m,a=self.read(self.part,self.desc)
        self.assertEqual(a.a,'Ola Wynn')
        self.assertEqual(a.details['operation'],'participant description')
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,2})
        self.assertIn('alias',a.details['candidates'][0]['assumption'])
        self.assertEqual(a.details['answer_state'],'hypothetical')
        m.withdraw(2,'document')
        self.assertNotEqual((ask(m,self.q,0,audit=True).details or {}).get('operation'),'participant description')
        self.assertEqual(ask(m,self.q,0,asof=2,audit=True).a,'Ola Wynn')
    def test_direct_and_competing(self):
        t='Ola Wynn is a French violinist.'
        _,a=self.read(self.part,t)
        self.assertEqual(a.details.get('operation'),'participant description')
        _,a=self.read(self.part,t,'Iris Fox is a French violinist.')
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'Ola Wynn','Iris Fox'})
    def test_restrictions_and_ownership(self):
        for t in ['Ola Wynn might be a French violinist.', 'Ola Wynn is not a French violinist.',
                  'Ola Wynn is a former French violinist.', '"Ola Wynn is a French violinist."',
                  'Ola Wynn is a French violinist or a dancer.', 'Ola Wynn is a French violinist. Ola Wynn is not a violinist.',
                  'Ana, not known as Ola Wynn, is a French violinist.']:
            _,a=self.read(self.part,t)
            self.assertNotEqual((a.details or {}).get('operation'),'participant description',t)
        for prefix in ['If ', 'Perhaps ', 'They said ', 'According to Lou, ', '"']:
            _,a=self.read(prefix+self.part,'Ola Wynn is a French violinist.')
            self.assertNotEqual((a.details or {}).get('operation'),'participant description',prefix)
        m=Machine()
        m.retain(self.part)
        m.retain(self.desc,source='other')
        self.assertNotEqual((ask(m,self.q,0).details or {}).get('operation'),'participant description')
    def test_original_unedited(self):
        from pathlib import Path
        import json
        row=json.loads(Path(__file__).with_name('evaluation').joinpath('debug_cases.json').read_text())[0]
        r=capture(row['text'],row['question'],row['expected'],0)
        self.assertTrue(r['match'])
        c=r['result']['candidates'][0]
        self.assertEqual(set(c['support']),{3,5})
        self.assertTrue(r['atoms']['EXPR'][c['expr']]['args'][-1]['ref'].startswith('ENTITY/'))
        self.assertTrue(r['result']['native']['joins'])

