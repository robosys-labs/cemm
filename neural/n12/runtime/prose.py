"""English projection of retained episodes. No answer keys or learned scores here."""
from dataclasses import dataclass
from functools import lru_cache
from collections import Counter
import numpy as np
from signals import units

def split(text):
    # Preserve predecessor's opaque token stream for option replay.
    start=0
    for i,c in enumerate(text):
        if c=='.' and i and text[i-1].isupper() and (i==1 or not text[i-2].isalnum()):
            # Initial chain or interior initial surrounded by proper-name tokens.
            import re
            left=text[max(start,i-40):i-1].rstrip()
            right=text[i+1:i+40].lstrip(' \t')
            if right and right[0].isupper() and (right[1:2]=='.' or
                    re.search(r'(?:^|\s)[A-Z](?:\.|[a-z]+)$',left)):continue
        if c in '.!?\n' and not (c=='.' and i and text[i-1].isdigit() and text[i+1:i+2].isdigit()):
            raw=text[start:i+1]
            if any(x.isalnum() for x in raw):yield start,raw
            start=i+1
    if any(x.isalnum() for x in text[start:]):yield start,text[start:]

def scan(text):
    i=0
    while i<len(text):
        if not text[i].isalnum():
            i+=1
            continue
        a=i
        i+=1
        while i<len(text):
            c=text[i]
            if not c.isalnum() and not (text[i+1:i+2].isalnum() and
                (c in "-'’" or c in '.,:' and text[i-1].isdigit() and text[i+1].isdigit())):break
            i+=1
        yield a,i,text[a:i]

@dataclass(slots=True)
class Word:
    raw:str
    i:int
    site:int
    clause:int
    start:int
    end:int
    gap:str
    @property
    def form(self):return self.raw.casefold().replace('’',"'")

classes=[
 'a an the', 'is am was were be been are being', 'does did do has have had will can could should would may might shall must',
 'of', 'to', 'on in at into onto near within outside through over around under across along during upon throughout',
 'by', 'for from as with without about between against than before after until since per among during towards toward while',
 'that who which whose whom what how where why when', 'and or but nor yet although because so whereas though if unless',
 'his her their its our your my these those this another such some other each all any both many more most no every',
 'i me you he she we us it they them him herself himself themselves itself there here',
 'first second third fourth fifth sixth seventh eighth ninth tenth last next previous',
 'not never', 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion zero',
 'day days week weeks month months year years century centuries hours hour minute minutes seconds second decades decade',
 'january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday'
]
tags={w:i for i,line in enumerate(classes,1) for w in line.split()}
def tag(x):
    if x[0].isdigit():return 18
    if x in tags:return tags[x]
    if x.endswith('ed'):return 19
    if x.endswith('ing'):return 20
    if x.endswith('ly'):return 21
    if x.endswith("'s"):return 22
    if x.endswith('s'):return 23
    return 24
irregular=dict(drove='drive',driven='drive',slept='sleep',sang='sing',ate='eat',eaten='eat',felt='feel',threw='throw',thrown='throw',taught='teach',caught='catch',grew='grow',grown='grow',thought='think',woke='wake',kept='keep',gave='give',given='give',took='take',taken='take',made='make',went='go',gone='go',
               came='come',ran='run',got='get',bought='buy',sold='sell',knew='know',known='know',
               found='find',left='leave',brought='bring',told='tell',said='say',wrote='write',written='write',
               saw='see',seen='see',built='build',began='begin',begun='begin',became='become',children='child',
               called='call',won='win',people='person',men='man',women='woman',born='birth')
@lru_cache(32768)
def stem(x):
    x=irregular.get(x,x).removesuffix("'s")
    if len(x)>4 and x.endswith(('ies','ied')):return x[:-3]+'y'
    for s in ('ing','ed','s'):
        if len(x)>len(s)+2 and x.endswith(s):
            x=x[:-len(s)]
            if s!='s' and x[-1]==x[-2] and x[-1] not in 'ls':x=x[:-1]
            break
    return x[:-1] if len(x)>3 and x.endswith('e') else x

def words(events):
    out=[]
    c=0
    for e in events:
        raw=e['raw']
        base=e['meta']['start']
        c+=1
        last=0
        parts=list(scan(raw))
        for k,(a,b,t) in enumerate(parts):
            gap=raw[last:a]
            if ';' in gap or t.casefold() in ('but','although','whereas','yet','unless') or (
                t.casefold()=='and' and k+2<len(parts) and parts[k+1][2][0].isupper()
                and (tag(parts[k+2][2].casefold()) in (2,3,19,23) or parts[k+2][2].casefold() in irregular)):c+=1
            out.append(Word(t,len(out),e['id'],c,base+a,base+b,gap))
            last=b
    return out

