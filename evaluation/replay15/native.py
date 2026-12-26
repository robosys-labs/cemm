from run import *
from cemm_sapiens import QueryPlan
from cemm_sapiens.decision import answer
rows=[]
def solve(c,q,terms):
    v=c.current
    native=v.k.solve(QueryPlan(('?answer',),tuple(terms)))
    d=c.decide(q)
    values=[v.display(r.value) for r in native]
    print(q,d.status,d.value,'=>',values)
    rows.append(dict(story=c.text,question=q,automatic=asdict(d),manual_plan=terms,native_results=[asdict(r) for r in native],labels=values))
def load(s):
    global ident
    c=Sapiens().read(s,source='story')
    def ident(label):
        e,=c.current.names[label]
        return e
    return c
c=load('Ada put a shell in a box. Mia put a coin in a cup.')
for name in ('Ada','Mia'):
    solve(c,f'What did {name} put in the box?',[('event','?event','put'),('role','?event','actor',ident(name.lower())),('role','?event','location',ident('box')),('role','?event','item','?answer')])
c=load(cases[14]['story'])
solve(c,'Did Ben think the coin was in the cup?',[('state','ben::location',ident('coin'),'?answer')])
c=load(cases[7]['story'])
t=next(r.time for r in c.current.claims if r.op=='paint' and dict(r.roles).get('time')==ident('evening'))
solve(c,'What color was the ball just before the evening?',[('state','color',ident('ball'),'?answer',t-1)])
c=load(cases[8]['story'])
solve(c,'Is the shell inside the box?',[('qualified','location',ident('shell'),'?middle','in'),('qualified','location','?middle','?answer','in')])
for i,unit,person,to in [(10,'apple','Ada','Ben'),(11,'shell','Mia','Leo')]:
    c=load(cases[i]['story'])
    solve(c,f'How many {unit}s did {person} have at first?',[('quantity',ident(person.lower()),unit,'?answer',unit,1)])
    solve(c,f'How many {unit}s does {person} have now?',[('quantity',ident(person.lower()),unit,'?answer',unit)])
    solve(c,f'How many {unit}s did {person} give to {to}?',[('event','?event','give'),('role','?event','actor',ident(person.lower())),('role','?event','to',ident(to.lower())),('role','?event','amount','?answer')])
save('native.json',rows)
tests=[]
def report(c,label):
    q=cases[-1]['items'][0][0]
    d=c.decide(q)
    print(label,c.language.learned_effects,d.status,d.value,c.verify(q,d))
    tests.append(dict(label=label,active=[(r.rev,r.source,r.data.get('text')) for r in c.current.records],observations=c.language.operator_observations,effects=c.language.learned_effects,decision=asdict(d),verified=c.verify(q,d)))
    # freeze mutable observations
    tests[-1]=json.loads(json.dumps(tests[-1],default=str))
demo='Ada nalled a cup to Ben. After that Ben had the cup and Ada did not.'
target='Today Kofi nalled a shell to Eva.'
c=load(demo+' '+target)
report(c,'one example')
for src in ['story','copy']:
    c=load(demo)
    c.read(demo,source=src)
    c.read(target,source='test')
    report(c,'duplicate '+src)
c=load(cases[-1]['story'])
for i in range(1,5):c.withdraw(i)
report(c,'all teaching records withdrawn')
c=load(cases[-1]['story'].split(' Today')[0])
c.read(target,source='test')
report(c,'independent test source')
c.retract('story')
report(c,'full source retracted')
report(load(target),'never taught')
save('learning.json',tests)
