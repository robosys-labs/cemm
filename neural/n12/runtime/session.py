"""Source-local descriptive edges compiled into the existing port and proof algebra."""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from alignment import qwords, key, marked, BE, AUX, MODAL, NEG, denied
from composition import Port, _occurrences, _name, _PRONOUN, _COP, _MASK, _JOIN
from frames import role_goal
from nucleus.validation import unify,validate_support
from warrants import Proof
from prose import words

@dataclass(frozen=True)
class Path:
    result:Port
    sites:tuple
    relations:tuple
    guard:str

def strip(s):
    return tuple(s[1:] if len(s)>1 and s[0] in ('a','an','the') else s)

def parts(s):
    """Decompose only explicit ownership. Each remaining nominal stays intact."""
    s=strip(s)
    if not s:return
    if 'of' in s:
        j=s.index('of')
        if j==0 or j==len(s)-1:return
        return ' '.join(s[:j]),strip(s[j+1:])
    for j,t in enumerate(s[:-1]):
        if t.endswith("'s"):
            return ' '.join(s[j+1:]),(*s[:j],t[:-2])

@lru_cache(4096)
def property_query(q):
    if len(q)<4 or q[0] not in ('who','what','which','where') or q[1] not in _COP:return
    if set(q)&(NEG|MODAL|_JOIN):return
    chain=['location'] if q[0]=='where' else []
    tail=strip(q[2:])
    while len(chain)<6:
        pair=parts(tail)
        if pair is None:break
        label,tail=pair
        if not label or len(label.split())>5:return
        chain.append(label)
    if not chain or not tail or parts(tail) or set(tail)&_PRONOUN:return
    return tuple(reversed(chain)),' '.join(tail)

def direct_port(span,identity,*,possessive=False):
    if len(span)>1 and span[0].form in ('the','a','an'):span=span[1:]
    if not span or len(span)>6 or any(w.form in _PRONOUN|_MASK|_JOIN|BE for w in span):return
    label=' '.join(w.form for w in span)
    name=label.removesuffix("'s") if possessive else label
    k=identity(name)
    if k is not None:return Port(k,name,span[0].i,span[-1].i,span[0].site)

@lru_cache(8192)
def declaration(s,quoted):
    """Only the source-independent layout is cached. Ranges are local to a clause."""
    if quoted or set(s)&((_MASK-{'not','never'})|_JOIN|MODAL|{'or','whether','perhaps','apparently'}) or any(x.endswith("n't") for x in s):return
    cop=[i for i,t in enumerate(s) if t in _COP]
    if len(cop)!=1:return
    i=cop[0]
    j=i+1
    if not i or j>=len(s):return
    negative=s[j] in NEG
    j+=int(negative)
    if j>=len(s) or denied(s[:i]+s[j:]):return
    a,b=0,i
    start=j
    own=parts(s[:i])
    invert=False
    if not own and s[j]=='the' and 'of' in s[j:]:
        own=parts(s[j:])
        if not own:return
        invert=True
        a,b=j,len(s)
        start=0
    if not own:
        if s[j]=='the' and j+1<len(s) and len(s)-j<=5 and not set(s[j+1:])&{'of','to','in','at','by','as','that','who','which'}:
            return 'role','designation',(j+1,len(s)),(0,i),negative
        return
    prop,owner=own
    if set(prop.split())&{'in','at','by','with','as','to','from','who','that','which'}:return
    if 'of' in s[a:b]:
        a=s.index('of',a,b)+1
        if 'of' in s[a:b]:return
    else:b=a+next(k for k in range(1,b-a+1) if s[a+k-1].endswith("'s"))
    end=i if invert else len(s)
    if end<=start:return
    if s[start:start+3]==('the','same','as') and s[end-1].endswith("'s") and end>start+3:
        return 'equal',prop,(a,b),(start+3,end),negative
    if s[start] in ('in','at','inside') and start+1<end:
        return 'located',prop,(a,b),(start+1,end),negative
    if set(s[start:end])&{'as','who','which','that','by','because','to','from','if','before','after'}:return
    return 'prop',prop,(a,b),(start,end),negative

