# Adapted from user-supplied CEMM Unified Nucleus U5, alignment.py.
"""Admissible interval domains for extractive questions."""
from dataclasses import dataclass
from .prose import scan, stem, tag
import numpy as np

BE={'was','were','is','are','been','be'}
AUX=BE|{'did','does','do','has','had','have'}
PREP=set('in on at by near into from for under over along with before after during through because while when as until around beside to outside inside since'.split())
DET={'a','an','the'}
TIME=set('monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december morning evening night afternoon noon midnight summer winter autumn spring yesterday today tomorrow dawn dusk fall'.split())
DATES={'year','date','month','century','day','decade','time'}
COUNTS={'number','amount','age','population','percent','percentage','quantity','distance'}
IRREG=dict(woke='wake',woken='wake',broke='break',broken='break',fell='fall',met='meet',paid='pay',sent='send',led='lead',held='hold',lost='lose',read='read',built='build',chose='choose',chosen='choose',seen='see',rode='ride',wore='wear',worn='wear')
def key(s):
    return stem(IRREG.get(s,s))
def numbered(x):return tag(x) in (15,18)
def year(x):
    return len(x)>=3 and x[:3].isdigit() and (len(x) in (3,4) or x.endswith('s') or '-' in x)
def date(x):
    return x in TIME or year(x) or tag(x)==16 or (':' in x and x[0].isdigit()) or x in ('am','pm','bc','ad','bce','ce','yr','yrs')
def qwords(question):
    return [x.casefold().replace('’',"'") for _,_,x in scan(question)]
def temporal(q):
    for j,w in enumerate(q):
        if w=='when':
            if any(x in q[j+1:] for x in ('who','what','which','how','where')):return ''
            return 'when'
        if w in ('what','which'):
            return next((x for x in q[j+1:j+4] if x in DATES),'')
    return ''

@dataclass
class Domain:
    mask:object
    label:str
    reason:str
    anchors:tuple=()

def domain(ws,question,l,r,contact):
    """Reject demonstrably incompatible fillers without treating all unknowns as false."""
    q=qwords(question)
    s=[w.form for w in ws]
    t=temporal(q)
    m=len(l)
    clauses=np.array([w.clause for w in ws])
    n=len(ws)
    def count(x):
        z=np.r_[0,np.cumsum(x)]
        return z[r+1]-z[l]
    def flags(f):return np.array([f(x) for x in s],bool)
    anchors={key(x) for x in q if tag(x)>=13}
    aligned=flags(lambda x:key(x) in anchors)
    relevant=np.bincount(clauses,weights=aligned)[clauses[l]]>count(aligned)
    numeric=flags(lambda x:numbered(x) or x in {'half','quarter','third','few','several','many','most','dozen','hundreds','thousands','millions','billions','both','none'})
    times=flags(date)&np.array([x!='may' or ws[i].raw.istitle() for i,x in enumerate(s)])
    quant=(q[:2] in (['how','many'],['how','much'],['how','old']) or
           bool(q) and q[0] in ('which','what') and bool(set(q[1:3])&COUNTS))
    stamp=tuple(sorted(anchors))
    if t:
        plausible=times|flags(lambda x:x in ('later','early','late','mid','last','next','first','second','third','fourth','the','of','and','between','to','from','around','about','before','after','in','at','on','roughly','almost','past','beginning','start','middle','end','around','about','until','circa','since','ago','approximately','mid','from'))
        mask=(count(times)>0)&(count(~(plausible|numeric))==0)
        if t=='year' and any(map(year,s)):mask=(r==l)&flags(year)[l]
        # Relative and event-based answers have no mandatory calendar unit.
        if t in ('time','period'):return Domain(np.ones(m,bool),'','open time description',stamp)
        if t=='century':mask|=flags(lambda x:x[0].isdigit() and x.endswith(('st','nd','rd','th')))[l] & (l==r)
        if t=='when' and not (mask&relevant).any():return Domain(np.ones(m,bool),'','open time description',stamp)
        if mask.any() or t in ('date','year','month','century','decade'):
            if (mask&relevant).any():mask&=relevant
            return Domain(mask,'time','temporal argument required',stamp)
    if quant and numeric.any() and q[:2]!=['how','much']:
        # Units may follow a quantity. A standalone year is not a count of people.
        mask=(count(numeric)>0)&(numeric[l]|numeric[np.minimum(l+1,n-1)])&(r-l<=6)
        if q[:2]==['how','many'] and len(q)>2:
            unit=key(q[2])
            exact=flags(lambda x:key(x)==unit)
            local=exact[np.minimum(r+1,n-1)]&numeric[r]
            if (mask&local&relevant).any() and tag(q[2])>=13:mask&=local
        return Domain(mask,'quantity','quantity and requested unit',stamp)
    if q and q[0] in ('who','whom','whose'):
        # Block a bare date, a pure number or a place-only adjunct. Require an
        # argument outside the question where the text provides one.
        mask=(count(~(times|numeric))>0)&~flags(lambda x:x in PREP|AUX)[l]
        mask&=~(flags(lambda x:x in ('at','into','during','in','near'))[np.maximum(0,l-1)] & ~np.array([w.raw.istitle() for w in ws])[l])
        novel=count(~(aligned|flags(lambda x:x in DET|AUX)))>0
        if (mask&novel).any():mask&=novel
        return Domain(mask,'participant','exclude pure dates, counts and place adjuncts',stamp)
    if q and q[0]=='where':
        return Domain(count(~(times|numeric))>0,'location','exclude bare dates and quantities',stamp)
    return Domain(np.ones(m,bool),'','open role',stamp)
