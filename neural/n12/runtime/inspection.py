"""Review the evidence actually named by a proposed answer. No commitment to world state."""
import re
from alignment import qwords,NEG,MODAL,PRON,BE,DET,key,denied
from neuro_infer import content
from signals import encode
from exchange import confidence

def typed_gap(task,events):
    # Demand a missing event when the surviving evidence really is a type assertion.
    if not task or task[0] not in ('actor','item'):return False
    goal=task[1]
    for e in events:
        w=qwords(e['raw'])
        for j,t in enumerate(w):
            if t in BE and j>0:
                after=w[j+1:]
                if after[:1] and after[0] in DET:after=after[1:]
                if tuple(map(key,after[:len(goal)]))==goal:return True
    return False

def risk(text,q):
    terms=qwords(text)
    if denied(terms) and not denied(q):return 'negative evidence'
    if set(terms)&{'if','unless','might','maybe','allegedly','supposedly','perhaps','would','could'}:
        return 'conditional evidence'
    return ''

def review(d,native,p,events,site,base,question,missing,choices,margin,prob):
    w=qwords(question)
    i,j,_=p.spans[0]
    mode=d.get('validation',{}).get('mode')
    info={'confidence':round(confidence(p,d,native.a if native.status=='guess' else '',base),5)}
    def decision(reason):
        info['decision']=reason
        return info
    if missing:return decision('missing premise')
    if mode=='constrained' or d.get('operation'):return decision('structured')
    if d.get('state') in ('contradicted','disputed','pending','scoped') or d.get('disputes'):
        return decision('protected')
    if d.get('reference_groups') or d.get('references') or d.get('alternatives'):
        return decision('reference')
    if any(n.get('role')=='dependency' for n in d.get('hypotheses',[])):
        return decision('dependency')
    if mode=='withheld' and d.get('validation',{}).get('reason')=='no shared content':return decision('no anchor')
    if not choices and (not w or not set(w)&{'what','which','who','whom','whose','how','where','why','when'}):
        return decision('no question')
    by={e['id']:e for e in events}
    focus=by[site(i)]['raw']
    blocked=risk(focus,w)
    if blocked:return decision(blocked)
    qterms=set(content(question))
    if not qterms & set(content(p.text)):return decision('no anchor')
    local=(qterms & set(content(focus)))-set(content(p.text[p.ms[i].start():p.ms[j].end()]))
    info['local_terms']=len(local)
    if choices:
        if prob<.36 or margin<.045:return decision('close options')
        if not local and prob<.53:return decision('weak support')
        return decision('option')
    if site(i)!=site(j):
        left=by[site(i)];right=by[site(j)]
        if not (right['meta']['start']==left['meta']['start']+len(left['raw'])
            and re.search(r'\b[A-Z][a-z]{0,2}\.$',left['raw'].rstrip())
            and right['raw'].lstrip()[:1].isupper() and not risk(right['raw'],w)):
            return decision('boundary')
    if not local and mode=='withheld' and info['confidence']<.70:return decision('weak support')
    if mode=='withheld' and not local and len(events)<3:return decision('no anchor')
    if info['confidence']<.34:return decision('weak proposal')
    return decision('span')