class Session:
    """One transient projection per evidence cut, partitioned by source and scope."""
    def __init__(self,view,docs,scope,charts,budget=4096):
        self.view=view
        self.charts=charts
        if not hasattr(view,'reading_graph') or view.reading_graph.charts is not charts:
            from identities import ReadingGraph
            view.reading_graph=ReadingGraph(view,charts)
        self.scope=scope
        self.remaining=budget
        self.incomplete=False
        self.owner={}
        self.index=defaultdict(list)
        self.blocked=defaultdict(list)
        self.issues=[]
        self.pending=[]
        self.rules=[]
        self.guards={}
        _,lex=role_goal(view,[],scope)
        self.lex=lex
        def identity(name):
            if not name or name in _PRONOUN:return
            ids=view.resolve(name,scope)
            if len(ids)<2:return ('entity',ids[0]) if ids else ('name',name)
        self.identity=identity
        for doc,events in docs.items():
            owner=events[0]['source']
            self.index.setdefault(owner,[])
            ws=charts[doc]
            for e in events:self.owner[e['id']]=doc
            for _,grp in groupby(ws,key=lambda w:w.clause):
                if not self.spend():break
                row=list(grp)
                raw=view.rows[row[0].site]['raw']
                # Never strip outer scope from a subordinate clause.
                if any(w.site==row[0].site for w in ws[max(0,row[0].i-1):row[0].i]):continue
                if row[-1].i+1<len(ws) and ws[row[-1].i+1].site==row[0].site:continue
                s=tuple(w.form for w in row)
                quoted=any(c in raw for c in '"“”‘') or raw.lstrip().startswith("'")
                result=declaration(s,quoted)
                if result:
                    kind,prop,subject,value,neg=result
                    x=direct_port(row[slice(*subject)],identity,possessive=True)
                    y=direct_port(row[slice(*value)],identity,possessive=kind=='equal')
                    if x and y:
                        self.add(owner,(kind,prop),x,y,(row[0].site,),neg)
            from observations import project
            for _,chunk in groupby(ws,key=lambda w:w.site):
                if not self.spend():break
                project(self,owner,list(chunk))
            if self.incomplete:break
        for source,rows in self.index.items():
            denied_edges={(r,x.key,y.key):ids for r,x,y,ids in self.blocked[source]}
            clean=[]
            for rel,x,y,ids in rows:
                opposing=denied_edges.get((rel,x.key,y.key))
                if rel[0]=='kind' and not opposing:
                    opposing=next((neg for r,a,b,neg in self.blocked[source] if r==rel and a.key==x.key
                                    and y.label.split()[-1]==b.label),None)
                if opposing:self.issues.append(dict(state='disputed',support=ids+opposing,property=rel[1]))
                else:clean.append((rel,x,y,ids))
            self.index[source]=clean

    def add(self,source,rel,x,y,ids,negative):
        self.view.reading_graph.note(self,source,rel,x,y,ids,negative)
        dest=self.blocked if negative else self.index
        dest[source].append((rel,x,y,ids))

    def spend(self):
        if self.remaining<=0:
            self.incomplete=True
            return False
        self.remaining-=1
        return True

    def learned(self,source):
        """Active examples for this evidence cut. No predicted edges are teaching inputs."""
        from observations import examples,nominal_examples
        from itertools import chain
        if not hasattr(self,'_learned'):self._learned={}
        if source not in self._learned:
            table=defaultdict(list)
            for e in chain(examples(self,source),nominal_examples(self,source)):
                table[e.operation,e.slot].append(e)
            self._learned[source]=table
        return self._learned[source]

    def models(self,source,prop,edges):
        # Learn possible role correspondences from independent, co-described pairs.
        observed=defaultdict(list)
        for rel,x,y,sites in edges:
            if rel==('prop',prop):observed[x.key,y.key].append(sites)
        groups=defaultdict(dict)
        for rel,x,y,sites in edges:
            if rel[0]!='event' or x.key==y.key:continue
            for inv,(a,b) in enumerate(((x,y),(y,x))):
                for other in observed.get((a.key,b.key),()):
                    if not self.spend():return
                    if set(sites)&set(other):continue
                    groups[rel,inv][a.key,b.key]=sites+other
        for (rel,inv),pairs in groups.items():
            for (a,b),ids in pairs.items():
                for (c,d),more in pairs.items():
                    if not self.spend():return
                    if {a,b}&{c,d} or set(ids)&set(more):continue
                    basis=ids+more
                    self.rules.append(dict(operation=rel[1],property=prop,inverse=bool(inv),
                                           support=basis,source=source,state='unresolved'))
                    yield rel,inv,basis
                    break
                else:continue
                break

    def solve(self,query):
        chain,label=query
        origin=self.identity(label)
        paths=[]
        relevant=False
        for source,edges in self.index.items():
            if any(r[1] in chain for r,x,y,ids in edges+self.blocked[source]):relevant=True
            if origin is None:continue
            if len(chain)==2 and chain[1]=='location':
                for env,ids in unify(edges,[(('located',chain[0]),origin,0)]):
                    paths.append(Path(env[0],ids,chain,'located property'))
            for prop in dict.fromkeys(chain):
                for rel,inv,basis in self.models(source,prop,edges):
                    for kind,x,y,support in tuple(edges):
                        if kind!=rel or set(support)&set(basis):continue
                        if not self.spend():return paths,relevant
                        if inv:x,y=y,x
                        if any(r==('prop',prop) and u.key==x.key and v.key==y.key
                               for r,u,v,_ in self.blocked[source]):continue
                        if any(r==('prop',prop) and u.key==x.key for r,u,_,_ in edges):continue
                        edges.append((('derived',prop),x,y,support+basis))
            # Extend only the requested identity along exact property slots.
            def walk(start,i,seen,goals,links):
                if not self.spend():return
                prop=chain[i]
                if (start,prop) in seen:return
                if len(seen)>=12:
                    self.incomplete=True
                    return
                advanced=False
                for kind in ('prop','derived','equal'):
                    for env,ids in unify(edges,[((kind,prop),start,0)]):
                        if not self.spend():return
                        advanced=True
                        y=env[0]
                        nxt=i+int(kind!='equal')
                        path=goals+(kind+' '+prop,)
                        deps=tuple(dict.fromkeys(links+ids))
                        if nxt<len(chain):
                            yield from walk(y.key,nxt,seen|{(start,prop)},path,deps)
                        else:
                            if any(r==('prop',prop) and u.key==origin and v.key==y.key
                                   for r,u,v,_ in self.blocked[source]):continue
                            guard='possible acquired role mapping' if any(g.startswith('derived ') for g in path) else 'source-relative property path'
                            yield Path(y,deps,path,guard)
                if links and not advanced:
                    disputes=[]
                    for r,x,y,ids in self.blocked[source]:
                        if r!=('prop',prop) or x.key!=start:continue
                        dispute=next((e for e in self.issues if e['support'][-1]==ids[0]),None)
                        if dispute:disputes.extend(dispute['support'])
                    self.pending.append((start,prop,tuple(dict.fromkeys(links+tuple(disputes))),
                                         'disputed' if disputes else 'unresolved'))
            paths.extend(walk(origin,0,set(),(),()))
        return paths,relevant

    def designations(self,doc,proof):
        if proof.role!='actor' or not proof.l or len(proof.sites)!=1:return []
        ws=self.charts[doc]
        if ws[proof.l-1].form!='the' or ws[proof.l-1].site!=ws[proof.l].site:return []
        label=' '.join(w.form for w in ws[proof.l:proof.r+1])
        event=self.view.rows[proof.sites[0]]
        source=event['source']
        result=[]
        # A title can have a stated restriction. Keep it in the hypothesis.
        for kind,subject,value,sites in self.index.get(source,[]):
            if kind!=('prop',label) or sites[0]>=event['id']:continue
            if self.view.rows[sites[0]]['at']>event['at']:continue
            if 'of' not in qwords(self.view.rows[sites[0]]['raw']):continue
            if not self.spend():break
            result.append(Path(value,sites+proof.sites,('designation',label,'of',subject.label,proof.relation),
                               'same restricted role in this account'))
        for env,ids in unify(self.index.get(source,[]),[(('role','designation'),self.identity(label),0)]):
            if ids[0]>=event['id'] or self.view.rows[ids[0]]['at']>event['at']:continue
            if not self.spend():break
            result.append(Path(env[0],ids+proof.sites,('designation',proof.relation),'same role in this account'))
        return result

    def split(self,path):
        # No cross-document certification. Each dependency has its own bound claim.
        by_doc=defaultdict(list)
        for i in dict.fromkeys((path.result.site,*path.sites)):
            by_doc[self.owner[i]].append(i)
        for part in by_doc.values():
            if not validate_support(self.view,tuple(part),tuple(self.view.decisions[i].observation for i in part)):
                raise ValueError('inactive reading premise')
        doc=self.owner[path.result.site]
        local=tuple(by_doc.pop(doc))
        dependencies=tuple(i for part in by_doc.values() for i in part)
        p=path.result
        z=Proof(p.l,p.r,'value',local,'session',path.guard,path.relations,dependencies)
        return doc,z

    def describe(self):
        return dict(incomplete=self.incomplete,models=self.rules,disputes=self.issues,
                    occurrences=[dict(relation=r,subject=x.label,value=y.label,sites=ids,source=source,
                                      subject_address=(x.site,x.l,x.r),value_address=(y.site,y.l,y.r))
                                 for source,edges in self.index.items() for r,x,y,ids in edges])

