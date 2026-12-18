"""Index positive, located proposals. A shared surface is only a potential link."""
from collections import defaultdict
from itertools import groupby
from functools import lru_cache
import numpy as np
from alignment import MODAL, denied, qwords, key
from prose import words,tag
from composition import Port

def asserted(s,raw):
    return not (set(s)&(MODAL|{'or','no','perhaps','supposedly','reportedly','must'}) or denied(s)
                or any(c in raw for c in '"“”‘') or raw.lstrip().startswith("'")
                or raw.rstrip().endswith('?'))

@lru_cache(4096)
def surface_index(raw):
    # Store relative ranges only. Never reuse a claim, speaker, ID or a choice across cuts.
    from prose import scan
    parts=list(scan(raw))
    forms=[w.casefold().replace('’',"'") for a,b,w in parts]
    safe=asserted(forms,raw)
    ranges=[]
    for j,(a,b,w) in enumerate(parts):
        if not w[0].isupper() or tag(forms[j])<18 or len(w)<2:continue
        for i in range(j,min(j+5,len(parts))):
            if i>j and (not parts[i][2][0].isupper() or raw[parts[i-1][1]:parts[i][0]].strip()):break
            if i==j and tag(forms[j])==18:continue
            ranges.append((j,i,tuple(f.removesuffix("'s") for f in forms[j:i+1])))
    return tuple(ranges),safe

class Context:
    """Occurrence addresses are allocated in the current live document only."""
    def __init__(self,events,ws=None):
        self.words=words(events) if ws is None else ws
        self.by_site={i:list(g) for i,g in groupby(self.words,key=lambda w:w.site)}
        self.terms={}
        self.names=defaultdict(list)
        self.blocks=defaultdict(list)
        self.block={}
        self.safe=set()
        self.incomplete=False
        previous=None
        k=0
        for e in events:
            site,raw=e['id'],e['raw']
            a=e['meta']['start']
            if previous and (previous[1] or (previous[0]<a and previous[2]+1==site)):k+=1
            previous=(a+len(raw),raw.endswith('\n'),site)
            row=self.by_site.get(site,[])
            if not row:continue
            self.blocks[k].append(site)
            self.block[site]=k
            self.terms[site]={key(w.form) for w in row if tag(w.form)>=15}
            ranges,safe=surface_index(raw)
            if not safe:continue
            self.safe.add(site)
            for i,j,name in ranges:
                p=Port(('name',' '.join(name)),' '.join(w.raw for w in row[i:j+1]),row[i].i,row[j].i,site)
                self.names[name].append(p)
    def links(self,question,limit=2048):
        """Use a common mention plus extra question evidence at the other end."""
        q={key(f) for f in qwords(question) if tag(f)>=15}
        found=defaultdict(dict)
        done=0
        for name,mentions in self.names.items():
            if len(mentions)<2:continue
            shared={key(v) for v in name}
            for p in mentions:
                for t in mentions:
                    if done>=limit:
                        self.incomplete=True
                        break
                    done+=1
                    if t.site==p.site:continue
                    extra=(self.terms[t.site]&q)-self.terms[p.site]
                    if not extra:continue
                    remote=self.block[p.site]!=self.block[t.site]
                    weight=(len(extra)+.5*len(name)+int(remote))/(1+len(q&shared))
                    item=found[p.site].get(t.site)
                    if item and item['strength']>=weight:continue
                    def address(port):
                        return (port.site,self.words[port.l].start,self.words[port.r].end)
                    found[p.site][t.site]=dict(via=p.label,state='unresolved',support=(p.site,t.site),
                        spans=(address(p),address(t)),extra=sorted(extra),strength=weight,remote=remote)
                if done>=limit:break
            if done>=limit:break
        return {s:sorted(v.values(),key=lambda x:-x['strength']) for s,v in found.items()}

    def features(self,q,l,r,x,values):
        idx=np.argsort(-values,kind='stable')[:80]
        paths=self.links(q)
        qs=qwords(q)
        terms={key(w) for w in qs if tag(w)>=15}
        qnames={key(w) for w in qs if tag(w)>=18}
        blockterms={k:set.union(*(self.terms[i] for i in seq)) for k,seq in self.blocks.items()}
        rows=[]
        for rank,i in enumerate(idx):
            a,b=l[i],r[i]
            span=self.words[a:b+1]
            first=span[0]
            s=first.site
            k=self.block[s]
            group=self.blocks[k]
            par=blockterms[k]
            others=set.union(set(),*(t for j,t in blockterms.items() if j!=k))
            target={key(w.form) for w in span}
            names=tuple(w.form.removesuffix("'s") for w in span)
            ps=paths.get(s,[])
            best=ps[0] if ps else {}
            other=best.get('support',[s,s])[1]
            common=par&others
            rows.append([values[i],values[i]-values[idx[0]],rank,len(group),group.index(s),
                         a-self.by_site[group[0]][0].i,len(self.by_site[s]),len(self.terms[s]&terms),
                         len(par&terms),len(others&terms),len(terms-par),len(terms-others),
                         len(qnames&par),len(qnames&others),len(target&common),len(target&terms),
                         len(self.names.get(names,())),len(target&others),len(terms),len(qs),
                         sum(w.raw[0].isupper() for w in span),s in self.safe,
                         len(ps),best.get('strength',0),best.get('remote',False),
                         len(best.get('extra',())),len(self.terms[other]&terms),
                         len(self.terms[other]&target),len(self.terms[other]&self.terms[s]),
                         len(best.get('via','').split())])
        return idx,np.column_stack((x[idx],rows)),paths

    def refine(self,q,l,r,x,values,recall=None):
        from nucleus.decoder import logits
        if len(self.blocks)<2 or len(values)<2:return values,{}
        idx,features,paths=self.features(q,l,r,x,values)
        if recall is None:
            scores=logits(features,'bridge')
        else:
            extra=[recall.participant_features(l[i],r[i]) for i in idx]
            scores=logits(np.column_stack((features,extra)),'context10')
        revised=values.copy()
        revised[idx]=.28*values[idx]+.72*(scores-scores.max()+values[idx[0]])
        return revised,paths

