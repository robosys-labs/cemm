"""Explicit, reversible interpretation lessons. Never import participants across documents."""
import json,hashlib,os,tempfile
from pathlib import Path
from dependency5 import lemma
from role_feedback import evidence
from reading import live

def digest(item):return hashlib.sha256(json.dumps(item,sort_keys=True).encode()).hexdigest()
class Lessons:
    def __init__(self):
        self.items={};self.revoked=set()
    def review(self,m,observed,requested,*,domain,scope='local',at=0):
        from grounded5 import Chart,val
        v=m.view(at);docs=live(v,scope)
        if len(docs)!=1 or not domain or not all(t.isalpha() for t in (observed,requested)):raise ValueError('One reviewed document and two predicates required')
        ev=next(iter(docs.values()))
        if len({e['source'] for e in ev})!=1:raise ValueError('Mixed sources')
        c=Chart([(e['id'],e['raw']) for e in ev])
        first,second=lemma(observed.casefold()),lemma(requested.casefold())
        if first==second:raise ValueError('Equivalent surface forms')
        keys=[]
        for pred in (first,second):
            rows=[z for z in c.facts if z.literal.atom.operator=='op:event' and val(z.literal,'predicate')==pred]
            if len(rows)!=1 or not rows[0].positive:raise ValueError('No unique positive event')
            z=rows[0];args=dict(z.literal.atom.args);args.pop('role:predicate')
            if set(args)!={'role:actor','role:patient'}:raise ValueError('Two aligned roles required')
            keys.append((z.site,args))
        sites=[k for k,a in keys]
        if len(set(sites))!=2 or keys[0][1]!=keys[1][1] or not evidence(v,sites):raise ValueError('Different participants or inactive support')
        # Human review authorizes a directional interpretation, never an asserted equivalence.
        item=dict(domain=domain,scope=scope,seen=first,query=second,origin=digest([c.clauses[x].raw for x in sites]))
        tag=digest(item)
        if tag in self.revoked:raise ValueError('Revoked')
        self.items[tag]=item;return tag
    def aliases(self,domain,scope):
        rows={}
        for tag,z in self.items.items():
            if (z['domain'],z['scope'])==(domain,scope):
                rows.setdefault(z['query'],{}).setdefault(z['seen'],[]).append(tag)
        return {k:next(iter(v.items())) for k,v in rows.items() if len(v)==1}
    def revoke(self,tag):
        self.items.pop(tag);self.revoked.add(tag)
    def save(self,path):
        with tempfile.NamedTemporaryFile(mode='w',delete=False,dir=Path(path).parent) as f:
            json.dump(dict(version=1,items=self.items,revoked=sorted(self.revoked)),f)
        os.replace(f.name,path)
    @classmethod
    def load(cls,path):
        d=json.loads(Path(path).read_bytes());obj=cls()
        if d.get('version')!=1:raise ValueError('Invalid lesson version')
        obj.revoked=set(d['revoked'])
        for k,z in d['items'].items():
            if digest(z)!=k or k in obj.revoked:raise ValueError('Changed or revoked lesson')
            obj.items[k]=z
        return obj
