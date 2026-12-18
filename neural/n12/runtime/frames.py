"""Bidirectional surface constraints. Emit word coordinates into the active chart only."""
from itertools import groupby
from language import FORMS, MODES, DET, tokenize
from engine import BUILTINS

_LEX = {w:k for k in ('give','move','lend') for w in FORMS[k]}
_LEX.update(dict.fromkeys(('own','owns','owned'),'owner'))
_LEX.update(dict.fromkeys(('receive','received','receives'),'receive'))
_MASK = set(MODES) | set('not never no unless neither nor must perhaps maybe allegedly plans planned wants wanted denies denied said says reported claims'.split())
_COP = {'is','was','were','are'}
_JOIN = {'but','and','yet','whereas','although'}
_BOUNDARY = _JOIN | _COP | set('that who which by with before after because when during to from for'.split())
_ADJUNCT = set('yesterday tomorrow today recently later earlier last next'.split())
_PRONOUN = set('i he she they we you it him her them us me this that these those'.split())
_GAP = object()

def _frame(s, lex):
    # Surface and interrogative use the same inverse. Bounds are half-open.
    positions=[i for i,w in enumerate(s) if w in lex]
    if len(positions)!=1:return
    p=positions[0]
    if p==0 or p+1==len(s):return
    op=lex[s[p]]
    a=1 if s[0] in _JOIN else 0
    end=len(s)
    head=(a,p-int(s[p-1] in ('did','do','does')))
    tail=(p+1,end)
    if s[p-1] in _COP and 'by' in s:
        b=s.index('by')
        t=s.index('to') if 'to' in s else end
        if b<=p or t<=p:return
        head=(b+1,t if t>b else end)
        tail=(a,p-1)
        if op=='owner':return op,dict(value=head,subject=tail)
        if op in ('give','lend') and t<end:
            return op,dict(actor=head,item=tail,to=(t+1,b if b>t else end))
        if op in ('give','lend') and p+1<b:
            return op,dict(actor=head,item=(p+1,b),to=tail)
        return
    if op=='owner':return op,dict(value=head,subject=tail)
    if op=='receive':
        f=s.index('from') if 'from' in s else end
        roles=dict(to=head,item=(p+1,f))
        if f<end:roles['actor']=(f+1,end)
        return 'give',roles
    if 'to' in s[p+1:]:
        t=s.index('to',p+1)
        roles=dict(actor=head,to=(t+1,end))
        if op=='move':
            if 'from' in s[p+1:t]:t=s.index('from',p+1)
            if t==p+1:return op,roles
            op='place'
        roles['item']=(p+1,t)
        return op,roles
    if op in ('give','lend'):
        cuts=[i for i in range(p+2,end) if s[i] in DET or s[i] is _GAP]
        if cuts and s[p+1] not in DET:
            return op,dict(actor=head,to=(p+1,cuts[0]),item=(cuts[0],end))
        return op,dict(actor=head,item=tail)

def _goal(q,lex):
    if q[:2]==['to','whom']:q=q[1:]+['to']
    if len(q)<3 or q[0] not in ('who','whom','where','what') or _MASK.intersection(q):return
    if q[1] in ('do','did','does'):
        s=q[2:]
        if q[0]=='where':
            s=s+([] if s[-1]=='to' else ['to'])+[_GAP]
        elif 'to' in s and q[0]=='what':
            t=s.index('to')
            s=s[:t]+[_GAP]+s[t:]
        else:
            if q[0] in ('who','whom') and s[-1]!='to':return
            s=s+[_GAP]
    else:s=[_GAP]+q[1:]
    frame=_frame(s,lex)
    if not frame:return
    op,roles=frame
    args={k:s[l:r] for k,(l,r) in roles.items()}
    hole=next((k for k,v in args.items() if v==[_GAP]),None)
    if hole and (q[0]!='where' or op in ('move','place')):
        del args[hole]
        return op,hole,args

def is_typed(question):
    """A recognized relation cannot be replaced with a lexical neighbor."""
    return _goal(tokenize(question),_LEX) is not None

def _fold(tokens,lex,row=None):
    """A taught multi-token operator occupies one port. Preserve surface coordinates."""
    forms=sorted([x.split() for x in lex if ' ' in x],key=len,reverse=True)
    if not forms:return tokens,row
    result=[]
    sources=[]
    i=0
    while i<len(tokens):
        phrase=next((z for z in forms if z and tokens[i:i+len(z)]==z),None)
        result.append(' '.join(phrase) if phrase else tokens[i])
        if row is not None:sources.append(row[i])
        i+=len(phrase) if phrase else 1
    return result,sources

def role_goal(view,q,scope):
    lex=_LEX.copy()
    for domain,tag in view.contracts:
        if domain!=scope:continue
        spec=view._schema(dict(op=tag,meta=dict(scope=scope)))
        for op in ('give','move','lend'):
            if spec==BUILTINS[op] and tag not in lex:lex[tag]=op
    return _goal(_fold(q,lex)[0],lex),lex

