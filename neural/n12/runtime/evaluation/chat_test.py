"""Disposable HTTP tests. Run python -B u5lab/chat_test.py from a clean checkout."""
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import sys,unittest

here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here if (here/'chat.py').is_file() else here/'U5'))
import chat

class Quiet(chat.App):
    def log_message(self,*args):pass

class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=chat.HTTPServer(('127.0.0.1',0),Quiet)
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
        cls.thread=Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        chat.path=Path(tmp.name)/'journal.json'
        chat.m,scenario=chat.story()
        chat.receipt=scenario['frames'][6]['asof']

    def post(self,q,origin='http://localhost:8148',**kw):
        data=urlencode(dict(t=14,q=q,**kw)).encode()
        with urlopen(Request(self.url,data,{'Origin':origin}),timeout=10) as r:
            return r.read().decode().split('<pre>',1)[1].split('</pre>',1)[0]

    def test_read_before_command_routing(self):
        n=chat.m.clock+1
        text='/read Who asked?\r\nMira wrote A | B. <script>failed()</script>'
        out=self.post(text)
        self.assertIn('Retained as unverified prose',out)
        self.assertNotIn('<script>',out)
        self.assertIn('&lt;script&gt;',out)
        self.assertGreater(chat.m.clock,n)
        e=chat.m.record(n)
        self.assertEqual(e['mode'],'reading')
        self.assertEqual(e['source'],'document')
        self.assertFalse(e['verified'])
        self.assertFalse(chat.m.view(14).decisions[n].writes)
        self.assertIn('Retained for reading',self.post('/inspect '+str(n)))
        cut=chat.m.clock
        self.assertIn('Withdrew',self.post('/withdraw '+str(n)))
        self.assertIn('Check input',self.post('/inspect '+str(n)))
        self.assertIn('Retained for reading',self.post('/inspect '+str(n),k=cut))
        self.assertEqual(chat.m.dump(),chat.Machine.load(chat.path.read_text()).dump())

    def test_boundaries(self):
        cut=chat.m.clock
        with self.assertRaises(HTTPError) as err:
            self.post('/read first',origin='http://example.invalid')
        self.assertEqual(err.exception.code,403)
        for kw in ({'k':cut},{'trip':1}):
            self.assertIn('current base journal',self.post('/read Meet me.',**kw))
        self.assertIn('Check input',self.post('/read '+'x'*8193))
        self.assertIn('Check input',self.post('/withdraw 10'))
        self.assertEqual(chat.m.clock,cut)
        self.assertIn('Retained as unverified prose',self.post('/read '+'sun '*1800))

    def test_safe_candidate_presentation(self):
        c=dict(text='</pre><b>text</b>',role='place',start=3,end=7,
               score=.675,source='document')
        reply=SimpleNamespace(a='text',status='guess',details={'candidates':[c]})
        with patch.object(chat,'ask',return_value=reply):
            out=self.post('How many?')
        self.assertIn('My best guess',out)
        self.assertIn('[3, 7)',out)
        self.assertIn('0.675',out)
        self.assertNotIn('<b>',out)
        self.assertIn('&lt;b&gt;',out)
        self.assertFalse(chat.path.exists())

    def test_real_question(self):
        self.post('/read Mira planted three trees by the river.')
        n=chat.m.clock
        chat.m=chat.Machine.load(chat.path.read_text())
        q='How many trees did Mira plant?'
        out=unescape(self.post(q))
        self.assertIn('My best guess',out)
        self.assertIn('Source candidates',out)
        self.assertIn('three',out.splitlines()[1].casefold())
        self.assertEqual(chat.m.clock,n)
        self.post('/withdraw '+str(n))
        self.assertNotIn('Source candidates',self.post(q))
        self.assertEqual(out,unescape(self.post(q,k=n)))

    def test_inverse_rivals_keep_separate_sources(self):
        q='Who gave the kite to Nia?'
        self.post('/read Kai gave the kite to Nia.')
        first=chat.m.clock
        self.assertIn('My best guess is Kai',self.post(q))
        self.post('/read Tao gave the kite to Nia.')
        second=chat.m.clock
        result=self.post(q)
        self.assertIn('Which occurrence',result)
        self.assertNotIn('best guess',result)
        for n in (first,second):
            self.assertIn(f'document #{n} [0, 3)',result)
        self.post('/withdraw '+str(second))
        self.assertIn('My best guess is Kai',self.post(q))
        self.assertEqual(result,self.post(q,k=second))
        self.assertIn('best guess',self.post('Did Obi move?'))

    def test_followup_and_revision(self):
        self.post('/read The capital of Rewa is Aru.')
        q='Who is the mayor of the capital of Rewa?'
        self.assertIn('mayor of Aru?',self.post(q))
        self.post('The mayor of Aru is Nia.')
        n=chat.m.clock
        chat.m=chat.Machine.load(chat.path.read_text(encoding='utf8'))
        self.assertIn('My best guess is Nia',self.post(q))
        self.post(f'/correct {n} The mayor of Aru is Nura.')
        self.assertIn('My best guess is Nura',self.post(q))
        self.assertIn('My best guess is Nia',self.post(q,k=n))
        self.post(f'/withdraw {chat.m.clock}')
        self.assertIn('mayor of Aru?',self.post(q))

if __name__=='__main__':unittest.main()
