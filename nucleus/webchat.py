"""Local CEMM conversational laboratory. No LLM, external calls or second reasoner.

Run: python -m nucleus.webchat --db chat.sqlite
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from urllib.parse import urlsplit
from uuid import uuid4

from . import Engine, Gap
from .model import encode
from . import conversation_skill as dialogue

STATIC = Path(__file__).with_name('webchat_static')
SPEAKER, ADDRESSEE = 'Learner', 'CEMM'
MAX_TEXT = 65536
# Grounded descriptions of the actual operations exposed by this interface.
CAPABILITIES = (
    'read and retain ordinary statements in this conversation',
    'answer questions using what I know',
    'ask you to clarify unfamiliar meanings',
    'learn from your explanations and reconsider corrections',
)


def serial(value):
    return json.dumps(encode(value), ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def receipt(result):
    return {k: v for k, v in result.items() if k != 'reader'}


class ChatLab:
    """Presentation/history only. All semantic state belongs to Engine.

    Use on a single owning thread; SQLite and the Engine caches are not shared
    across concurrent requests. Native commits precede display-history writes.
    """
    def __init__(self, db, *, unit_budget=128):
        # Existing native journals pin their original seed; never rewrite it.
        fresh = db is None or str(db) == ':memory:' or not Path(db).exists() or Path(db).stat().st_size == 0
        self.engine = Engine(db, diagnostics=False, seed=dialogue.profile(ADDRESSEE) if fresh else None)
        if self.engine.chronological:
            self.engine.close()
            raise ValueError('Web chat needs a descriptive (non-chronological) journal.')
        self.budget = unit_budget
        self.db = self.engine.db
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS webchat_sessions (
                scope TEXT PRIMARY KEY, title TEXT NOT NULL, goal TEXT, inquiry_goal TEXT
            );
            CREATE TABLE IF NOT EXISTS webchat_messages (
                id INTEGER PRIMARY KEY, scope TEXT NOT NULL, role TEXT NOT NULL,
                text TEXT NOT NULL, operation TEXT NOT NULL, revision INTEGER NOT NULL,
                elapsed_ms INTEGER, source_id TEXT, status TEXT, receipt TEXT
            );
            CREATE INDEX IF NOT EXISTS webchat_messages_scope ON webchat_messages(scope,id);
        ''')
        # Record the actual native input separately from an elliptical reply.
        # Existing history keeps its original text and remains compatible.
        if 'source_text' not in {row[1] for row in self.db.execute('PRAGMA table_info(webchat_messages)')}:
            self.db.execute('ALTER TABLE webchat_messages ADD COLUMN source_text TEXT')
        # Existing conversational scopes can be opened; their sources remain native.
        for scope, value in self.engine.support_scopes.items():
            if value.get('mode') == 'conversational_reading':
                self.db.execute('INSERT OR IGNORE INTO webchat_sessions(scope,title) VALUES(?,?)', (scope, scope))
        self.db.commit()
        self.questions = {}
        if not self.sessions():
            self.new('Conversation 1')
        else:
            # Opening a laboratory is an explicit host enrollment, independent
            # of words inside its retained source turns. Old scopes are rebuilt
            # once with that identity binding; their source text stays intact.
            for row in self.sessions():
                if not self.engine.support_scopes[row['id']].get('participants'):
                    self.enroll(row['id'])

    def close(self):
        self.engine.close()

    def sessions(self):
        rows = self.db.execute('SELECT scope,title FROM webchat_sessions ORDER BY rowid').fetchall()
        return [{'id': scope, 'title': title} for scope, title in rows
                if self.engine.support_scopes.get(scope, {}).get('mode') == 'conversational_reading']

    def new(self, title):
        title = self.text(title, limit=100)
        scope = 'chat-' + uuid4().hex
        self.enroll(scope)
        self.db.execute('INSERT INTO webchat_sessions(scope,title) VALUES(?,?)', (scope, title))
        self.db.commit()
        return scope

    def enroll(self, scope):
        return self.engine.read_chat([], source_scope=scope, unit_budget=self.budget,
                                     participants={SPEAKER: 'person', ADDRESSEE: 'agent'},
                                     self_name=ADDRESSEE)

    @staticmethod
    def text(value, *, limit=MAX_TEXT):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f'Expected nonempty text (maximum {limit} characters).')
        return value.strip()

    def session(self, scope):
        if not isinstance(scope, str):
            raise ValueError('A conversation ID is required.')
        row = self.db.execute('SELECT title,goal,inquiry_goal FROM webchat_sessions WHERE scope=?', (scope,)).fetchone()
        if not row or self.engine.support_scopes.get(scope, {}).get('mode') != 'conversational_reading':
            raise Gap('unknown_webchat_session')
        return row

    def source_docs(self, scope):
        return self.engine.support_scopes[scope]['documents']

    def refresh_questions(self, scope):
        _, _, inquiry = self.session(scope)
        qs = self.engine.clarifications(inquiry, source_scope=scope, limit=8, unit_budget=self.budget)
        self.questions[scope] = {q['id']: q for q in qs}
        return qs

    def state(self, scope, *, questions=None, warning=None):
        title, goal, _ = self.session(scope)
        docs = self.source_docs(scope)
        source_map = {doc['id']: doc for doc in docs}
        cols = ('id','role','text','operation','revision','elapsed_ms','source_id','status','source_text')
        rows = self.db.execute('SELECT '+','.join(cols)+' FROM webchat_messages WHERE scope=? ORDER BY id', (scope,)).fetchall()
        history = [dict(zip(cols, row)) for row in rows]
        for row in history:
            if row['role'] == 'user' and row['source_id']:
                current = source_map.get(row['source_id'])
                row['source_state'] = 'withdrawn' if current is None else ('revised' if current['text'] != (row['source_text'] or row['text']) else 'active')
        if questions is None:
            try:
                questions = self.refresh_questions(scope)
            except Gap as exc:
                self.questions.pop(scope, None)
                questions, warning = [], str(exc)
        return {'scope': scope, 'title': title, 'sessions': self.sessions(), 'revision': self.engine.seq,
                'history': history, 'questions': questions, 'goal': goal,
                'sources': [{k: doc.get(k) for k in ('id','text','speaker','addressee')} for doc in docs],
                'unit_budget': self.budget, 'warning': warning, 'scope_limit': 8, 'source_limit': 64}

    def add(self, scope, role, text, op, *, elapsed=None, source_id=None, status=None, raw=None, revision=None, source_text=None):
        self.db.execute('INSERT INTO webchat_messages(scope,role,text,operation,revision,elapsed_ms,source_id,status,receipt,source_text) VALUES(?,?,?,?,?,?,?,?,?,?)',
                        (scope, role, text, op, self.engine.seq if revision is None else revision, elapsed, source_id, status, serial(raw) if raw is not None else None, source_text))

    def answer_text(self, answer):
        status = answer.get('native_status', answer.get('status', 'unknown'))
        cognitive = dialogue.cognitive_reply(answer, self.engine.seed)
        if cognitive is not None:
            return cognitive
        if answer.get('reference_issues'):
            return dialogue.reference_reply(answer)
        if answer.get('epistemic_report'):
            return dialogue.historical_report_reply(answer)
        if status == 'conflict':
            return 'I have conflicting information. Can you help me correct it?'
        rendered_goal = dialogue.render_goal(answer, self.engine.seed)
        if rendered_goal is not None:
            return rendered_goal
        if (answer.get('bindings') or answer.get('event_forecast') or answer.get('partial_consequences')
                or answer.get('goal_dependencies',{}).get('pending')):
            try:
                rendered = self.engine.render(answer)
                if rendered not in ('Unresolved', 'Preferred_unknown (incomplete interpretation)'):
                    # Source-relative working knowledge is not certified truth.
                    # Do not describe a locally complete derivation as a missing
                    # meaning merely because collection answers are revisable.
                    if (status == 'supported' and answer.get('native_complete')
                            and answer.get('dependency_check_complete')
                            and not answer.get('goal_dependencies', {}).get('pending')
                            and not answer.get('dependency_conflicts')):
                        rendered = rendered.replace(' (understood so far; unresolved context)', ' (based on what I know here)')
                    return rendered
            except (KeyError, TypeError, AttributeError, ValueError):
                return f'Native status: {status}. The native renderer could not format this answer; inspect its receipt.'
        return {'supported': 'Yes, based on what I know here.',
                'denied': 'No, based on what I know here.',
                'conflict': 'I have conflicting information. Can you help me correct it?',
                'unknown': dialogue.missing_answer_text(answer, answer.get('question', ''))}.get(status, f'Native status: {status}. See receipt.')

    @staticmethod
    def read_text(result):
        if result.get('applied') is False:
            return 'Correction not applied: ' + str(result.get('reason', result.get('status', 'unresolved'))) + '.'
        if result.get('applied') is True:
            return 'Correction applied to its native source. Dependent meanings have been reconsidered.'
        work = result.get('work', result.get('reading_work', {}))
        roots = result.get('partial_sources', [])
        opened = sum(bool(row.get('current_open', row.get('open'))) for row in roots)
        return (f"Read {work.get('units_decoded', 0)} new native unit(s). "
                f"Current collection: {len(roots)} retained meaning root(s), {opened} open."
                + (' Native work remains pending; use Continue reading.' if not work.get('completed', True) else ''))

    def native_ask(self, scope, text):
        # Explicit host enrollment owns both participants even before the
        # first source sentence. A surface name alone never identifies self.
        envelope = {'speaker': SPEAKER, 'addressee': ADDRESSEE}
        return self.engine.ask(text, source_scope=scope, unit_budget=self.budget, **envelope)

    @staticmethod
    def native_status(result):
        return result.get('native_status', result.get('status'))

    @classmethod
    def inquiry_open(cls, answer):
        return (cls.native_status(answer)=='unknown'
                or answer.get('cognition',{}).get('state') in {'unfamiliar','unresolved'}
                or bool(answer.get('goal_dependencies',{}).get('pending')))

    def set_goal(self, scope, goal, inquiry):
        self.db.execute('UPDATE webchat_sessions SET goal=?, inquiry_goal=? WHERE scope=?', (goal, inquiry, scope))

    def message(self, scope, text, mode='auto', question_id=None, question_revision=None):
        _, previous_goal, inquiry = self.session(scope)
        text = self.text(text)
        automatic = mode == 'auto'
        start = time.perf_counter()
        e = self.engine
        source_id = source_text = None
        intent = dialogue.social_intent(text) if mode in ('auto', 'ask') else None
        if automatic:
            mode = 'ask' if dialogue.is_question(text, e) else 'teach'
            # A short fragment can answer the immediately preceding native
            # property/category inquiry. Never guess between several owners,
            # or turn a new full assertion into an implicit reply.
            if mode == 'teach' and intent is None and not inquiry:
                last = self.db.execute("SELECT source_id FROM webchat_messages WHERE scope=? AND role='user' ORDER BY id DESC LIMIT 1", (scope,)).fetchone()
                candidates = [q for q in self.questions.get(scope, {}).values()
                              if q['kind'] in {'reading_property','reading_category'} and last and q.get('document') == last[0]
                              and q['revision'] == e.seq]
                from .language import Grounder
                words = Grounder(e.w).tokens(text)
                if len(candidates) == 1 and 0 < len(words) <= 2 and not any(w.casefold() in {'i','you','he','she','it','we','they','is','are','am','not'} for w in words):
                    target = candidates[0]
                    mode, question_id, question_revision = 'reply', target['id'], target['revision']
        if mode not in ('ask','teach','reply'):
            raise ValueError('Mode must be auto, ask, teach or reply.')
        if intent:
            # Social conventions, runtime name and installed operations are
            # explicit skill metadata. They are never inserted as world facts.
            mode = 'social'
            output, meaning = dialogue.situated_reply(intent, ADDRESSEE, CAPABILITIES)
            result = {'origin':'conversation_skill', 'intent':intent, 'self_report':meaning,
                      'revision':e.seq, 'committed':False, 'certifies_truth':False, 'authorizes_action':False}
            status = 'social'
            # A native user-supplied designation may coexist with the actual
            # runtime identity. Do not confuse a nickname with software identity.
            if intent == 'identity' and self.source_docs(scope):
                designation = self.native_ask(scope, 'What is your name?')
                result['designation_answer'] = designation
                if self.native_status(designation) == 'supported' and designation.get('bindings'):
                    output = 'You’ve called me ' + self.answer_text(designation) + f'. My system name is {ADDRESSEE}.'
                elif self.native_status(designation) == 'conflict':
                    output = 'You’ve given me conflicting names. My system name is ' + ADDRESSEE + '.'
            # Greetings and thanks do not discard a pending teaching question.
            # Explicit new self-inquiries do replace the previous goal.
            if intent in ('identity','runtime_status','capabilities'):
                self.set_goal(scope, text, None)
        elif automatic and mode in {'ask','teach'} and (request := e.cognitive_text(
                text, source_scope=scope, speaker=SPEAKER, addressee=ADDRESSEE,
                unit_budget=self.budget)) is not None:
            # The host dispatches an explicit native request. Quoted,
            # conditional and third-person descriptions remain source reads.
            mode, result = 'request', request
            output = dialogue.cognitive_reply(result, e.seed)
            if output is None:
                output = 'The native cognitive request has been recorded.'
            status = result.get('status', 'requested')
            followup = result.get('followup_question')
            self.set_goal(scope, text, followup if isinstance(followup, str) else None)
        elif mode == 'ask':
            result = self.native_ask(scope, text)
            output = self.answer_text(result)
            status = self.native_status(result)
            self.set_goal(scope, text, text if self.inquiry_open(result) else None)
        elif mode == 'teach':
            tid = 'turn-' + uuid4().hex
            prior = self.native_ask(scope, inquiry) if inquiry else None
            # A short typed value can complete a known, unanswered question.
            # Persist the full source and the original user's fragment separately.
            expanded = dialogue.teaching_reply(e, inquiry, prior, text) if automatic and prior is not None else None
            actual = expanded or text
            result = e.read_chat([{'id':tid,'text':actual,'speaker':SPEAKER,'addressee':ADDRESSEE}], source_scope=scope, unit_budget=self.budget)
            if any(doc['id'] == tid for doc in self.source_docs(scope)):
                source_id = tid
                source_text = expanded
            output = dialogue.acknowledgement(result, source_id, SPEAKER)
            status = 'rejected' if result.get('applied') is False else 'revised' if result.get('applied') is True else 'read'
            if expanded:
                result['dialogue_expansion'] = {'goal':inquiry,'raw_reply':text,'source_text':actual,
                                                'prior_query':prior.get('query'),'prior_revision':prior.get('revision'),
                                                'kind':'contextual_slot_reply'}
            if inquiry and status != 'rejected':
                followup = self.native_ask(scope, inquiry)
                result['followup_answer'] = followup
                changed = (prior is None or self.native_status(prior) != self.native_status(followup)
                           or self.answer_text(prior) != self.answer_text(followup)
                           or self.inquiry_open(prior) and not self.inquiry_open(followup))
                result['followup_changed'] = changed
                if changed and self.native_status(followup) in ('supported','denied','conflict'):
                    output = 'Thanks. I can answer your earlier question now: ' + self.answer_text(followup)
                    self.set_goal(scope, inquiry, inquiry if self.inquiry_open(followup) else None)
                else:
                    self.set_goal(scope, previous_goal, inquiry)
        else:
            target = self.questions.get(scope, {}).get(question_id)
            if (not target or type(question_revision) is not int or target['revision'] != question_revision
                    or question_revision != e.seq):
                raise Gap('stale_or_unknown_clarification')
            answer = None
            if target['kind'] == 'reading_question':
                result = e.respond(target, {'question':text}, max_units=self.budget)
            else:
                result = e.respond(target, text, max_units=self.budget, speaker=SPEAKER, addressee=ADDRESSEE)
            if result.get('accepted'):
                source_id = result.get('evidence_turn') if not result.get('correction') else None
                answer = result.get('answer')
                output = ('Thanks for explaining. ' + self.answer_text(answer) if answer else
                          'Thanks for explaining. I’ve retained your answer and reconsidered the meaning.')
                status = self.native_status(answer) if answer else 'reply_received'
                if result.get('pending'): output += ' Native work remains pending.'
            else:
                output, status = 'I couldn’t apply that clarification: '+str(result.get('reason','unresolved'))+'.', 'rejected'
            goal = result.get('rephrased_goal', target.get('goal'))
            # Goal receipts from this interface are strings or None, not ASTs.
            if isinstance(goal, str):
                self.set_goal(scope, goal, goal if (answer and self.inquiry_open(answer)) or status == 'unknown' else None)
            else:
                self.db.execute('UPDATE webchat_sessions SET inquiry_goal=NULL WHERE scope=?', (scope,))
        elapsed = round((time.perf_counter()-start)*1000)
        if mode == 'reply':
            self.add(scope,'cemm',target['question'],'clarification',status='question',raw=target,revision=target['revision'])
        self.add(scope,'user',text,mode,source_id=source_id,source_text=source_text)
        self.add(scope,'cemm',output,mode,elapsed=elapsed,status=status,raw=receipt(result))
        self.db.commit()
        return self.state(scope)

    def revise(self, scope, source_id, text=None):
        self.session(scope)
        if text is not None: text = self.text(text)
        old = next((doc for doc in self.source_docs(scope) if doc['id'] == source_id), None)
        if old is None: raise Gap('unknown_prose_document')
        start = time.perf_counter()
        result = self.engine.revise_chat(scope, source_id, text, unit_budget=self.budget)
        operation = 'withdraw' if text is None else 'revise'
        self.add(scope,'cemm',('Withdrew source: '+old['text'] if text is None else 'Revised source: '+text)
                 + '\n' + self.read_text(result),operation,elapsed=round((time.perf_counter()-start)*1000),status=operation,raw=receipt(result))
        self.db.commit()
        return self.state(scope)

    def resume(self, scope):
        self.session(scope)
        start = time.perf_counter()
        result = self.engine.read_chat([], source_scope=scope, unit_budget=self.budget)
        self.add(scope,'cemm',self.read_text(result),'resume',elapsed=round((time.perf_counter()-start)*1000),status='read',raw=receipt(result))
        self.db.commit()
        return self.state(scope)

    def inspect(self, scope):
        self.session(scope)
        return self.engine.grounding_report(source_scope=scope, unit_budget=self.budget)

    def get_receipt(self, scope, message_id):
        self.session(scope)
        row = self.db.execute('SELECT receipt FROM webchat_messages WHERE scope=? AND id=?', (scope,message_id)).fetchone()
        if not row or not row[0]: raise Gap('unknown_message_receipt')
        return json.loads(row[0])

    def dispatch(self, path, data):
        if path == '/api/sessions': return {'sessions': self.sessions()}
        if path == '/api/new': return self.state(self.new(data.get('title','New conversation')))
        scope = data.get('scope')
        if path == '/api/state': return self.state(scope)
        if path == '/api/message': return self.message(scope, data.get('text'), data.get('mode','auto'), data.get('question_id'), data.get('question_revision'))
        if path == '/api/revise':
            if 'text' not in data: raise ValueError('Specify replacement text or null to withdraw.')
            return self.revise(scope, data.get('source_id'), data['text'])
        if path == '/api/resume': return self.resume(scope)
        if path == '/api/inspect': return self.inspect(scope)
        if path == '/api/receipt': return self.get_receipt(scope, data.get('id'))
        raise ValueError('Unknown endpoint.')


class Handler(BaseHTTPRequestHandler):
    server_version = 'CEMM-WebChat/1.0'
    protocol_version = 'HTTP/1.0'

    def send_bytes(self, status, content, mime):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        try: self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError): pass

    def json(self, status, value):
        self.send_bytes(status, serial(value).encode('utf-8'), 'application/json; charset=utf-8')

    def local(self):
        host = self.headers.get('Host','')
        return host in self.server.allowed_hosts and self.headers.get('Origin', 'http://'+host) == 'http://'+host

    def do_GET(self):
        if not self.local(): return self.json(403, {'error':'local_origin_required'})
        path = urlsplit(self.path).path
        assets = {'/':('index.html','text/html'), '/app.js':('app.js','text/javascript'), '/style.css':('style.css','text/css')}
        if path == '/api/sessions': return self.api(path,{})
        if path in assets:
            file,mime = assets[path]
            return self.send_bytes(200,(STATIC/file).read_bytes(),mime+'; charset=utf-8')
        return self.json(404,{'error':'not_found'})

    def do_POST(self):
        if not self.local(): return self.json(403,{'error':'local_origin_required'})
        if self.headers.get_content_type() != 'application/json': return self.json(415,{'error':'application_json_required'})
        try:
            n = int(self.headers.get('Content-Length','-1'))
            if not 0 < n <= 512*1024: return self.json(413,{'error':'request_size'})
            data = json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError('Expected a JSON object.')
        except (ValueError,UnicodeError): return self.json(400,{'error':'invalid_json'})
        return self.api(urlsplit(self.path).path,data)

    def api(self,path,data):
        try:
            result = self.server.worker.submit(self.server.lab.dispatch,path,data).result()
            return self.json(200, result)
        except Gap as exc:
            return self.json(409 if str(exc)=='stale_or_unknown_clarification' else 422,{'error':str(exc),'detail':getattr(exc,'detail',{})})
        except (ValueError,TypeError,KeyError) as exc:
            return self.json(400,{'error':str(exc)})
        except Exception:
            import traceback
            traceback.print_exc()
            return self.json(500,{'error':'Native operation failed; see server log. Reload to inspect committed sources.'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='cemm-chat.sqlite',help='Local SQLite episode journal and display history')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--unit-budget',type=int,default=128,choices=range(1,2049),metavar='1..2048')
    args=parser.parse_args()
    with ThreadPoolExecutor(max_workers=1) as worker:
        lab=worker.submit(ChatLab,args.db,unit_budget=args.unit_budget).result()
        try:
            with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
                server.worker,server.lab=worker,lab
                port=server.server_port
                server.allowed_hosts={f'127.0.0.1:{port}',f'localhost:{port}'}
                print(f'CEMM Web Chat: http://127.0.0.1:{port}  |  {args.db}',flush=True)
                try: server.serve_forever()
                except KeyboardInterrupt: pass
        finally: worker.submit(lab.close).result()


if __name__=='__main__': main()
