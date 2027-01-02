"""Bind source-local role spans before a request supplies an open port.

A repeated piece is a proposal about an argument's extent. It is not a
global alias. The evidence remains a pair of original observations.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import chain

from . import induction
from .algebra import Force


@dataclass(frozen=True, slots=True)
class Link:
    value: str
    edges: tuple
    offsets: tuple
    width: int

    @property
    def ports(self):
        return tuple(e.address.span(e.value[i][1],e.value[i+self.width-1][2])
                     for e,i in zip(self.edges,self.offsets))


@dataclass(frozen=True, slots=True)
class Binding(induction.Relation):
    spans: tuple
    dependencies: tuple
    implicit: bool = False

    @property
    def ports(self):
        return self.spans

    @property
    def witnesses(self):
        return tuple(dict.fromkeys((self.witness,*self.dependencies)))


def _scope(e):
    a,f = e.address,e.frame
    return a.document,a.revision,a.scope,f.world,f.branch,f.scope,f.force


def _unit(e):
    return _scope(e),e.address.path[:-1]


def _words(e):
    return tuple(w.casefold() for w,_,_ in e.value)


class Index:
    """Incremental maximal matches with explicit anchors on either side."""
    def __init__(self, budget):
        self.budget = budget
        self.links = []
        self.positions = defaultdict(list)
        self.ports = defaultdict(lambda:defaultdict(dict))
        self.incomplete = set()

    def add(self, edge):
        if edge.frame.force != Force() or edge.frame.branch != 'actual':
            return
        words = _words(edge)
        scope = _scope(edge)
        counts = Counter(words)
        for i,word in enumerate(words):
            if counts[word]!=1:
                continue
            previous = self.positions[scope,word]
            if len(previous)>self.budget:
                self.incomplete.add(edge)
            for other,old,j in (previous[-self.budget:] if self.budget else ()):
                if (other.address.end>edge.address.start or
                        (i and j and words[i-1]==old[j-1])):
                    continue
                k = 1
                while i+k<len(words) and j+k<len(old) and words[i+k]==old[j+k]:
                    k += 1
                # A copied window, or a window wholly contained in another,
                # shows no independently varying predicate environment.
                if words==old or k>=min(len(words),len(old)) and not (
                        'cut' in edge.path and k==len(words) or
                        'cut' in other.path and k==len(old)):
                    continue
                value = ' '.join(t[0] for t in other.value[j:j+k])
                link = Link(value,(other,edge),(j,i),k)
                self.links.append(link)
                for origin,start,partner in ((other,j,edge),(edge,i,other)):
                    self.ports[origin,0,start+k][start,start+k][partner] = None
                    self.ports[origin,1,start][start,start+k][partner] = None
            previous.append((edge,words,i))

    def at(self, edge, port, seam):
        return self.ports.get((edge,port,seam),{})

    def narrow(self, row, port):
        """Reopen a graph endpoint without reinterpreting its event."""
        edge = row.witness
        spans = self.at(edge,port,row.cut[port])
        if len(spans)!=1 or edge in self.incomplete:
            return
        ((start,end),proof), = spans.items()
        if end-start == len(row.arguments[port].split()):
            return
        other = row.cut[1],len(edge.value)
        spans = ((0,row.cut[0]),(start,end)) if port else ((start,end),other)
        return _binding(edge,row.cue,spans,tuple(proof))


def _binding(edge, cue, intervals, support):
    words = edge.value
    args = tuple(' '.join(w for w,_,_ in words[a:b]) for a,b in intervals)
    spans = tuple(edge.address.span(words[a][1],words[b-1][2]) for a,b in intervals)
    return Binding(cue,args,tuple(v.casefold() for v in args),
                   (intervals[0][1],intervals[1][0]),edge,spans,support)


@dataclass(frozen=True, slots=True)
class Chart:
    links: tuple
    implicit: tuple
    incomplete: tuple


def _constructions(edges, budget):
    """Anti-unify adjacent observations at the same structural boundary.

    Repeated role equality licenses an omitted-port hypothesis. Other
    argument positions, orientation and the complete residual must agree.
    """
    pairs = []
    inventory = defaultdict(lambda:defaultdict(dict))
    for left,right in zip(edges,edges[1:]):
        if _unit(left)!=_unit(right) or left.address.end>right.address.start:
            continue
        if int(right.address.path[-1]) != int(left.address.path[-1])+1:
            continue
        rows = tuple(induction.partitions(left,budget))
        pairs.append((rows,right))
        for r in induction.partitions(right,budget):
            for port,term in enumerate(r.pair):
                inventory[r.cue,port][term][r.witness] = r

    templates = defaultdict(dict)
    for rows,edge in pairs:
        targets = defaultdict(list)
        for b in induction.partitions(edge,budget):
            for j,value in enumerate(b.pair):
                targets[value].append((b,j))
        for a in rows:
            for i,key in enumerate(a.pair):
                for b,j in targets[key]:
                    if a.pair[1-i]!=b.pair[1-j]:
                        signature = a.cue,i,b.cue,j
                        templates[signature].setdefault((a.pair,b.pair),(a,b))
    for (source,i,target,j),examples in templates.items():
        observed = list(examples.values())
        if not all(induction.contrasts([p[k] for p in observed]) for k in (0,1)):
            continue
        for rows,edge in pairs:
            tokens = _words(edge)
            size = len(target)
            if len(tokens)<=size or (tokens[-size:] if j else tokens[:size])!=target:
                continue
            start,end = (0,len(tokens)-size) if j else (size,len(tokens))
            value = ' '.join(w for w,_,_ in edge.value[start:end])
            other = edge.address.span(edge.value[start][1],edge.value[end-1][2])
            for a in rows:
                if a.cue!=source:
                    continue
                if a.pair[i] in inventory[target,j]:
                    continue
                proof = tuple(e.witness for pair in observed for e in pair)
                if edge in proof or a.witness in proof:
                    continue
                args = (value,a.arguments[i]) if j else (a.arguments[i],value)
                spans = (other,a.ports[i]) if j else (a.ports[i],other)
                yield Binding(target,args,tuple(x.casefold() for x in args),
                              (0,size) if not j else (end,len(tokens)),edge,spans,
                              (a.witness,*proof),True)


def _interrupted(edges,index,budget):
    """Reopen a detached operand across sibling fragments of one unit.

    An external mention supplies an identity alternative. The attachment
    itself stays conditional. No positional winner is chosen.
    """
    grouped = defaultdict(list)
    for edge in edges:
        grouped[_unit(edge)].append(edge)
    for group in grouped.values():
        if len(group)<2:
            continue
        for n,edge in enumerate(group):
            words = _words(edge)
            if len(words)<2:
                continue
            for port in (0,1):
                if edge.path[port+1]!='cut':
                    continue
                for source in (group[n+1:] if port else group[:n]):
                    # An interrupted constituent must touch the open end
                    # of its own window. Do not fill an interior gap with
                    # an arbitrary shared word from a different event.
                    for seam in (0,len(source.value)):
                        for (a,b),support in index.at(source,int(seam==0),seam).items():
                            proof = tuple(e for e in support if _unit(e)!=_unit(edge))
                            if not proof:
                                continue
                            key = ' '.join(w for w,_,_ in source.value[a:b])
                            ref = source.address.span(source.value[a][1],source.value[b-1][2])
                            for size in range(1,min(len(words),budget+1)):
                                cue = words[-size:] if port else words[:size]
                                l,h = (0,len(words)-size) if port else (size,len(words))
                                other = edge.address.span(edge.value[l][1],edge.value[h-1][2])
                                value = ' '.join(w for w,_,_ in edge.value[l:h])
                                args = (value,key) if port else (key,value)
                                spans = (other,ref) if port else (ref,other)
                                yield Binding(cue,args,tuple(v.casefold() for v in args),
                                              (h,len(words)) if port else (0,l),
                                              edge,spans,(source,*proof),True)


def _active(s,exp):
    sources = [*s.views['attestations'],*s.views['fragments'],
               *exp.attestations,*exp.fragments]
    return sorted(sources,key=lambda e:(e.address.document,e.address.start))


def chart(s,exp):
    index = Index(s.budget)
    edges = _active(s,exp)
    for edge in edges:
        index.add(edge)
    return Chart(tuple(index.links),(*_constructions(edges,s.budget),
                                      *_interrupted(edges,index,s.budget)),
                 tuple(sorted((e.address for e in index.incomplete),key=repr)))


def _projections(index, edge, fixed, port):
    # Unify a connected, ordered request fragment with all observed
    # argument boundaries. No unaccounted request words disappear.
    tokens = _words(edge)
    for start in range(len(tokens)-len(fixed)+1):
        end = start+len(fixed)
        if tokens[start:end]!=fixed:
            continue
        seam = end if port else start
        cue = fixed[-1:] if port else fixed[:1]
        for interval,proof in index.at(edge,port,seam).items():
            spans = ((start,end-1),interval) if port else (interval,(start+1,end))
            yield _binding(edge,cue,spans,tuple(proof))


def extend(s, exp, tokens, inline, readings):
    """Merge linked arguments at the existing correspondence boundary."""
    if len(tokens)<3 or not s.budget:
        return readings
    pool = exp.attestations if inline else s.views['attestations']
    if not pool:
        return readings
    query = tuple(t.casefold() for t in tokens)
    words = [_words(e) for e in pool]
    # Preserve bound arguments. An earlier identified participant is
    # not an open role merely because it sits next to a known predicate.
    terms = {term for row in exp.relations for term in row.pair} if inline else {
        term for e in pool for row in induction.partitions(e,s.budget) for term in row.pair}
    direct = any(query[p:p+len(query)-1]==row[i:i+len(query)-1]
                 for row in words for p in (0,1) for i in range(len(row)-len(query)+2))
    short = exp.fragments if inline else s.views['fragments']
    implicit = any('cut' in e.path and any(
        w.casefold() in (query[1],query[-2]) for w,_,_ in (e.value[0],e.value[-1]))
        for e in (*pool,*short))
    if not direct and not implicit:
        return readings
    index = Index(s.budget)
    edges = _active(s,exp)
    for edge in edges:
        index.add(edge)
    additions = defaultdict(dict)
    for port in (0,1):
        fixed = query[:-1] if port else query[1:]
        if not direct or query[-1 if port else 0] in terms:
            continue
        for edge in pool:
            for row in _projections(index,edge,fixed,port):
                if row.pair[port] in fixed:
                    continue
                gaps = (('budget',),) if edge in index.incomplete else ()
                if edge.path[port+1]=='cut':
                    gaps += (('boundary',),)
                op = induction.Proposal(row,port,row.witnesses,gaps)
                additions[row.cue,row.pair[1-port],port][op] = None
    if implicit:
        for row in chain(_constructions(edges,s.budget),_interrupted(edges,index,s.budget)):
            if row.witness not in pool and row.witness not in short:
                continue
            for port in (0,1):
                if query[-1 if port else 0] in terms:
                    continue
                fixed = tuple(row.pair[1-port].split())
                if (query[:-1]==fixed+row.cue if port else query[1:]==row.cue+fixed):
                    op = induction.Proposal(row,port,row.witnesses,(('implicit',),))
                    additions[row.cue,row.pair[1-port],port][op] = None
    if not additions:
        return readings
    full = [r for r in readings if any(not o.missing for o in r.options)]
    if full:
        return readings
    # Alternative seam positions in the same fully matched request do
    # not denote separate events. Keep the cuts on their own proposals.
    result = []
    for port in (0,1):
        keys = [k for k in additions if k[2]==port]
        if keys:
            key = min(keys,key=lambda k:len(k[0]))
            options = tuple(o for k in keys for o in additions[k])
            result.append(induction.Interpretation(*key,options))
    return tuple(result)


def links(edges,budget):
    index = Index(budget)
    for edge in edges:
        index.add(edge)
    return index.links
