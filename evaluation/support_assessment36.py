"""Frozen M35 diagnostic. Run PYTHONPATH=/path/to/M35 python assess.py results.json.
Authored native gold before execution; no seed updates, no lessons. Selectors
bind only unique nonprovisional entities, not inferred identities.
"""
import json,sys,time,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,Var,atom
from cemm_grounded.model import Atom,encode
from cemm_grounded.inspection import source_coverage,lexical_index
K=lambda n:Ref(n,'kind'); E=lambda n:Ref(n,'selector'); A=atom
F=lambda op,*args:Form(op,args)
S=lambda s,d,v=True:A('state',subject=s,dimension=d,value=v)
V=lambda a,b,c:A(a,subject=b,object=c)
G=lambda p,a:A('goal',owner=p,content=a)
B=lambda a,b,k:Form('exists',(V(a,b,Var('item')),),var=Var('item'),domain=K(k))
Past=lambda a:F('past',a)
P=lambda q,f:(q,f)
X=E('speaker'); Y=E('listener'); C=E('customer'); H=E('agent')
CASES=[]
def case(d,n,t,*p,chat=True,url=None): CASES.append((d,n,chat,[(t,'speaker','listener',p)],url))
def dialogue(d,n,turns,url=None): CASES.append((d,n,True,[(t,'customer' if i%2==0 else 'agent','agent' if i%2==0 else 'customer',p) for i,(t,p) in enumerate(turns)],url))
D='Everyday physical world'
case(D,'classification','A bicycle is a vehicle.',P(A('isa',subject=K('bicycle'),kind=K('vehicle')),A('isa',subject=K('bicycle'),kind=K('person'))),chat=False)
case(D,'motion','Water moves through a pipe.',P(A('motion',subject=K('water'),route=K('pipe')),A('motion',subject=K('water'),route=K('door'))),chat=False)
case(D,'containment','A cup contains water.',P(V('contain',K('cup'),K('water')),V('contain',K('water'),K('cup'))),chat=False)
case(D,'causation','Heat causes ice to become water.',P(A('cause',subject=K('heat'),effect=V('become',K('ice'),K('water'))),A('cause',subject=K('water'),effect=V('become',K('ice'),K('heat')))),chat=False)
case(D,'state','A door is closed.',P(S(E('door'),'open',False),S(E('door'),'open')))
case(D,'physical action','A person opened a box.',P(Past(V('open',E('person'),E('box'))),S(E('box'),'open',False)))
D='General conversation'
case(D,'need','I need to drink water.',P(G(X,V('drink',X,K('water'))),V('drink',X,K('water'))))
case(D,'emotion','I am tired.',P(S(X,'tired'),S(Y,'tired')))
case(D,'negative','I am not busy.',P(S(X,'busy',False),S(X,'busy')))
case(D,'future','I will send a message.',P(F('future',B('send',X,'message')),B('send',X,'message')))
case(D,'request','Please open a door.',P(F('request',B('open',Y,'door')),B('open',Y,'door')))
dialogue(D,'reference and inquiry',[('I have a bottle.',[P(V('has',C,E('bottle')),V('has',H,E('bottle')))]),('Is it full?',[P(A('inquiry',owner=H,content=S(E('bottle'),'full')),S(E('bottle'),'full'))]),('It is empty.',[P(S(E('bottle'),'empty'),S(E('bottle'),'full'))])])
D='Accounts and authentication'
case(D,'account state','My account is locked.',P(S(E('account'),'locked'),S(E('account'),'locked',False)))
case(D,'access problem','I cannot access my account.',P(F('not',F('capable',V('access',X,E('account')))),V('access',X,E('account'))))
case(D,'reset action','I reset my password yesterday.',P(Past(V('reset',X,E('password'))),Past(V('reset',Y,E('password')))))
case(D,'verification','The code is invalid.',P(S(E('code'),'valid',False),S(E('code'),'valid')))
case(D,'how-to','How do I reset my password?',P(A('inquiry',owner=X,content=V('reset',X,E('password'))),V('reset',X,E('password'))))
dialogue(D,'password flow',[('I have a password.',[P(V('has',C,E('password')),V('has',H,E('password')))]),('Please reset your password.',[P(F('request',V('reset',C,E('password'))),V('reset',C,E('password')))]),('I reset it.',[P(Past(V('reset',C,E('password'))),Past(V('reset',H,E('password'))))])])
D='Device and email support'
case(D,'device state','The router is offline.',P(S(E('router'),'online',False),S(E('router'),'online')))
case(D,'restart','I restarted the computer.',P(Past(V('restart',X,E('computer'))),Past(V('restart',Y,E('computer')))))
case(D,'connection','The phone is connected to the network.',P(V('connect',E('phone'),E('network')),V('connect',E('network'),E('phone'))))
case(D,'failure after change','The application stopped working after the update.',P(S(E('application'),'working',False),S(E('application'),'working')))
case(D,'email capability','I can receive emails but I cannot send them.',P(F('capable',V('receive',X,K('email'))),F('not',F('capable',V('receive',X,K('email'))))),P(F('not',F('capable',V('send',X,K('email')))),F('capable',V('send',X,K('email')))))
dialogue(D,'device continuity',[('My printer is offline.',[P(S(E('printer'),'online',False),S(E('printer'),'online'))]),('Please restart your printer.',[P(F('request',V('restart',C,E('printer'))),V('restart',C,E('printer')))]),('I restarted it.',[P(Past(V('restart',C,E('printer'))),Past(V('restart',H,E('printer'))))]),('Is the printer online?',[P(A('inquiry',owner=H,content=S(E('printer'),'online')),S(E('printer'),'online'))]),('It is online now.',[P(S(E('printer'),'online'),S(E('printer'),'online',False))])])
D='Billing and orders'
case(D,'payment','The payment failed.',P(Past(A('fail',subject=E('payment'))),S(E('payment'),'successful')))
case(D,'refund intention','I want to request a refund.',P(G(X,B('request',X,'refund')),B('request',X,'refund')))
case(D,'refund outcome','The company refunded the payment.',P(Past(V('refund',E('company'),E('payment'))),Past(V('refund',E('payment'),E('company')))))
case(D,'order state','My order is still pending.',P(S(E('order'),'pending'),S(E('order'),'pending',False)))
case(D,'double charge','I was charged twice for the same order.',P(A('charged_twice',subject=X,object=E('order')),A('charged_once',subject=X,object=E('order'))))
dialogue(D,'cancel request vs outcome',[('I have an order.',[P(V('has',C,E('order')),V('has',H,E('order')))]),('Do you want to cancel the order?',[P(A('inquiry',owner=H,content=G(C,V('cancel',C,E('order')))),G(C,V('cancel',C,E('order'))))]),('I want to cancel it.',[P(G(C,V('cancel',C,E('order'))),V('cancel',C,E('order')))]),('I cancelled the order.',[P(Past(V('cancel',H,E('order'))),Past(V('cancel',C,E('order'))))])])
D='Policies and procedures'
case(D,'rule','A user must provide a password.',P(F('obligatory',V('provide',K('user'),K('password'))),V('provide',K('user'),K('password'))),chat=False)
case(D,'prerequisite','A password is required to access an account.',P(A('prerequisite',subject=K('password'),object=V('access',K('person'),K('account'))),F('obligatory',V('access',K('password'),K('account')))),chat=False)
case(D,'instruction','Please check the account.',P(F('request',V('check',Y,E('account'))),V('check',Y,E('account'))))
case(D,'conditional','If the payment fails, the customer receives a message.',P(F('if',A('fail',subject=K('payment')),V('receive',K('customer'),K('message'))),V('receive',K('customer'),K('message'))),chat=False)
case(D,'sequence','Please restart the computer and check the connection.',P(F('request',F('and',V('restart',Y,E('computer')),V('check',Y,E('connection')))),V('restart',Y,E('computer'))))
case(D,'exception','A customer can cancel an order unless the order is complete.',P(F('unless',S(K('order'),'complete'),F('permitted',V('cancel',K('customer'),K('order')))),V('cancel',K('customer'),K('order'))),chat=False)
D='Published support excerpts'
case(D,'Firefox account',"I can't sign on to Firefox. I request a password reset and it never arrives in my email",P(F('not',F('capable',A('login',subject=X))),A('login',subject=X)),P(V('request',X,K('password reset')),V('reset',X,K('password'))),url='https://support.mozilla.org/en-US/questions/1189981')
case(D,'Thunderbird sending','I can receive emails but not send them.',P(F('capable',V('receive',X,K('email'))),F('not',F('capable',V('receive',X,K('email'))))),P(F('not',F('capable',V('send',X,K('email')))),F('capable',V('send',X,K('email')))),url='https://support.mozilla.org/en-US/questions/1121274')
case(D,'Thunderbird failure',"I can't send emails and I get this message - Sending of the message failed.",P(F('not',F('capable',V('send',X,K('email')))),F('capable',V('send',X,K('email')))),url='https://support.mozilla.org/en-US/questions/1413802')
case(D,'SaaS technical','App gives 500 error when I try to open a project.',P(A('error_code',subject=E('application'),code='500'),A('error_code',subject=E('application'),code='200')),url='https://huggingface.co/datasets/Jurgen1161/synthetic-b2b-saas-support-dialogues-sample#gen-0392')
case(D,'SaaS account','How do I create user groups in PulseBoard?',P(A('inquiry',owner=X,content=V('create',X,K('user group'))),V('create',X,K('user group'))),url='https://huggingface.co/datasets/Jurgen1161/synthetic-b2b-saas-support-dialogues-sample#gen-0340')
dialogue(D,'published synthetic support sample',[('I have an issue with my account.',[P(V('has',C,E('issue')),V('has',H,E('issue')))]),('Could you please provide more details?',[P(F('request',V('provide',C,K('details'))),V('provide',C,K('details')))])],url='https://huggingface.co/datasets/Lakshan2003/customer-support-context-summary-50k')
def bind(e,n):
 if isinstance(n,Ref) and n.sort=='selector':
  refs=[r for r,v in e.w.entities.items() if not v.provisional and (v.label.casefold()==n.name or (v.display or '').casefold()==n.name)]
  if not refs:refs=[r for r,v in e.w.entities.items() if not v.provisional and v.kind==n.name]
  if len(refs)!=1:raise ValueError('missing_or_ambiguous_identity:'+n.name)
  return refs[0]
 if isinstance(n,Atom):return A(n.predicate,**{k:bind(e,v) for k,v in n.roles})
 if isinstance(n,Form):return Form(n.op,tuple(bind(e,v) for v in n.args),n.var,bind(e,n.domain))
 return n