def question_type(q):
    for i,x in enumerate(q):
        if x in ('who','whom','whose'):return 1
        if x=='when':return 2
        if x=='where':return 3
        if x=='why':return 4
        if x=='how':return 5 if set(q).intersection(('many','much','long','old','often','far','high','large','tall')) else 6
        if x in ('which','what'):
            if set(q[i:i+4]).intersection(('date','year','month','century','time','day','decade','period')):return 2
            if set(q[i:i+4]).intersection(('number','percentage','percent','amount','age','size','population','distance')):return 5
            return 7 if x=='which' else 8
    return 0

def cut_features(ws,q,extra=()):
    """Columnar enumeration. Each row points to exactly one retained interval."""
    form=[w.form for w in ws]
    root=list(map(stem,form))
    t=np.array(list(map(tag,form)))
    cap=np.array([w.raw[0].isupper() for w in ws])
    n=len(ws)
    pos=np.arange(n)
    sent=np.array([w.site for w in ws])
    cl=np.array([w.clause for w in ws])
    starts=np.r_[True,cl[:-1]!=cl[1:]]
    ends=np.r_[starts[1:],True]
    gap=np.array([int(any(c in w.gap for c in ',;:()—–'))+2*int(any(c in w.gap for c in '"“”‘’')) for w in ws])
    q=[x.casefold().replace('’',"'") for _,_,x in scan(q)]
    qr=list(map(stem,q))
    qt=question_type(q)
    qset=set(qr)
    content={stem(x) for x in q if tag(x)>=13}
    matches=np.array([x in content for x in root])
    anymatch=np.array([x in qset for x in root])
    exact=np.array([x in q for x in form])
    freq=Counter(root)
    count=np.array([freq[x] for x in root])
    mass=matches/np.sqrt(count)
    numbers=(t==15)|(t==18)
    years=np.array([len(s)==4 and s.isdigit() for s in form])
    fn=t<13
    proper=cap&~fn
    finite=np.array([s in irregular for s in form])|(t==2)|(t==3)|(t==19)
    # Bidirectional distances to the closest predicate and lexical anchors.
    def distances(flag):
        return (pos-np.maximum.accumulate(np.where(flag,pos,-200)),
                np.minimum.accumulate(np.where(flag,pos,n+200)[::-1])[::-1]-pos)
    prev,nxt=distances(finite)
    left,right=distances(matches)
    roles=np.where((t==16)|(t==17)|years,4,np.where(nxt<prev,1,2))
    prep=np.r_[False,np.isin(t[:-1],[5,6,7,8])]
    roles[prep]=3
    lengths=np.arange(1,min(16,n)+1)
    l=np.repeat(pos,len(lengths))
    r=l+np.tile(lengths-1,n)
    ok=(r<n)&(cl[l]==cl[np.minimum(n-1,r)])
    l,r=l[ok],r[ok]
    # Longer fragments only at constituents, never an absolute position cutoff.
    good=(r-l<6)|((starts[l]|(gap[l]>0)|fn[np.maximum(0,l-1)]|proper[l]|finite[np.maximum(0,l-1)])&
         (ends[r]|(gap[np.minimum(n-1,r+1)]>0)|fn[np.minimum(n-1,r+1)]|proper[r]|finite[np.minimum(n-1,r+1)]))
    l,r=l[good],r[good]
    # A licensed complement need not stop at the free enumeration budget.
    if extra:
        missing=sorted(set(extra)-set(zip(l,r)))
        if missing:
            if any(i<0 or j>=n or j<i or sent[i]!=sent[j] for i,j in missing):
                raise ValueError('foreign interval')
            i,j=zip(*missing)
            l,r=np.r_[l,list(i)],np.r_[r,list(j)]
    length=r-l+1
    a,b=np.maximum(0,l-1),np.minimum(n-1,r+1)
    def prefix(x):return np.r_[0,np.cumsum(x)]
    def span(x):
        z=prefix(x)
        return z[r+1]-z[l]
    def side(x,width):
        z=prefix(x)
        return z[l]-z[np.maximum(0,l-width)],z[np.minimum(n,r+1+width)]-z[r+1]
    def block(x,idx):return np.bincount(idx,weights=x)[idx]
    def fixed(x):return np.full(len(l),x)
    def at(x,ix,off=0):
        return np.where((ix+off<0)|(ix+off>=n),-1,x[np.clip(ix+off,0,n-1)])
    # Structural coordinates. Tags are observations. Their relevance is fitted.
    g=[fixed(qt),fixed(len(q)),fixed(tag(q[1]) if len(q)>1 else 0),fixed(tag(q[-1]) if q else 0),
       fixed(any(tag(v)==3 for v in q)),length,starts[l],ends[r],gap[l],at(gap,r,1),
       span(gap>0)-(gap[l]>0),roles[l],roles[r],prev[l].clip(max=16),nxt[r].clip(max=16)]
    for x in (t,proper,finite,numbers):
        g.extend([at(x,l,-1),x[l],x[r],at(x,r,1)])
    g.extend([at(t,l,-2),at(t,r,2),at(t,l,1),at(t,r,-1)])
    for x in (proper,fn,numbers,years,t==16,t==17,finite,t==10,t==12):
        g.extend([span(x),span(x)/length])
    g.extend([span(np.array(list(map(len,form)))),np.array(list(map(len,form)))[l],
              np.array([len(x) for x in form])[r],(proper[l]&proper[a]&~starts[l]),proper[r]&proper[b]&~ends[r]])
    # Context and direction. All alignments come from this active cut.
    sm=block(mass,sent)
    cm=block(mass,cl)
    align=np.array([qr.index(x)+1 if x in content else 0 for x in root])
    qlast=np.array([x in qr[-2:] and x in content for x in root])
    qfirst=np.array([x in qr[:3] and x in content for x in root])
    h=[fixed(len(content)),fixed(sum(x in freq for x in content)),l/n,sm[l],cm[l],sm[l]-sm.max(),cm[l]-cm.max(),
       block(matches,sent)[l],block(matches,cl)[l],block(anymatch,sent)[l],block(exact,sent)[l],
       block(matches,sent)[l]/block(np.ones(n),sent)[l],span(count)/length,count[l],count[r],
       span(exact)/length,span(matches)/length,span(anymatch),span(mass),sm[l]-span(mass),cm[l]-span(mass),
       left[a].clip(max=30),right[b].clip(max=30),left[l].clip(max=30),right[r].clip(max=30),
       matches[l],matches[r],anymatch[l],anymatch[r]]
    for x in (matches,anymatch,align,qlast,qfirst):
        h.extend([at(x,l,-1),at(x,r,1),at(x,l,-2),at(x,r,2)])
    for width in (3,6,12,24):
        before,after=side(mass,width)
        h.extend([before,after,before+after])
    for x in (anymatch,qlast,qfirst):
        h.extend(side(x,4))
    # Recover the gap in either direction. Keep absolute positions out of the model.
    # A lexically novel predicate can still align by its use between arguments.
    places=[j for j,x in enumerate(q) if tag(x)==9]
    hole=places[0] if places else 0
    qcontent=[x for x in qr if x in content]
    boundary=next((j for j in range(hole+1,len(q)) if tag(q[j]) in (2,3)),len(q))
    focus=qr[hole+1:min(hole+4,boundary)]
    qfocus=np.array([v in focus for v in root])
    def aligned(items):
        return np.array([x in items for x in root])
    before=aligned(qr[:hole])
    after=aligned(qr[hole+1:])
    g.extend([fixed(hole),fixed(len(q)-hole),fixed(boundary-hole),fixed(tag(q[hole+1]) if hole+1<len(q) else 0),
              fixed(qt in (1,2,3)),fixed(qt==5),fixed(qt==4),fixed(qt==1),fixed(qt==3),
              fixed(qt==2),fixed(qt==5 and 'long' in q),fixed(qt==5 and 'many' in q)])
    # Match context pairs and their order against the source with the proposed span omitted.
    def order_pairs(tokens):
        return set(zip(tokens,tokens[1:]))
    pairs=order_pairs(qr)
    adjacent=np.array([i>0 and (root[i-1],v) in pairs for i,v in enumerate(root)])
    h.extend([block(adjacent,sent)[l],block(adjacent,cl)[l],*side(adjacent,6),
              block(qfocus,sent)[l],*side(qfocus,2),*side(before,4),*side(after,4)])
    for mask in (aligned(qcontent[:1]),aligned(qcontent[-1:]),qfocus):
        h.extend([at(mask,l,-1),at(mask,r,1),at(mask,l,-2),at(mask,r,2),*side(mask,6)])
    # Typed agreement at a gap can be learned from very few examples with shared features.
    h.extend([at(finite&matches,l,-1),at(finite&matches,r,1),*side(finite&matches,3)])
    # Relational features observe the omitted argument on both sides. These indicators
    # are inputs, never hand-assigned votes. The same role can occur far into a document.
    def mask(values):return np.array([u in values for u in form])
    wh=q[hole] if q else ''
    def role_cues(q):
        aux=next((k for k in range(hole+1,len(q)) if tag(q[k]) in (2,3)),len(q))
        head=q[hole+1:aux]
        right=q[aux+1:]
        if aux==len(q):right=q[hole+1:]
        return head,right
    head,tail=role_cues(q)
    colors={'color','colour'}
    naming={'name','named','names','called','nickname'}
    asked_name=bool(set(q)&naming)
    introduction=mask(naming|{'call','named','called','known'})
    motivation=mask({'because','since','so','why','for','due','therefore','reason'})
    stop=fn|finite|(t==21)
    place=mask({'in','at','into','from','to','near','on','outside','inside','by','within','around'})
    pronoun=(t==12)
    words_seen=set(q)
    actor_request=wh in ('who','what','which') and boundary==len(q)
    patient_request=bool(set(q)&{'do','did','does'})
    links=aligned([stem(x) for x in tail if tag(x)>=13])
    isstory=np.mean(pronoun)
    topic=aligned([stem(x) for x in head if tag(x)>=13])
    g.extend([fixed(asked_name),fixed(bool(words_seen&colors)),fixed(actor_request),
              fixed(patient_request),fixed(len(tail)),fixed(len(head)),fixed(isstory),
              fixed(np.mean(proper)),fixed(np.mean(numbers)),fixed(np.mean(ends)),
              fixed(np.mean(count)),fixed(any(x in q for x in ('first','beginning','before'))),
              fixed(any(x in q for x in ('last','finish','after','end'))),
              span(introduction),span(phrase:=((t>=13)&~finite&(t!=21))),span(place),
              at(place,l,-1),at(place,l,-2),at(place,r,1),*side(introduction,3),
              *side(motivation,2),at(stop,r,1),at(stop,l,-1),at(stop,l,1),
              at(cap,l,-1),at(cap,r,1),cap[l],cap[r],at(pronoun,l,-1),
              at(t,l,-3),at(t,r,3),span(t==1),span(t==11),span(t==6),
              (ends[r]|stop[b])&(starts[l]|stop[a]),(starts[l]|(t[a]==1))&(ends[r]|stop[b]),
              (at(t,l,-1)==1)&(ends[r]|stop[b])])
    # Neighborhood of the proposed head: attachment, direction and immediate modifiers.
    article_left=np.maximum(l-1-(t[a]==1),0)
    article_right=np.minimum(r+1+(t[b]==1),n-1)
    h.extend([links[article_left],links[article_right],matches[article_left],matches[article_right],
              (links&finite)[article_left],(links&finite)[article_right],
              count[article_left],count[article_right],topic[article_right],topic[article_left],
              *side(topic,3),*side(links,2),*side(links,5),
              *side(matches&proper,6),*side(matches&~proper,6),
              block(links,sent)[l],block(topic,sent)[l],block(matches&~proper,cl)[l],
              (matches&~proper)[article_left],(matches&~proper)[article_right]])
    # Distinguish recurrent mentions from isolated choices. Repetition supports retrieval,
    # not independent corroboration. Never join claims using this count.
    own=np.array([x.endswith("'s") for x in form])
    same_person=aligned([stem(x) for x in q if x.endswith("'s")])
    h.extend([*side(same_person,5),*side(own,3),span(own),span(links),span(topic),
              at(links,r,1)&(t[l]!=1),span(adjacent),block(introduction,sent)[l],
              block(motivation,sent)[l],block(proper&~anymatch,sent)[l]])
    # Evaluate the proposed substitution against each DISTINCT question anchor.
    # Remove the proposed answer before measuring evidence for the remaining ports.
    # Repeating a known name cannot replace a missing predicate.
    hits=np.zeros(len(l))
    in_clause=np.zeros(len(l))
    near_left=np.zeros(len(l))
    near_right=np.zeros(len(l))
    reach=np.zeros(len(l))
    reach_order=np.zeros(len(l))
    cover_l=np.zeros(len(l))
    cover_r=np.zeros(len(l))
    dropped=np.zeros(len(l))
    unique=list(dict.fromkeys(v for v in qr if v in content and v in freq))
    for j,u in enumerate(unique):
        eq=np.equal(root,u)
        dl,dr=distances(eq)
        ca=np.where(l>0,dl[a]+1,200)
        cb=np.where(r+1<n,dr[b]+1,200)
        d=np.minimum(ca,cb)
        inside=span(eq)
        elsewhere=block(eq,sent)[l]-inside>0
        in_clause+=block(eq,cl)[l]-inside>0
        hits+=elsewhere
        near_left+=1/(1+ca)
        near_right+=1/(1+cb)
        reach+=1/(1+d)
        reach_order+=(j+1)*(1/(1+ca)-1/(1+cb))
        cover_l+=ca<=8
        cover_r+=cb<=8
        dropped+=(inside>0)&~elsewhere
    h.extend([hits,in_clause,hits-hits.max(),in_clause-in_clause.max(),dropped,
              cover_l,cover_r,cover_l+cover_r,np.minimum(cover_l,cover_r),
              near_left,near_right,reach,reach_order,reach-reach.max(),reach/max(1,len(unique))])
    # Source order and grammatical attachment at both borders.
    clean=np.where(np.isin(t,[1,2,3,11,21]),0,1)
    h.extend([span(links)/length,span(aligned(head)),span(qlast),span(qfirst),span(t==19),span(t==20),
              span(finite&~matches),span(fn&anymatch),span(clean),span(cap),span(t==14),span(t==23),
              span(t==21),span(t==2),span(t==4),span(t==5),span(t==8),span(t==3)])
    for x in (proper,finite,matches,topic,place,motivation,introduction):
        before,after=distances(x)
        h.extend([before[a].clip(max=16),after[b].clip(max=16)])
    # A binding can be a whole name, a quoted value or a complete nominal complement.
    punct=np.array([int(',' in w.gap)+2*int(':' in w.gap)+4*int('(' in w.gap or ')' in w.gap)
                    +8*int(any(c in w.gap for c in '"“”')) for w in ws])
    h.extend([punct[l],at(punct,r,1),span(punct>0)-(punct[l]>0),
              at(t,r,-1),at(t,l,1),at(t,r,-2),at(t,l,2),
              span(t==24),span((t==22)|(t==11)),span(proper&~anymatch),
              count[l]/np.max(count),count[r]/np.max(count),at(count,l,-1),at(count,r,1),
              span(count==1)/length,span(years)/length])
    for x in (matches,anymatch,finite):
        h.extend([at(x,article_left,-1),at(x,article_right,1)])
    return l,r,np.asarray(g+h,dtype=np.float32).T,len(g),roles,matches

