import json, unittest
from debug_nucleus import capture, render
from nucleus.atoms import Kind
from engine import Machine
from questions import ask

T='Jo is a dancer. Jo designed Delta. Nell designed Echo.'
Q='Which dancer designed Echo?'

class Debugger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=capture(T,Q,['Nell'])

    def test_same_cut_and_binding(self):
        r=self.r
        self.assertEqual(set(r['atoms']),{k.name for k in Kind})
        self.assertGreater(len(r['atoms']['ENTITY']),0)
        self.assertTrue(r['sessions'][0]['edges'])
        c=r['result']['candidates'][0]
        a,b=[r['atoms']['EXPR'][c[k]] for k in ('request','expr')]
        self.assertEqual(a['args'][:-1],b['args'][:-1])
        self.assertTrue(a['args'][-1]['ref'].startswith('VAR/'))
        self.assertTrue(b['args'][-1]['ref'].startswith('ENTITY/'))
        self.assertEqual(r['records'][0]['claim'],'CLAIM/0')
        self.assertEqual(r['atoms']['EVIDENCE'][0],1)
        self.assertIsInstance(r['atoms']['VALUE'][0][1][0],str)
        self.assertGreater(r['calls']['validation.binding']['count'],0)
        self.assertEqual(r['writes'],0)

    def test_replay_no_label_leaks(self):
        r=self.r
        self.assertEqual(len(r['cuts']),3)
        self.assertTrue(all(c['restored'] for c in r['cuts']))
        wrong=capture(T,Q,['Ari'],limit=0)
        self.assertEqual(wrong['result'],r['result'])
        self.assertFalse(wrong['match'])
        self.assertTrue(wrong['omitted'])
        m=Machine()
        m.retain(T)
        self.assertEqual(ask(m,Q,0,audit=True).a,r['answer'])

    def test_unsafe_text_unknown_and_disputes(self):
        r=capture('Nell is a dancer. Nell is not a dancer. Nell designed Echo.',Q,[],limit=0)
        self.assertIsNone(r['match'])
        self.assertTrue(any(s['negative'] for s in r['sessions']))
        r['question']='</script><script>alert(1)</script>'
        self.assertNotIn(r['question'],render([r]))
        json.dumps(r,allow_nan=False)

    def test_demo_integrity(self):
        from pathlib import Path
        from hashlib import sha256
        root=Path(__file__).parent
        cases=json.loads((root/'evaluation/debug_cases.json').read_text(encoding='utf-8-sig'))
        runs=json.loads((root/'evidence/nucleus_traces.json').read_text())
        self.assertEqual(len(runs),17)
        self.assertEqual(runs[2]['source'],runs[3]['source'])
        self.assertEqual([r['answer'] for r in runs[2:4]],['FC Chiasso','Andrea Locatelli'])
        self.assertEqual([m['rank'] for m in runs[0]['matches'] if m['text']=='The Weeknd'],[5,17])
        self.assertEqual(runs[1]['events'][2]['line'],423)
        for c,r in zip(cases,runs,strict=True):
            self.assertEqual(r['source'],sha256(c['text'].encode()).hexdigest())
            self.assertFalse(r['omitted'] or r['writes'])
            self.assertTrue(all(x['restored'] for x in r['cuts']))
            self.assertEqual(len(r['cuts']),len(r['records']))
            for a in r['atoms']['EXPR']:
                for ref in [a['head'],*a['args']]:
                    k,n=ref['ref'].split('/')
                    self.assertEqual(ref['space'],r['space'])
                    self.assertLess(int(n),len(r['atoms'][k]))