def bindings(view,words,question,scope='local',frontier=None):
    """Return inclusive endpoint constraints and incompatible clause IDs. No evidence writes."""
    goal,lex=role_goal(view,tokenize(question),scope)
    forced,veto=[],set()
    if not goal:return forced,veto
    op,hole,args=goal
    def same(x,y):
        def name(z):return ' '.join(z[1:] if z and z[0] in DET else z)
        a,b=name(x),name(y)
        if not a or not b:return False
        anchors=view.resolve(a,scope)
        if a==b:return len(anchors)==1 or (not anchors and a not in _PRONOUN)
        return len(anchors)==1 and anchors==view.resolve(b,scope)
    for (site,clause),group in groupby(words,key=lambda w:(w.site,w.clause)):
        row=list(group)
        s=[w.raw.casefold().replace('’',"'") for w in row]
        s,row=_fold(s,lex,row)
        if not any(w in lex for w in s):continue
        d=view.decisions.get(site)
        if d and (d.event['raw'].rstrip().endswith('?') or d.event['guard'] or not d.event['positive']
                  or d.event['meta'].get('scope','local')!=scope or 'branch' in d.reasons):
            veto.add(clause)
            continue
        negative='not' in s or 'never' in s
        if negative and frontier is not None and not (_MASK-{'not','never'}).intersection(s):
            pairs=[(x,t) for x,t in zip(s,row) if x not in ('not','never')]
            s=[x for x,t in pairs]
            row=[t for x,t in pairs]
        if _MASK.intersection(s) or any(w.endswith("n't") for w in s):
            if any(lex.get(w) in (op,{'give':'receive','place':'move'}.get(op,op)) for w in s):veto.add(clause)
            continue
        frame=_frame(s,lex)
        if not frame:continue
        verb,roles=frame
        if verb!=op:
            if {verb,op}=={'move','place'}:veto.add(clause)
            continue
        if (hole not in roles
            or not all(k in roles and same(s[slice(*roles[k])],v) for k,v in args.items())):
            veto.add(clause)
            continue
        l,r=roles[hole]
        if l<r and s[l] in DET:l+=1
        if r==len(s):
            r=next((j for j in range(l+1,r) if s[j] in _ADJUNCT and row[j].raw.islower()),r)
        if r==l+1 and s[l] in _PRONOUN and len(view.resolve(s[l],scope))!=1:
            veto.add(clause)
            continue
        if l>=r or r-l>6 or any(w in _BOUNDARY|DET for w in s[l:r]):
            continue
        if frontier is not None:
            from frontier import quoted
            if quoted(view,row):
                frontier.retain(row[l:r],'scoped',hole)
                continue
            if any(a>=b for a,b in roles.values()):continue
            ports={k:row[a:b] for k,(a,b) in roles.items()}
            frontier.signed(op,ports.get('actor',ports.get('value')),
                            ports.get('item',ports.get('subject',ports.get('to'))),
                            ports.get('to',[]),row[l:r],hole,negative,False)
        if not negative:forced.append((row[l].i,row[r-1].i,hole))
    return forced,veto

def paths(view,words,question,scope):
    """Compatibility for U4 clients, with U5 proof constraints."""
    from composition import compose_checks
    proofs,mandatory,plural=compose_checks(view,words,question,scope)
    return [(p.l,p.r,p.role,p.sites[1:]) for p in proofs],plural,mandatory

def open_roles(words,question):
    """Recover the missing side of a simple transitive occurrence with an unseen head."""
    from prose import stem,tag
    q=tokenize(question)
    if len(q)<3 or q[0] not in ('who','what') or _MASK.intersection(q):return [],set()
    obj=q[1] in ('did','does','do')
    pivot=q[-1] if obj else q[1]
    if pivot in _LEX or tag(pivot)<13 or not pivot.isalpha():return [],set()
    def arg(z):return [stem(x) for x in z if x not in DET]
    given=arg(q[2:-1] if obj else q[2:])
    if not given or len(given)>4:return [],set()
    forced,veto=[],set()
    for clause,grp in groupby(words,key=lambda w:w.clause):
        row=list(grp)
        s=[w.form for w in row]
        if s[0] in _JOIN:s=s[1:];row=row[1:]
        positions=[i for i,t in enumerate(s) if stem(t)==stem(pivot)]
        if len(positions)!=1:continue
        p=positions[0]
        if not 0<p<len(s)-1:continue
        if _MASK.intersection(s) or any(w.endswith("n't") for w in s):
            if all(a in arg(s) for a in given):veto.add(clause)
            continue
        if arg(s[:p] if obj else s[p+1:])!=given:continue
        l,r=(p+1,len(s)) if obj else (0,p)
        if s[l] in DET:l+=1
        if not 1<=r-l<=4 or any(tag(x)<13 or x in _ADJUNCT for x in s[l:r]):continue
        if not obj and not row[l].raw[0].isupper():continue
        forced.append((row[l].i,row[r-1].i,'item' if obj else 'actor'))
    return forced,veto
