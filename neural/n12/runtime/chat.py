"""Single user local demo. Run in a private working directory with Python 3.11+."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from html import escape
from urllib.parse import parse_qs
from engine import Machine,BUILTINS
from example import story
from questions import ask,describe
from language import read,review

HERE=Path(__file__).resolve().parent
TRACE=HERE/'CEMM_U5_721_Trace.html'

def show(reply):
    """Leave the answer and trace unchanged for scoring. Label suggestions in this UI."""
    result=str(reply)
    if reply.status=='guess' and 'best guess' not in reply.a.casefold():
        result='My best guess is '+result
    detail=getattr(reply,'details',None) or {}
    candidates=detail.get('candidates',())
    lines=[result]
    if not candidates:
        for item in detail.get('hypotheses',())[:5]:
            ids=', '.join(f'#{n}' for n in item['support'])
            condition=item.get('assumption')
            lines.append(f"{item['state'].title()} · {item['text']} · {ids}" +
                         (f' · assuming {condition}' if condition else ''))
        for group in detail.get('reference_groups',()):
            for name in group['choices']:
                lines.append(f"{name['text']} · {name['weight']:.4g}")
            lines.append(f"Unresolved identity · {group['unknown']:.4g}")
        return '\n'.join(lines)
    best=candidates[0]
    if detail.get('operation'):
        lines.append(detail['operation'].capitalize())
        for c in candidates[:5]:
            lines.append(f"{c['text']} · relative weight {c['weight']:.3g}")
            lines.append('Assumption · '+c['assumption'])
            lines.extend(f"#{n} · {t.strip()}" for n,t in zip(c['support'],c['support_text']))
        lines.append(f"Unresolved · {detail['unknown_weight']:.3g}")
        return '\n'.join(lines)
    mode=reply.details.get('validation',{}).get('mode')
    kind={'constrained':'Matched explicit evidence','filtered':'Checked answer type only',
          'open':'Ranked passage guess'}.get(mode)
    if best.get('rule')=='session':kind='Conditional reading'
    if kind:lines.append(kind+' · '+best.get('rule',''))
    for link in best.get('path',()):
        lines.append('Possible shared reference · '+link['via'])
    if best.get('anchors'):lines.append('Question constraints · '+' · '.join(best['anchors']))
    for n,raw in zip(best.get('support',()),best.get('support_text',())):
        lines.append(f"Premise #{n} · {raw.strip()}")
    if best.get('assumption'):lines.append('Assumption · '+best['assumption'])
    if best.get('clarifications'):lines.append('Clarification · '+', '.join('#'+str(n) for n in best['clarifications']))
    lines.extend(['','Source candidates · relative weights'])
    for i,c in enumerate(candidates[:5],1):
        site=f" #{c['site']}" if 'site' in c else ''
        lines.append(f"{i}. {c['text']}  ·  {c['role']}  ·  {c['source']}{site} "
                     f"[{c['start']}, {c['end']})  ·  {c.get('weight',c['score']):.4g}")
    if 'unknown_weight' in detail:
        rest=detail.get('remaining_weight',0)+sum(c['weight'] for c in candidates[5:])
        if rest:lines.append(f'Other candidates · {rest:.4g}')
        lines.append(f"Unresolved · {detail['unknown_weight']:.4g}")
    return '\n'.join(lines)

def respond(m,text,t,cut=None,branch=None):
    if text.startswith('/read '):
        if cut is not None or branch:raise ValueError('Use the current base journal to edit.')
        passage=text[6:].strip()
        if len(passage)>8192:raise ValueError('Read up to 8192 characters at a time.')
        ids=m.retain(passage,at=t,source='document',scope='local')
        if not ids:raise ValueError('Provide a passage with words.')
        return ('Retained as unverified prose at hour '+str(t)+'. Ask a question.\n'+
                '\n'.join(f"#{n} · {m.record(n)['raw']}" for n in ids))
    if text.startswith('/inspect '):
        n=int(text.split()[1])
        v=m.view(t,cut,branch=branch)
        d=v.decisions[n]
        if d.event['mode']=='reading':
            meta=d.event['meta']
            link=''
            if 'start' in meta and 'doc' in meta:
                a=meta['start']
                link=f"\nDocument #{meta['doc']} · characters [{a}, {a+len(d.event['raw'])})"
            return describe(v,n)+link+'\nRetained for reading. No state change was committed.'
        return '\n'.join(map(str,[describe(v,n),d.roles,d.reasons or d.writes,
                                  'Evidence '+str(sorted(d.deps)),d.alternatives or '',review(v,n)]))
    if '|' in text:
        q,*opts=(x.strip() for x in text.split('|'))
        return show(ask(m,q,t,cut,branch=branch,choices=opts))
    if text.endswith('?') or text.casefold().startswith(('did ','does ','who ','what ','where ','why ','how ','when ','which ')):
        return show(ask(m,text,t,cut,branch=branch))
    if cut is not None or branch:raise ValueError('Use the current base journal to edit.')
    if text.casefold().startswith('the speaker is '):
        from frontier import clarify_speaker
        n=clarify_speaker(m,text[len('the speaker is '):].strip().rstrip('.'),t)
        return f'Reference clarified · #{n}'
    if text.casefold().startswith('by ') and ' i meant ' in text.casefold():
        from frontier import clarify
        pos=text.casefold().index(' i meant ')
        n=clarify(m,text[3:pos].strip(),text[pos+9:].strip().rstrip('.'),t)
        return f'Reference clarified · #{n}'
    if text.startswith('/correct '):
        _,n,body=text.split(maxsplit=2)
        return 'Corrected report · #'+str(m.correct(int(n),body,source='document'))
    if text.startswith('/withdraw '):
        n=int(text.split()[1])
        # This local demo edits only records entered by its user.
        e=m.record(n)
        if e['source'] not in ('self','speaker') and not (
                e['source']=='document' and e.get('mode')=='reading'):
            raise ValueError('Use a local event ID.')
        m.withdraw(n,e['source'])
        return f'Withdrew #{n}.'
    if text.startswith('/teach '):
        _,op,form=text.split(maxsplit=2)
        n=m.teach(form.casefold(),**BUILTINS[op.lower()])
        return f'Taught #{n}. Prior matching proposals have been reconsidered.'
    if text.startswith('/bind '):
        _,n,k,x=text.split()
        return 'Binding #'+str(m.complete(int(n),**{k:x}))
    from session import descriptive_reply
    if not text.startswith('/') and descriptive_reply(m,text,t):
        n,=m.retain(text,at=t,source='document',scope='local')
        return f'Unverified report · #{n}'
    trusted=text.startswith('/observe ')
    if trusted:text=text[9:]
    elif text.startswith('/'):raise ValueError('Unknown command')
    ns=read(m,text,t,verified=trusted)
    v=m.view(t)
    return '\n'.join(describe(v,n)+' '+str(v.decisions[n].reasons or v.decisions[n].writes) for n in ns)

HTML="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>CEMM U9 · Evidence and questions</title>
<style>body{background:#eef4f8;color:#153448;font:16px/1.6 system-ui;margin:4vh auto;max-width:820px;padding:1em}
input,button,textarea,pre,article{font:inherit;padding:12px;border:1px solid #dce5ec;border-radius:12px;background:white}
pre{white-space:pre-wrap;overflow-wrap:anywhere}input[type=number]{width:6em}textarea{width:100%;box-sizing:border-box;resize:vertical}
button{background:#145b60;color:white;padding-inline:24px}small{color:#325067}code{color:#166356}h1{margin:0}
a{color:#195c98}form{margin-top:1rem}label{display:inline-block;margin:0 .5em .6em 0}button{cursor:pointer}
pre:empty{display:none}article{margin-top:1rem}pre{border-left:3px solid #145b60}</style>
<a href="/map">Explore the ten reasoning snapshots</a>"""+(
    ' · <a href="/trace">Trace the 721 cases</a>' if TRACE.is_file() else ''
)+"""<h1>Ask the history</h1>
<small>Local simulation · unverified reports by default</small>
"""
class App(BaseHTTPRequestHandler):
    def send(self,content):
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(content.encode())
    def page(self,answer='',t=14,cut=None,trip=False):
        self.send(HTML+f"""<form method=post>
<label>Hour <input type=number name=t value="{t}" required></label>
<label>As of # <input type=number name=k min=0 max="{m.clock}" value="{cut if cut is not None else ''}" placeholder="{m.clock}"></label>
<label><input type=checkbox name=trip {'checked' if trip else ''}> Assume the trip</label><br>
<textarea name=q rows=3 aria-label="Question, statement or command" autofocus maxlength=8198 required placeholder="Did Obi move?"></textarea><button>Submit</button>
</form>
<script>document.querySelector('textarea').addEventListener('keydown',e=>{{
if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){{e.preventDefault();e.target.form.requestSubmit()}}
}})</script>
<pre>{escape(answer)}</pre>
<article><strong>Evidence</strong>
<p><code>/read</code> Passage · 8,192 characters maximum<br>
<code>/inspect N</code> Source · <code>/withdraw N</code> Retraction<br>
<code>/correct N</code> Replacement sentence · single-record documents only</p>
<strong>Clarification</strong>
<p><code>By she I meant Mira.</code><br>
<code>/bind N item key</code> Explicit role assignment</p>
<strong>Simulation</strong>
<p><code>/observe</code> Trusted statement · <code>/teach give</code> Alternative wording</p>
<small>Relative weights are uncalibrated. A reading alone cannot change ownership.</small></article>""")
    def do_GET(self):
        if self.path=='/map':return self.send((HERE/'CEMM_U3_Reasoning.html').read_text())
        if self.path=='/trace' and TRACE.is_file():return self.send(TRACE.read_text())
        self.page()
    def do_POST(self):
        global m
        size=int(self.headers.get('Content-Length',0))
        if self.headers.get('Origin')!='http://localhost:8148' or not 0<size<=100_000:
            return self.send_error(403)
        try:
            params=parse_qs(self.rfile.read(size).decode(),max_num_fields=8)
            t=int(params['t'][0])
            cut=int(params['k'][0]) if 'k' in params else None
            trip='trip' in params
            trial=Machine.load(m.dump())
            text=params['q'][0].replace('\r\n','\n').strip()
            if not text or len(text)>(8198 if text.startswith('/read ') else 500):
                raise ValueError('Use /read for passages or enter up to 500 characters.')
            output=respond(trial,text,t,cut,{'trip':'yes'} if trip else None)
            if trial.clock!=m.clock:
                tmp=path.with_suffix('.tmp')
                tmp.write_text(trial.dump(),encoding='utf-8')
                tmp.replace(path)
                m=trial
            self.page(text+'\n'+output,t,cut,trip)
        except (ValueError,TypeError,KeyError,IndexError,PermissionError) as e:self.page('Check input: '+str(e))

def main():
    global path,receipt,m
    path=Path('u9-journal.json')
    initial,data=story()
    receipt=data['frames'][6]['asof']
    m=Machine.load(path.read_text(encoding='utf-8')) if path.exists() else initial
    print('http://localhost:8148',flush=True)
    HTTPServer(('127.0.0.1',8148),App).serve_forever()

if __name__=='__main__':main()
