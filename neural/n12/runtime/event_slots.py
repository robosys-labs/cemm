"""Small local neural slot decoder, shared by questions and passages."""
from dataclasses import dataclass
from alignment import qwords,DET,PRON,MODAL,NEG,denied
from evidence_map import load
import numpy as np
# The lexicon proposes a predicate family only. Slot assignment is learned.
groups={
 'owner':'owned owns own',
 'give':'handed gave gives give hand passed donated offered presented',
 'lend':'lent lend loaned',
 'received':'received got',
 'move':'go goes went walk walked walks run ran travel travelled traveled return returned came moved move drive drove ride rode flew headed went rushed hurry hurried',
 'place':'put placed carried brought took',
 'arrive':'reached visited entered',
 'at':'was is were are stayed',
 'want':'needs need needed wanted wants want sought',
 'leave':'left forgot',
 'past':'given loaned handed',
}
verbs={w:k for k,g in groups.items() for w in g.split() if k!='past'}
verbs['given']='give'
verbs.pop('offered')
categories=['blank','other','pron','to','by','from','in','det','with','purpose']+list(groups)
labels=['skip','actor','item','to','goal']
def vector(w,verb,op):
    def category(i,t):
        if i==verb:return op
        if t=='to' and i>verb+1 and (op=='want' or 'to' in w[verb+1:i]):return 'purpose'
        if t in DET or t in {'my','his','her','their','our'}:return 'det'
        if t in ('by','from','to','with'):return t
        if t in ('at','in','on','into','inside','near'):return 'in'
        if t in PRON:return 'pron'
        return 'other'
    c=[categories.index(category(i,t)) for i,t in enumerate(w)]
    n=len(c)
    ix=np.arange(n)
    context=np.pad(np.array(c),4)[ix[:,None]+np.arange(9)]
    relation=np.eye(len(categories),dtype='f')[categories.index(op)]
    return np.column_stack([np.eye(len(categories),dtype='f')[context].reshape(n,-1),
        np.broadcast_to(relation,(n,len(relation))),ix==0,ix+1==n,ix==verb,ix<verb,ix>verb,
        np.clip(ix-verb,-5,5)/5,np.minimum(n-1-ix,4)/4]).astype('f')
@dataclass(frozen=True,slots=True)
class Proposal:
    site:int
    operation:str
    arguments:tuple
    goal:str
    confidence:float
    dependencies:tuple
    raw:str
    def record(self):
        return dict(site=self.site,op=self.operation,roles=dict(self.arguments),confidence=self.confidence,
            sources=list(self.dependencies),goal=self.goal)
def decode(w,idx,op):
    h=load('slots4.npz')
    x=vector(w,idx,op)
    score=np.tanh(x@h['a']+h['b'])@h['c']+h['d']
    p=np.exp(score-score.max(1,keepdims=True));p/=p.sum(1,keepdims=True)
    roles=p.argmax(1)
    slots={label:' '.join(t for i,t in enumerate(w) if roles[i]==k and t not in DET) for k,label in enumerate(labels) if k}
    return slots,float(p.max(1).min())
def predicate(w):
    for j,t in enumerate(w):
        if j==0 or t not in verbs:continue
        op=verbs[t]
        if op=='at' and j+1<len(w) and w[j+1] in groups['past'].split() and 'by' in w:return j+1,'past'
        return j,op
    return None,None
def propose(site,raw,antecedent=None,aliases=None):
    w=qwords(raw)
    if not 2<len(w)<=22 or denied(w) or set(w)&((MODAL-{'wanted','wants'})|{'and','or','but','although','unless','promised','before','after','earlier','if','when','apparently','who','that','which','because'}):return
    if any(c in raw for c in ['"','“','”',';','?']):return
    if w[0] in ('then','next','later','finally','afterwards'):w=w[1:]
    j,op=predicate(w)
    if aliases and len(w)>=4 and w[1] in aliases and w[1] not in verbs:
        j,op=1,aliases[w[1]]
    if op is None or j>4 or j>=len(w)-1:return
    if op=='at' and w[j+1] not in {'in','at','inside','on'}:return
    if op=='received' and 'from' not in w:return
    if op=='leave' and ('at' not in w and 'in' not in w):return
    if op=='past' and j<2:return
    if w[j]=='given' and op!='past':return
    if op in ('give','lend') and any(t in w[j+1:] for t in ['up','out','away','back','off']):return
    if op=='move' and 'to' not in w and 'into' not in w:return
    if op=='move' and w[j+1] not in ('to','into'):return
    if op in ('move','arrive','at') and w[j+1]=='to' and w[j+2:j+3] and w[j+2] in ('be','get','find','buy','see','help','take','eat','play','go'):return
    if op=='place' and not set(w[j+1:])&{'at','on','in','into','to'}:return
    if any(t in w[:j] for t in ('to','for','by','from','in','with','as','of','at','on','during','said','says','would','usually','sometimes','has','had','did','always','been','just','yesterday','earlier','tomorrow')):return
    if op=='past' and w[j-1] not in ('was','were','is'):return
    # Refuse to pick between multiple antecedents.
    deps=[site]
    if w[0] in ('he','she','they'):
        if not antecedent or j!=1:return
        name,ids=antecedent;w[0]=name;deps.extend(ids)
    if any(t in ('he','she','they','it','him','them','this','that') for t in w[1:]):return
    args,score=decode(w,j,op)
    if score<.56:return
    actor,item,to,goal=(args[k] for k in ('actor','item','to','goal'))
    if not actor or len(actor.split())>3:return
    if op!='past' and op!='received' and actor!=' '.join(t for t in w[:j] if t not in DET):return
    if op=='owner':operation,roles='observe',dict(subject=item,axis='owner',value=actor)
    elif op=='at':operation,roles='observe',dict(subject=actor,axis='location',value=to)
    elif op in ('arrive','move'):operation,roles='move',dict(actor=actor,to=to)
    elif op=='want':operation,roles='want',dict(actor=actor,item=item)
    elif op=='leave':operation,roles='place',dict(actor=actor,item=item,to=to)
    else:
        operation=('lend' if w[j]=='loaned' else 'give') if op in ('past','received') else op
        roles=dict(actor=actor,item=item,to=to)
    if not all(roles.values()) or any(len(s.split())>5 for s in roles.values()):return
    if operation in ('give','lend') and (actor==to or len(to.split())>3):return
    if goal and (operation!='move' or w.count('to')<2):return
    if goal:
        k=w.index('to',w.index('to')+1);goal=' '.join(w[k+1:])
    return Proposal(site,operation,tuple(roles.items()),goal,round(score,5),tuple(sorted(set(deps))),raw.rstrip('.!?').strip())
