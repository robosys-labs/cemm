"""Local chat exercises the public nucleus and real loopback HTTP server."""
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from cemm_sapiens import Sapiens
from chat.__main__ import server
from chat.session import Conflict, Conversation


class ChatTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'chat.json'
        self.chat = Conversation(self.path)

    def send(self, action, **body):
        state = self.chat.submit(dict(action=action, stamp=self.chat.state()['stamp'], **body))
        return state['turns'][-1] if state['turns'] else None

    def test_answer_evidence_replacement_undo_and_restart(self):
        q = 'Where did the recipient of the toy move?'
        result = self.send('talk', text='Lina owns a toy. She gave it to Amos. Amos moved to Ketu.\n'+q)
        self.assertEqual(result['value'],'Ketu')
        self.assertTrue(result['replay'])
        self.assertTrue({'r1','r2','r3'}<=set(result['evidence']))
        self.assertTrue(any(x.startswith('curriculum:') for x in result['evidence']))
        self.assertEqual(len(result['trace']['observations']),3)
        self.send('correct',id=3,text='Amos moved to Jos.')
        self.chat=Conversation(self.path)
        self.assertEqual(self.send('ask',text=q)['value'],'Jos')
        self.assertEqual(self.chat.state()['turns'][0],result)
        self.send('retract',id=5)
        self.assertEqual(Sapiens.load(self.path).decide(q).value,'Ketu')
        self.send('retract',id=2)
        self.assertIsNone(self.send('ask',text=q)['value'])
        with self.assertRaises(Conflict):self.send('retract',id=2)

    def test_social_turns_are_skill_not_story(self):
        # Pure greetings/thanks are conversational skill responses:
        # they are not written into the reading journal as evidence.
        turn=self.send('talk',text='Hello.')
        self.assertEqual(turn['kind'],'social')
        self.assertIn('help',turn['skill'])
        self.assertEqual(self.chat.state()['sources'],[])
        turn=self.send('talk',text='Thanks!')
        self.assertEqual(turn['skill_kind'],'courtesy')
        self.assertEqual(self.chat.state()['sources'],[])
        # Social questions the reader cannot establish get a labeled
        # skill response while the native answer stays honestly empty.
        turn=self.send('ask',text='How are you?')
        self.assertIsNone(turn['value'])
        self.assertEqual(turn.get('skill_kind'),'wellbeing')
        turn=self.send('ask',text='Who are you?')
        self.assertEqual(turn.get('skill_kind'),'identity')
        # A factual unknown with no social shape carries no skill text.
        turn=self.send('ask',text='Where is Obi?')
        self.assertIsNone(turn['value'])
        self.assertNotIn('skill',turn)
        # A greeting framing real prose still reads the prose.
        turn=self.send('talk',text='Hello. Tom ran. Who ran?')
        self.assertEqual(turn['value'],'Tom')

    def test_ask_is_not_a_story_write(self):
        self.send('ask',text='Where is Obi?')
        self.assertEqual(self.chat.state()['revision'],0)
        self.assertEqual(self.chat.state()['sources'],[])

    def test_live_clarification_and_retraction(self):
        q='Who hit the ball?'
        a=self.send('talk',text='Either Ada or John hit the ball. '+q)
        self.assertEqual(a['status'],'unresolved')
        with self.assertRaises(Conflict):self.send('clarify',choice='Nora')
        self.assertEqual(self.send('clarify',choice='John')['value'],'John')
        self.send('retract',id=2)
        self.assertEqual(self.send('ask',text=q)['status'],'unresolved')

    def test_global_lesson_local_stories(self):
        self.send('teach',word='mip',meaning='kick')
        a=self.send('talk',text='Ren mipped the ball. Who kicked the ball?')
        self.assertEqual(a['value'],'Ren')
        self.assertIn('r1',a['evidence'])
        self.send('new')
        self.assertIsNone(self.send('ask',text='Who kicked the ball?')['value'])
        self.send('retract',id=1)
        self.send('switch',document='d1')
        self.assertIsNone(self.send('ask',text='Who kicked the ball?')['value'])

    def test_conflicting_sources(self):
        self.send('read',text='Lina gave the toy to Amos. Lina did not give the toy to Amos.')
        q='Who gave the toy to Amos?'
        self.assertEqual(self.send('ask',text=q)['status'],'disputed')
        self.send('retract',id=2)
        self.assertEqual(self.send('ask',text=q)['value'],'Lina')

    def test_conflict_or_write_failure_preserves_checkpoint(self):
        stale=self.chat.state()['stamp']
        self.send('read', text='Tom ran.')
        before=self.path.read_bytes()
        with self.assertRaises(Conflict):
            self.chat.submit(dict(action='read',text='Ada ran.',stamp=stale))
        with self.assertRaises(OSError),patch('cemm_sapiens.journal.os.replace',side_effect=OSError()):
            self.send('read', text='Ada ran.')
        self.assertEqual(self.path.read_bytes(),before)

    def test_unrecognized_checkpoint_is_not_overwritten(self):
        Sapiens().save(self.path)
        before=self.path.read_bytes()
        with self.assertRaises(ValueError):Conversation(self.path)
        self.assertEqual(self.path.read_bytes(),before)

    def test_local_server(self):
        with server(self.path) as app:
            thread=Thread(target=app.serve_forever,daemon=True)
            thread.start()
            try:
                def request(path,body=None,**headers):
                    conn=HTTPConnection('127.0.0.1',app.server_port,timeout=10)
                    try:
                        headers['Content-Type']='application/json'
                        conn.request('GET' if body is None else 'POST',path,
                                     None if body is None else json.dumps(body),headers)
                        res=conn.getresponse()
                        return res.status,res.read()
                    finally:
                        conn.close()
                for path in ('/','/app.css','/app.js'):
                    self.assertEqual(request(path)[0],200)
                data=json.loads(request('/api/state')[1])
                payload=dict(action='talk',stamp=data['stamp'],text='Tom ran. Who ran?')
                self.assertEqual(request('/api/turn',payload)[0],403)
                headers={'X-CEMM':data['token']}
                status,raw=request('/api/turn',payload,**headers)
                self.assertEqual(status,200)
                self.assertEqual(json.loads(raw)['turns'][0]['value'],'Tom')
                self.assertEqual(request('/api/turn',payload,**headers)[0],409)
            finally:
                app.shutdown()
                thread.join()
