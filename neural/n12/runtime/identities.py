"""Source-owned participant proposals. No entry in the live name or state indices."""
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import groupby
from nucleus.atoms import Kind, Ref
from nucleus.codes import C
from nucleus.validation import unify
from alignment import key, BE, AUX, PREP, NEG, PRON, JOIN, denied
from composition import Port
from observations import scoped, restricted, leading, port, surface, CONTEXT, INVALID

@dataclass(frozen=True)
class Mention:
    ref: Ref
    expr: Ref
    site: int
    l: int
    r: int
    label: str
    start: int
    end: int
    owner: str

    @property
    def address(self):
        return self.site,self.l,self.r

    def endpoint(self):
        return Port(self.ref,self.label,self.l,self.r,self.site)

def signature(label):
    return label.casefold().removeprefix('the ').removesuffix("'s")

class ReadingGraph:
    """An entity per address. Shared spellings retrieve alternatives, never union identities."""
    def __init__(self,view,charts,limit=4096):
        self.view=view
        self.mentions={}
        self.at={}
        self.by_name=defaultdict(list)
        self.rows={}
        self.uses=set()
        self.joins=[]
        self.incomplete=False
        self.limit=limit
        self.edges={}
        self.charts=charts
        self.steps=0
        self.matches=0
        self.bindings=0
        self.inspected=0
        for ws in charts.values():
            for site,g in groupby(ws,key=lambda t:t.site):
                row=self.rows[site]=list(g)
                start=None
                for i,t in enumerate(row):
                    eligible=(t.raw[0].isupper() and t.form not in PRON|AUX|NEG|JOIN|PREP|CONTEXT|INVALID|{'a','an','the','i','we','you','my','his','her','its','our','their'})
                    if start is not None and (not eligible or t.gap.strip()):
                        self.propose(row[start:i])
                        start=None
                    if eligible and start is None:start=i
                if start is not None:self.propose(row[start:])

    def begin(self):
        self.uses.clear()
        self.joins.clear()
        self.steps=self.matches=self.inspected=self.bindings=0
        self.incomplete=len(self.mentions)>=self.limit

    def propose(self,words):
        if not words:return
        p,q=words[0],words[-1]
        addr=(p.site,int(p.i),int(q.i))
        if addr in self.mentions:return self.mentions[addr]
        if len(self.mentions)>=self.limit:
            self.incomplete=True
            return
        e=self.view.rows[p.site]
        claim=self.view.decisions[p.site].observation
        a=self.view.a
        anchor=a.get(a.get(claim).proposition).args[0]
        slot=a.value((int(p.start),int(q.end)))
        entity=a.new(Kind.ENTITY,(claim,anchor,slot))
        expr=a.expr(a.symbol(C.READING),claim,anchor,slot,entity)
        name=' '.join(t.form for t in words)
        m=Mention(entity,expr,p.site,int(p.i),int(q.i),name,p.start,q.end,e['source'])
        self.mentions[addr]=m
        self.at[p.site,p.start,q.end]=m
        self.by_name[m.owner,signature(name)].append(m)
        return m

    def note(self,s,source,rel,x,y,ids,negative):
        """Add an addressed projection without creating a signed world assertion."""
        from engine import symbol
        a=self.view.a
        def operand(p):
            m=self.mentions.get((p.site,p.l,p.r))
            if m is None and p.key and p.key[0] in ('name','entity'):
                row=s.charts[s.owner[p.site]][p.l:p.r+1]
                if row and row[0].raw[0].isupper() and all(t.site==p.site for t in row):
                    m=self.propose(row)
            return m.ref if m else a.value((p.site,int(p.l),int(p.r),symbol(p.label)))
        u,v=operand(x),operand(y)
        claims=[self.view.decisions[i].observation for i in ids]
        expr=a.expr(a.symbol(symbol('/'.join(rel))),*claims,u,v,a.value(bool(negative)))
        self.edges[expr]=dict(rel=rel,sites=list(ids),left=u,right=v,negative=negative,owner=source)
        return u,v

    def filler(self,site,start,end):
        m=self.at.get((site,start,end))
        if m:
            self.bindings+=1
            self.uses.add(m.ref)
            return m.ref

    def summary(self):
        return dict(mentions=len(self.mentions),relations=len(self.edges),used=len(self.uses),
                    joins=self.joins,bindings=self.bindings,linked=self.matches,
                    inspected=self.inspected,steps=self.steps,incomplete=self.incomplete)

    def owned_topic(self,prior,token,bound):
        """A possessive topic can control a contiguous pronoun chain conditionally."""
        if token.form not in ('he','she') or not bound:return
        path=[]
        current=token.site
        for clause in reversed(prior[-4:]):
            site=clause[0].site
            if site+1!=current or self.rows.get(site)!=clause or scoped(clause):return
            if denied(t.form for t in clause) or any(t.form in JOIN for t in clause):return
            if any(t.raw[0].isupper() for t in clause[1:]):return
            if self.view.rows[site]['meta']['doc']!=self.view.rows[token.site]['meta']['doc']:return
            path.append(site)
            current=site
            if clause[0].form==token.form:continue
            if clause[0].form not in ('my','our'):return
            end=1+len(bound)
            if len(clause)<=end or clause[end].form not in AUX:return
            if [t.form for t in clause[1:end]]!=list(bound):return
            if any(t.form in PREP|PRON|AUX|NEG for t in clause[1:end]):return
            proposal=self.propose(clause[:end])
            if proposal:return clause[1:end],tuple(path),proposal

    def examine(self,s):
        self.steps+=1
        if self.steps>self.limit*2 or not s.spend():
            self.incomplete=True
            return False
        return True