def probe(e,q):
 try:q=bind(e,q)
 except ValueError as ex:return {'status':'unmapped_identity','reason':str(ex),'sound':False,'complete':False,'source':False}
 try:
  ans=e.ask_meaning(q);traces=[t for t in ans.get('trace',{}).values() if t['rule'] in {'source_meaning','retained_meaning'}]
  return {'query':encode(q),'status':ans['status'],'sound':bool(ans.get('proof_verified')) and ans['status'] in ('supported','conflict'),'complete':ans['status']=='supported' and e.verify(ans),'source':bool(traces),'trace_inputs':sorted({t['input'] for t in traces})}
 except Exception as ex:return {'status':'query_error','reason':repr(ex),'sound':False,'complete':False,'source':False}
def run():
 rows=[]
 with Engine() as pristine:
  base=pristine.w;index=lexical_index(base);root=Path(sys.modules['cemm_grounded'].__file__).parent
  seed_info={'kinds':len(base.seed['kinds']),'interaction_frames':len(base.seed['frames']),'relational_contracts':len(base.seed['relations']),'distinct_lexical_index_entries':len(index),'frames_with_explicit_effects':sum(bool(f.get('effects')) for f in base.seed['frames'].values()),'frames_with_may_change':sum(bool(f.get('may_change')) for f in base.seed['frames'].values()),'seed_bytes':sum((root/f).stat().st_size for f in ['core_seed.json','language_en.json'])}
  for domain,name,chat,turns,url in CASES:
   with Engine(chronological=chat) as e:
    for i,(text,speaker,addressee,gold) in enumerate(turns):
     before=source_coverage(base,text,index);context=source_coverage(e.w,text);start=time.perf_counter();error=None;prior=e.cursor
     try:
      if chat:e.read_transcript([{'text':text,'speaker':speaker,'addressee':addressee}])
      else:e.read(text)
     except Exception as ex:error=repr(ex)
     ms=round((time.perf_counter()-start)*1000,2);report=e.grounding_report();sources=report['sources'][prior:];out=[]
     for q,f in gold:
      positive=probe(e,q);foil=probe(e,f);passed=positive['complete'] and positive['source'] and not foil['sound'] and foil['status'] not in ('unmapped_identity','query_error')
      out.append({'expected':encode(q),'expected_foil':encode(f),'positive':positive,'foil':foil,'passed':passed})
     rows.append({'domain':domain,'case':name,'turn':i+1,'case_turns':len(turns),'speaker':speaker if chat else None,'text':text,'source_url':url,'mode':'chat' if chat else 'prose','seed_coverage':before,'contextual_coverage':context,'read_ms':ms,'error':error,'sources':[{'input':s['input'],'text':s['text'],'status':s['status'],'claims':s['claims'],'recovered_claims':s['recovered_claims'],'gaps':s['gaps'],'clarification_ids':s['clarification_ids']} for s in sources],'clarifications':[{'kind':q['kind'],'question':q['question']} for q in report['clarifications']],'probes':out,'turn_assessment':e.assess_turn(from_step=prior+1)})
     print(domain,name,i+1,before['nonfunction_available_pct'],[s['status'] for s in sources],f"{sum(p['passed'] for p in out)}/{len(out)}",[g['reason'] for s in sources for g in s['gaps']],flush=True)
 return {'profile':Engine.PROFILE,'seed_inventory':seed_info,'cases':len(CASES),'rows':rows,'runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.suffix in {'.py','.json'}},'evaluator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
if __name__=='__main__':Path(sys.argv[1]).write_text(json.dumps(run(),indent=2,ensure_ascii=False)+'\n')