def nominal_holes(ws,q):
    """Short introductions and copular properties bind mentions, never global identities."""
    from itertools import groupby
    deny={'not','never','if','might','may','could','would','denied','reportedly','claims','said'}
    query=[t.lower().replace('’',"'") for _,_,t in scan(q)]
    naming={'name','called','named','nickname'}
    isname=bool(naming.intersection(query)) and query[0] in ('what','which',"what's")
    isplace=len(query)>=3 and query[:2] in (['where','is'],['where','was'],['where','were'],['where','are'])
    if not isname and not isplace:return [],set()
    keys=[stem(t) for t in query if tag(t)>=13 and t not in naming and t!="what's"]
    if not keys:return [],set()
    options=[]
    veto=set()
    last=[]
    for clause,grp in groupby(ws,key=lambda w:w.clause):
        row=list(grp)
        s=[w.form for w in row]
        roots=list(map(stem,s))
        hold=deny.intersection(s) or any(x.endswith("n't") for x in s)
        if isname:
            for j,x in enumerate(s):
                if x not in naming or not j or hold:continue
                start=j+1
                if start<len(s) and tag(s[start])==2:start+=1
                if start>=len(s) or not row[start].raw[0].isupper() or tag(s[start])<13:continue
                end=start
                while end+1<len(s) and row[end+1].raw[0].isupper() and tag(s[end+1])>=13 and row[end+1].gap.isspace():end+=1
                if end-start>=5:continue
                distance=next((j-k for k in range(j-1,-1,-1) if roots[k] in keys),0)
                if not distance and tag(s[j-1]) in (11,12) and keys[-1] in last:
                    # Weak contact stays probabilistic until referent identity is bound.
                    continue
                if not distance or distance>4:continue
                options.append((distance,row[start].i,row[end].i,'name'))
        if isplace:
            for j,x in enumerate(s):
                if j==0 or tag(x)!=2 or [v for k,v in enumerate(roots[:j]) if tag(s[k])>=13]!=keys:continue
                if hold:
                    veto.add(clause)
                    continue
                if j+2<len(s) and s[j+1] in ('in','at','near','inside','outside','on'):
                    k=j+2+int(tag(s[j+2])==1)
                    if 0<len(s)-k<=5 and all(tag(v)>=13 for v in s[k:]):
                        options.append((1,row[k].i,row[-1].i,'location'))
        last=roots
    return [(i,j,k) for _,i,j,k in options],veto