def matrix(row):
    """Preserve addresses through balanced parenthetical interruptions."""
    depth=0
    out=[]
    for t in row:
        for c in t.gap:
            depth+=(c=='(')-(c==')')
            if depth<0:return []
        if depth==0:
            # A quote closing inside a balanced aside is owned by that aside.
            # Keep the full matrix-side gap, including any outside quote.
            gap=t.gap.rsplit(')',1)[-1]
            out.append(replace(t,gap=gap) if gap!=t.gap else t)
    if depth:return []
    return out

def alias_description(s,row):
    """Marked alternative name attached to the matrix subject. Keep both owners."""
    ws=matrix(row)
    if not ws or scoped(ws) or denied(t.form for t in row):return
    cop=next((j for j,t in enumerate(ws) if t.form in BE),None)
    if not cop or cop+2>=len(ws) or ws[cop+1].form not in ('a','an'):return
    mark=next((i for i,t in enumerate(ws[:cop]) if t.form=='as'),None)
    if not mark or mark<2 or mark+1>=cop:return
    j=mark-1
    while j>0 and (ws[j].form.endswith('ly') or ws[j].form=='also'):j-=1
    if ws[j].form not in ('known','credited','named','called','listed'):return
    if j and ws[j-1].form=='also':j-=1
    name=port(s,ws[:j])
    alias=port(s,ws[mark+1:cop])
    nominal=leading(ws[cop+2:],True)
    if not nominal or not nominal[-1].raw.islower():return
    if any(t.i!=nominal[0].i+i for i,t in enumerate(nominal)):return
    y=port(s,nominal,'nominal')
    if name and alias and y and not restricted(y):return name,alias,y

def local_role(s,m,cues):
    """Recover a marked argument or list member inside its own intact source unit."""
    graph=s.view.reading_graph
    row=graph.rows[m.site]
    pos=m.l-row[0].i
    prefix=row[:pos]
    if not prefix or denied(t.form for t in row) or any(t.form in CONTEXT for t in row):return
    # Preserve quote boundaries. Earlier closed quotations stay inside their own clause.
    raw=s.view.rows[m.site]['raw']
    before=raw[:m.start-s.view.rows[m.site]['meta']['start']]
    if before.count('"')%2 or before.count('“')!=before.count('”') or before.lstrip().startswith(("'",'‘')):return
    if any(t.form in {'told','reported','said','says','claimed','according'} for t in prefix):return
    if any(t.form=='or' for t in row):return
    begin=max((j+1 for j,t in enumerate(prefix) if t.form in JOIN and j+1<len(prefix)
               and prefix[j+1].raw[0].islower() and prefix[j+1].form not in ('a','the','an')),default=0)
    part=prefix[begin:]
    if not part or scoped(part):return
    marker=next((j for j in reversed(range(len(part))) if part[j].form in PREP),None)
    if marker is None or not marker:return
    left=part[:marker]
    if not any(key(t.form) in cues and t.raw[0].islower() for t in left):return
    if any(t.raw[0].islower() and t.form not in ('the','and') for t in part[marker+1:]):return
    if any(';' in t.gap for t in part[marker:]+[row[pos]]):return
    return port(s,part[:marker+1],'role')

def participants(s,goal,cues):
    """Join only source-local conditional edges, never insert hypotheses into s.index."""
    from activation import heads,denied_type
    graph=s.view.reading_graph
    for source,edges in s.index.items():
        def bases():
            for rel,x,y,ids in edges:
                if rel==('kind','description') and not restricted(y):
                    yield x,x,y,ids
            for site,row in graph.rows.items():
                if s.view.rows[site]['source']!=source:continue
                alt=alias_description(s,row)
                if alt:yield *alt,(site,)
        for subject,name,y,ids in bases():
            if not graph.examine(s):return
            if heads(y.label)!=goal:continue
            if any(denied_type(s,source,p.key,goal) for p in (subject,name)):continue
            source_row=graph.rows[subject.site]
            body=matrix(source_row)
            if not body or denied(w.form for w in source_row) or scoped(body):continue
            if any(w.form in CONTEXT for w in body):continue
            if any(t.form=='or' for t in source_row):continue
            declared=graph.mentions.get((subject.site,subject.l,subject.r))
            alternate=graph.mentions.get((name.site,name.l,name.r))
            if not alternate or not declared:continue
            for m in graph.by_name[source,signature(name.label)]:
                if not graph.examine(s):return
                if m.site in ids:continue
                role=local_role(s,m,cues)
                if not role:continue
                result=m.endpoint()
                target=alternate.endpoint()
                original=declared.endpoint()
                arcs=[('role',role,result,(m.site,)),('possible',result,target,(m.site,name.site)),
                      ('description',original,y,ids)]
                goals=[('role',role.key,0),('possible',0,1)]
                guard='possible shared participant and marked argument under the original subject and full description'
                ports=[result,role,target]
                if target.key!=original.key:
                    arcs.append(('alias',target,original,ids))
                    goals.append(('alias',1,2))
                    guard+=' with a conditional alias'
                    ports.append(original)
                goals.append(('description',2 if target.key!=original.key else 1,y.key))
                for env,sites in unify(arcs,goals):
                    text=surface(s,result)
                    ws=s.charts[s.owner[m.site]]
                    if m.l and ws[m.l-1].site==m.site and ws[m.l-1].raw=='The':
                        article=replace(result,l=m.l-1)
                        text=surface(s,article)
                        ports=[article,*ports]
                    graph.uses.update(p.key for p in env.values() if isinstance(p.key,Ref))
                    graph.joins.append(dict(roles=[a[0] for a in arcs],sites=sites,
                                            refs=[env[j].key.id for j in sorted(env)],guard=guard))
                    yield text,[*ports,y],sites,guard,1