def restricted_properties(view,charts,query,frontier):
    """Keep a scoped or disjunctive value attached to the exact property."""
    chain,owner=query
    if len(chain)!=1:return False
    held=False
    for ws in charts.values():
        for site,g in groupby(ws,key=lambda w:w.site):
            row=list(g)
            s=tuple(w.form for w in row)
            raw=view.rows[site]['raw']
            quoted=any(c in raw for c in '“”"‘') or raw.lstrip().startswith("'")
            restricted=quoted or bool(set(s)&(MODAL|{'unless','perhaps','allegedly'}))
            if not restricted and 'or' not in s:continue
            for i,token in enumerate(s):
                if token not in BE:continue
                end=i
                while end and s[end-1] in MODAL|AUX:end-=1
                if not any(parts(s[j:end])==(chain[0],tuple(owner.split())) for j in range(end)):continue
                held=True
                values=row[i+1:]
                if restricted or denied(s):
                    frontier.retain(values or row,'scoped','value',operator=chain[0])
                else:
                    for is_or,branch in groupby(values,key=lambda w:w.form=='or'):
                        if not is_or:frontier.retain(list(branch),'unresolved','value',operator=chain[0],
                                                     assumption='alternative in the report')
                break
    return held

def prepare(view,docs,scope,q,charts,compiled,frontier,budget=4096,inspect=False):
    query=property_query(tuple(qwords(q)))
    # A confirmed short name may address a prior document. Keep the
    # observations distinct and index the endpoint in its original chart.
    foreign=[]
    for doc,(proofs,*_) in compiled.items():
        for z in list(proofs):
            if z.rule!='composition' or len(z.sites)<2:continue
            rows=[view.rows[i] for i in z.sites]
            if len({e['meta']['doc'] for e in rows})==1:continue
            proofs.remove(z)
            if len({e['source'] for e in rows})!=1 or not any(i in frontier.confirmed for i in z.sites):continue
            port=Port(('mention',z.sites[0]),'reference',z.l,z.r,z.sites[0])
            foreign.append(Path(port,z.sites,z.anchors,'explicit name clarification'))
    actors=any(z.role=='actor' and z.l and charts[doc][z.l-1].form=='the'
               for doc,(proofs,*_) in compiled.items() for z in proofs)
    if not (query or actors or inspect or foreign):return {}
    session=Session(view,docs,scope,charts,budget)
    paths=[]
    if query:
        paths,relevant=session.solve(query)
        relevant|=restricted_properties(view,charts,query,frontier)
        for start,prop,ids,state in session.pending:
            for rows in session.index.values():
                for rel,x,y,sites in rows:
                    if y.key!=start or not set(sites).issubset(ids):continue
                    ws=charts[session.owner[y.site]]
                    frontier.retain(ws[y.l:y.r+1],state,'dependency',ids,operator=prop,
                                    assumption='intermediate participant')
                    break
        for source,rows in session.blocked.items():
            for rel,x,y,ids in rows:
                if rel!=('prop',query[0][0]) or x.key!=session.identity(query[1]):continue
                dispute=next((r for r in session.issues if r['support'][-1]==ids[0]),None)
                ws=charts[session.owner[y.site]]
                frontier.retain(ws[y.l:y.r+1],'disputed' if dispute else 'contradicted','value',
                                dispute['support'] if dispute else ids,operator=rel[1])
        if relevant and not any(data[0] for data in compiled.values()):
            for doc in compiled:
                compiled[doc]=([], 'session',True,False,'unresolved property path')
    if actors:
        for doc,(proofs,*_) in compiled.items():
            for proof in list(proofs):
                ws=charts[doc]
                if (proof.sites[0],ws[proof.l].start,ws[proof.r].end) in frontier.opposed:continue
                found=session.designations(doc,proof)
                if found:
                    proofs.remove(proof)
                    paths.extend(found)
    for path in paths+foreign:
        doc,z=session.split(path)
        results,route,required,plural,reason=compiled[doc]
        if z not in results:results.append(z)
        compiled[doc]=(results,'session',True,False,'conditional source path')
    frontier.incomplete|=session.incomplete
    return session.describe()


def descriptive_reply(machine,text,at):
    """Recognize a self-contained property report about a retained participant."""
    from reading import live
    from prose import split
    if len(list(split(text)))!=1 or any(c in text for c in '"“”‘'):return False
    q=tuple(qwords(text))
    layout=declaration(q,False)
    if not layout or layout[0]!='prop':return False
    head=parts(q[:next(i for i,x in enumerate(q) if x in _COP)])
    if not head or not head[1]:return False
    view=machine.view(at)
    docs=live(view,'local')
    for events in docs.values():
        if events[0]['source']!='document':continue
        for e in events:
            seq=tuple(qwords(e['raw']))
            if any(seq[i:i+len(head[1])]==head[1] for i in range(len(seq))):return True
    return False

