"""Additional observations for the existing Context selector, never role admission."""
from collections import defaultdict
from alignment import key,marked,PREP,BE
from prose import tag
from identities import signature
from observations import scoped

class ParticipantFeatures:
    def __init__(self,recall):
        self.recall=recall
        self.graph=recall.session.view.reading_graph
        c=recall.ctx
        self.by_token={}
        self.relations=defaultdict(list)
        self.site_mentions=defaultdict(list)
        self.other=defaultdict(list)
        self.order=defaultdict(list)
        self.ordered=[]
        self.blocks=defaultdict(set)
        self.keys=[key(t.form) for t in c.words]
        self.goals=set()
        self.qset=set()
        self.q=recall.query
        self.terms=[]
        for i,t in enumerate(self.q):
            if tag(t)>=15:
                self.order[key(t)].append(i)
                self.qset.add(key(t))
                self.terms.append(key(t))
        for j,t in enumerate(self.q):
            if t in ('which','what','whose'):
                for w in self.q[j+1:j+5]:
                    if w in BE or marked(w) or w in PREP:break
                    if tag(w)>=15:self.goals.add(key(w))
        self.pairs=set(zip(self.terms,self.terms[1:]))
        self.touched={}
        for site,ws in c.by_site.items():
            self.blocks[c.block[site]].update(c.terms[site])
            self.touched[site]=[(t.i,self.keys[t.i]) for t in ws if self.keys[t.i] in self.qset]
        for m in self.graph.mentions.values():
            if m.site not in c.by_site:continue
            self.site_mentions[m.site].append(m)
            for j in range(m.l,m.r+1):self.by_token[j]=m
            if m.site not in recall.valid:continue
            for n in self.graph.by_name[m.owner,signature(m.label)]:
                if n.site not in recall.valid or n.site==m.site or n.site not in c.block:continue
                if not self.graph.examine(recall.session):break
                self.other[m.ref].append(n)
        for rel,x,y,ids in recall.session.index[recall.source]:
            for role,p in enumerate((x,y)):
                m=self.graph.mentions.get((p.site,p.l,p.r))
                if m and m.site in recall.valid:
                    self.relations[m.ref].append((role,rel[0],set(map(key,(y if role==0 else x).label.split())),ids))

    def features(self,a,b):
        a,b=int(a),int(b)
        recall=self.recall
        c=recall.ctx
        ws=c.words
        g=self.graph
        g.inspected+=1
        site=ws[a].site
        first=self.by_token.get(a)
        last=self.by_token.get(b)
        full=g.mentions.get((site,a,b))
        if full:g.uses.add(full.ref)
        same=self.other[full.ref] if full else []
        if same:g.matches+=1
        remote=[p for p in same if c.block[p.site]!=c.block[site]]
        q=self.qset
        local=self.blocks[c.block[site]]
        other=set().union(*(u for k,u in self.blocks.items() if k!=c.block[site]))
        terms=c.terms[site]
        target=set(self.keys[a:b+1])
        left,right=c.by_site[site][0].i,c.by_site[site][-1].i
        before=self.keys[max(left,a-8):a]
        after=self.keys[b+1:min(right+1,b+9)]
        around=set(before+after)
        near=[t for t in before+after if t in q]
        pairs=set(zip(near,near[1:]))
        contiguous=set(zip(before,before[1:]))|set(zip(after,after[1:]))
        neighbours=self.site_mentions[site]
        joined=[p for m in neighbours for p in self.other[m.ref] if c.block[p.site]!=c.block[site]]
        def matched(rows):
            return max((len((q-terms)&c.terms[p.site]) for p in rows),default=0)
        roles=self.relations[full.ref] if full else []
        linked=[r for p in same for r in self.relations[p.ref]]
        hit=self.touched[site]
        relative=[j for t in (q&terms)-target for j in self.order[t]]
        firstq=min(relative,default=-1)
        lastq=max(relative,default=-1)
        gap=min((min(abs(a-i),abs(b-i)) for i,t in hit if t not in target),default=200)
        opening={key(t) for t in self.terms[:2]}
        closing={key(t) for t in self.terms[-2:]}
        firstsite=c.blocks[c.block[site]][0]
        origin=self.site_mentions[firstsite]
        topic=origin[0] if origin else None
        primary=set(self.keys[topic.l:topic.r+1]) if topic else set()
        return [bool(full),bool(first and first.l==a),bool(last and last.r==b),
                bool(first and last and first.ref==last.ref),len(same),len(remote),
                len(joined),matched(joined),matched(same),matched(remote),
                len(roles),len(linked),sum(x[0]==0 for x in roles),sum(x[1]=='kind' for x in linked),
                max((len(x[2]&q) for x in roles),default=0),max((len(x[2]&self.goals) for x in linked+roles),default=0),
                len(self.goals&other),len(self.goals&local),len(self.goals&around),len(q&around),
                len((q-other)&around),len((q-local)&other),len(q-local-other),len(target-q),
                len(q&set(before)),len(q&set(after)),len(pairs&self.pairs),len(contiguous&self.pairs),
                firstq,lastq,lastq-firstq,gap,len(q&primary),len(target&primary),target==primary,
                len(around&opening),len(around&closing),len(terms&opening),len(terms&closing),
                len(opening&local),len(closing&local),len(opening&other),len(closing&other),
                len(q&terms-other),len(q&other-local),len(terms&other-target),len(terms&local-other),
                len(c.blocks[c.block[site]]),len(neighbours),
                int(any(t in self.goals for t in target)),len(self.goals),len(target&other-local),
                int(any(w.raw[0].isupper() and key(w.form) in q for w in ws[a:b+1]))]

