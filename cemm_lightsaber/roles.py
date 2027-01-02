"""Bind source-local role spans before a request supplies an open port.

A repeated piece is a proposal about an argument's extent. It is not a
global alias. The evidence remains a pair of original observations.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import chain
from difflib import SequenceMatcher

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
    # A lifted attachment carries its complete competing distribution. A
    # detached surface proposal without an observation has no such weights.
    assignment: tuple = ()
    slot: int = -1
    open_roles: tuple = ()
    source_cut: tuple = ()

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
    alignments: tuple = ()
    reports: tuple = ()


def equations(rows):
    """Lift a witnessed pair to a provisional role permutation.

    The shared arguments are local to a single document. A new episode
    can instantiate the permutation without inheriting those identities.
    """
    seen = defaultdict(list)
    result = defaultdict(list)
    for b in rows:
        if b.pair[0]==b.pair[1]:
            continue
        scope = _scope(b.witness)
        for flip in (False,True):
            for a in seen.get((scope,b.pair[::-1] if flip else b.pair),()):
                if a.cue==b.cue or a.address.end>b.address.start:
                    continue
                for x,y in ((a,b),(b,a)):
                    result[x.cue].append((y.cue,flip,a.witness,b.witness))
        seen[scope,b.pair].append(b)
    return result


def _alignments(s,exp):
    rows = exp.relations
    if not rows:
        return
    local = equations(rows)
    stored = s.views['role_equations']
    for row in rows:
        for cue,flip,left,right in chain(local.get(row.cue,()),stored.get(row.cue,())):
            if row.address.document==right.owner and right.address.end>row.address.start:
                continue
            ports = row.ports[::-1] if flip else row.ports
            args = row.arguments[::-1] if flip else row.arguments
            pair = row.pair[::-1] if flip else row.pair
            lifted = Binding(cue,args,pair,row.cut,row.witness,ports,(left,right))
            for port in (0,1):
                yield induction.Proposal(lifted,port,lifted.witnesses,(('equivalence',),))


def _siblings(edges):
    for left,right in zip(edges,edges[1:]):
        if (_unit(left)==_unit(right) and left.address.end<=right.address.start
                and int(right.address.path[-1])==int(left.address.path[-1])+1):
            yield left,right


def observations(edges,budget,known=None):
    """Observe equality, not identity. One row per pair and structural cut.

    Index only the two witnessed cues and port directions. A disjoint
    alignment of the same cues is evidence for the independent alternative.
    Neither the eventual probe nor any proposed missing value is an input.
    """
    pairs = []
    anchors = defaultdict(set)
    for key,examples in (known or {}).items():
        anchors[key].update(e[0] for e in examples)
    for left,right in _siblings(edges):
        if min(len(left.value),len(right.value))<3:
            continue
        source = induction.group(induction.partitions(left,budget))
        target = induction.group(induction.partitions(right,budget))
        pairs.append((left,right,source,target))
        shared = defaultdict(set)
        for cue,rows in source.items():
            for a in rows:
                for v in a.pair:
                    shared[v].add(cue)
        for cue,rows in target.items():
            for b in rows:
                for j,v in enumerate(b.pair):
                    if v in shared:
                        anchors[cue,j].update(shared[v])
    index = defaultdict(list)
    for left,right,source,target in pairs:
        for cue,rows in target.items():
            for j in (0,1):
                for key in sorted(anchors.get((cue,j),set()).intersection(source)):
                    choices = set()
                    for a in source[key]:
                        for b in rows:
                            if a.pair==b.pair or a.pair==b.pair[::-1]:
                                continue
                            ports = {i for i,v in enumerate(a.pair) if v==b.pair[j]}
                            choices.update(ports or {2})
                    if choices:
                        index[cue,j].append((key,left,right,tuple(sorted(choices))))
    return index


def _constructions(edges, budget, *, evidence=None, family=None, noise=.1):
    """Instantiate one observed equality on new operands before a request.

    The other source port and an independent event remain in the domain.
    If the first cue is unfamiliar, abstract it and keep that gap visible.
    """
    from . import learning
    if evidence is None:
        evidence = observations(edges,budget)
    if not evidence:
        return
    for left,edge in _siblings(edges):
        tokens = _words(edge)
        rows = tuple(induction.partitions(left,budget))
        if not rows:
            continue
        for j in (0,1):
            for size in range(1,min(len(tokens),budget+1)):
                target = tokens[-size:] if j else tokens[:size]
                candidates = evidence.get((target,j))
                if not candidates:
                    continue
                earlier = [(key,x,y,choices) for key,x,y,choices in candidates
                           if (x.address.document!=left.address.document
                               or y.address.end<=left.address.start)]
                if not earlier:
                    continue
                exact = {key for key,*_ in earlier}.intersection(r.cue for r in rows)
                start,end = (0,len(tokens)-size) if j else (size,len(tokens))
                value = ' '.join(w for w,_,_ in edge.value[start:end])
                other = edge.address.span(edge.value[start][1],edge.value[end-1][2])
                for a in rows:
                    if exact and a.cue not in exact:
                        continue
                    examples = [e for e in earlier if not exact or e[0]==a.cue]
                    if not any(i<2 for *_,indices in examples for i in indices):
                        continue
                    distribution,proof = learning.role_distribution(examples,family,noise)
                    gaps = () if exact else (('predicate',),)
                    if any((len(e.value)-1)*(len(e.value)-2)//2>budget
                           for e in (left,*proof)):
                        distribution = ()
                        gaps += (('budget',),)
                    elif not distribution:
                        gaps += (('conflict',),)
                    for i in range(2):
                        args = (value,a.arguments[i]) if j else (a.arguments[i],value)
                        spans = (other,a.ports[i]) if j else (a.ports[i],other)
                        yield Binding(target,args,tuple(x.casefold() for x in args),
                                      (0,size) if not j else (end,len(tokens)),edge,spans,
                                      (left,*proof),True,distribution,i,gaps,a.cut)


def _projected(s,exp):
    # A stored projection never needs the teaching documents to be reparsed.
    # The ephemeral side may only use earlier measurements from its own text.
    local = sorted((*exp.attestations,*exp.fragments),key=lambda e:e.address.start)
    edges = local or _active(s,exp)
    index = s.views['role_bindings']
    if local:
        combined = dict(index)
        for key,examples in observations(local,s.budget,known=index).items():
            combined[key] = (*combined.get(key,()),*examples)
        index = combined
    def family(e):
        if e in s.supports:
            return s.evidence[e.address.document].family
        return e.address.document
    yield from _constructions(edges,s.budget,evidence=index,family=family,noise=s.noise)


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
    sources = (*exp.attestations,*exp.fragments) or (
        *s.views['attestations'],*s.views['fragments'])
    return sorted(sources,key=lambda e:(e.address.document,e.address.start))


def chart(s,exp):
    index = Index(s.budget)
    edges = _active(s,exp)
    for edge in edges:
        index.add(edge)
    return Chart(tuple(index.links),(*_projected(s,exp),
                                      *_interrupted(edges,index,s.budget)),
                 tuple(sorted((e.address for e in index.incomplete),key=repr)),
                 tuple(_alignments(s,exp)),tuple(_reports(s,exp)))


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


def _linked(s, exp, tokens, inline, readings):
    """Merge linked arguments at the existing correspondence boundary."""
    if len(tokens)<3 or not s.budget:
        return readings
    pool = exp.attestations if inline else s.views['attestations']
    if not pool:
        return readings
    query = tuple(t.casefold() for t in tokens)
    words = [_words(e) for e in pool]
    # Argument ownership is local to its occurrence. A matching token in
    # a disjoint clause does not fix the open variable of this request.
    direct = any(query[p:p+len(query)-1]==row[i:i+len(query)-1]
                 for row in words for p in (0,1) for i in range(len(row)-len(query)+2))
    short = exp.fragments if inline else s.views['fragments']
    implicit = any('cut' in e.path and any(
        w.casefold() in (query[1],query[-2]) for w,_,_ in (e.value[0],e.value[-1]))
        for e in (*pool,*short))
    additions = defaultdict(dict)
    if inline and (s.views['role_equations'] or any(
            query[1]==r.cue[0] or query[-2]==r.cue[-1] for r in exp.relations)):
        for option in _alignments(s,exp):
            row,port = option.row,option.port
            fixed = tuple(row.pair[1-port].split())
            if (query[:-1]==fixed+row.cue if port else query[1:]==row.cue+fixed):
                # A measured change already explains the same report using
                # both the original field and the intervening event. A static
                # sub-pair of those premises cannot replace its distribution.
                if any(r.key==row.pair[1-port] and ('alignment',) in o.missing
                       and set(option.support)<set(o.support)
                       for r in readings for o in r.options):
                    continue
                additions[row.cue,row.pair[1-port],port][option] = None
    if not direct and not implicit and not additions:
        return readings
    index = Index(s.budget)
    edges = _active(s,exp)
    for edge in edges:
        index.add(edge)
    for port in (0,1):
        fixed = query[:-1] if port else query[1:]
        if not direct:
            continue
        for edge in pool:
            for row in _projections(index,edge,fixed,port):
                if row.pair[port] in fixed or query[-1 if port else 0] in _words(edge):
                    continue
                gaps = (('budget',),) if edge in index.incomplete else ()
                if edge.path[port+1]=='cut':
                    gaps += (('boundary',),)
                op = induction.Proposal(row,port,row.witnesses,gaps)
                additions[row.cue,row.pair[1-port],port][op] = None
    if implicit:
        for row in chain(_projected(s,exp),_interrupted(edges,index,s.budget)):
            if row.witness not in pool and row.witness not in short:
                continue
            for port in (0,1):
                if query[-1 if port else 0] in row.pair:
                    continue
                fixed = tuple(row.pair[1-port].split())
                if (query[:-1]==fixed+row.cue if port else query[1:]==row.cue+fixed):
                    op = induction.Proposal(row,port,row.witnesses,(('implicit',),)+row.open_roles)
                    additions[row.cue,row.pair[1-port],port][op] = None
    if not additions:
        return readings
    full = [r for r in readings if any(not o.missing for o in r.options)]
    if full:
        return readings
    # Alternative seam positions in the same fully matched request do
    # not denote separate events. Keep the cuts on their own proposals.
    return _combine(additions)


def _combine(additions):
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


def _positions(words,form):
    for start in range(1,len(words)-len(form)):
        if words[start:start+len(form)]==form:
            yield start,start+len(form)


def _captures(words,shape):
    for a,b in _positions(words,shape[0]):
        for c,d in _positions(words,shape[1]):
            if b<c:
                yield (0,a),(b,c),(d,len(words))


def templates(edges,budget,known=None):
    """Align the two measured operands to distinct ports of an earlier event.

    One operand recurs inside the source, one at its edge. Split the unused
    margin in every compatible way. Neither cue has a predefined meaning.
    No question, predicted edge or cross-document pairing enters the index.
    """
    earlier = defaultdict(list)
    result = defaultdict(list)
    observed = defaultdict(list)
    for report in edges:
        tokens = _words(report)
        scope = _scope(report)
        for row in induction.partitions(report,budget):
            if row.pair[0]==row.pair[1]:
                continue
            observed[scope,row.cue].append(row)
            for i,term in enumerate(row.pair):
                inside = tuple(term.split())
                outer = tuple(row.pair[1-i].split())
                for side in (0,2):
                    tag = outer[0] if not side else outer[-1]
                    for source,seq in earlier.get((scope,side,tag),()):
                        if source.address.end>report.address.start:
                            continue
                        if (seq[-len(outer):] if side else seq[:len(outer)])!=outer:
                            continue
                        for b,c in _positions(seq,inside):
                            if side:
                                d = len(seq)-len(outer)
                                spans = ((a,d) for a in range(b-1,0,-1) if d>c)
                            else:
                                a = len(outer)
                                spans = ((a,d) for d in range(c+1,len(seq)) if a<b)
                            for lo,hi in spans:
                                shape = (seq[lo:b],seq[c:hi])
                                order = (side,1) if i else (1,side)
                                result[shape].append((row.cue,order,source,report))
        if len(tokens)>=5:
            earlier[scope,0,tokens[0]].append((report,tokens))
            earlier[scope,2,tokens[-1]].append((report,tokens))
    # An independently measured value outside both outer ports supports
    # the independent branch. A missing measurement is not a failed trial.
    for shape in dict.fromkeys(chain(known or (),result)):
        sensors = {(cue,order.index(1)) for cue,order,_,_ in chain(
            (known or {}).get(shape,()),result.get(shape,())) if order is not None}
        for edge in edges:
            scope = _scope(edge)
            active = [(cue,k) for cue,k in sorted(sensors) if (scope,cue) in observed]
            if not active:
                continue
            words = _words(edge)
            for slots in _captures(words,shape):
                values = tuple(' '.join(words[i:j]) for i,j in slots)
                for cue,k in active:
                    for row in observed[scope,cue]:
                        if (edge.address.end<=row.address.start and row.pair[k]==values[1]
                                and row.pair[1-k] not in values):
                            result[shape].append((cue,None,edge,row.witness))
    return result


def _reports(s,exp,inline=False):
    """Instantiate reports on fresh sites, including all rival assignments."""
    from . import learning
    edges = exp.attestations
    stored = s.views['report_templates']
    local = templates(edges,s.budget,stored) if len(edges)>1 else {}
    if not (stored or local):
        return
    for edge in (edges if inline or edges else s.views['attestations']):
        seq = _words(edge)
        if len(seq)<5:
            continue
        for shape in dict.fromkeys(chain(stored,local)):
            if shape[0][0] not in seq or shape[1][0] not in seq:
                continue
            matches = _captures(seq,shape)
            groups = defaultdict(dict)
            for cue,order,x,y in chain(stored.get(shape,()),local.get(shape,())):
                if (x.owner==edge.owner and y.address.end>edge.address.start
                        or seq==_words(x) or seq==_words(y)):
                    continue
                groups[cue].setdefault((x,y),set()).add(order)
            for ordinal,intervals in enumerate(matches):
                if ordinal>=s.budget:
                    break
                for cue,examples in groups.items():
                    # One local measurement, possibly with competing cuts.
                    # Keep exact copies in the proof but not the vote count.
                    orders = sorted(set().union(*examples.values())-{None})
                    if not orders:
                        continue
                    proof = tuple(dict.fromkeys(chain.from_iterable(examples)))
                    obs = []
                    for (x,y),choices in examples.items():
                        family = s.evidence[x.owner].family if x in s.supports else x.owner
                        obs.append(((_words(x),_words(y)),family,choices))
                    weights = learning.assignment_weights(obs,(*orders,None),s.noise)
                    gaps = (('correspondence',),)
                    if not weights:
                        gaps += (('conflict',),)
                    if any((len(e.value)-1)*(len(e.value)-2)//2>s.budget for e in (*proof,edge)):
                        gaps += (('budget',),)
                        weights = ()
                    for slot,order in enumerate(orders):
                        spans = tuple(intervals[i] for i in order)
                        row = _binding(edge,cue,spans,proof)
                        yield replace(row,assignment=weights,slot=slot,open_roles=gaps,
                                      source_cut=(shape,intervals,cue),cut=intervals[1])


def _context(row,query,aliases):
    """Reconstruct one interval between two fixed spans.

    A different form at a seam remains unresolved. Similarity orders
    proposals only. An earlier observed equation can cover a form without
    shared spelling, but its own uncertainty travels with the binding.
    """
    a,b = row.cut
    words = _words(row.witness)
    left,right = words[:a],words[b:]
    fixed = left+right
    extra = len(query)-len(fixed)
    if extra<1:
        return
    # In-place substitution identifies one open variable. An unaligned
    # interior phrase can contain other fixed constraints as well.
    for pos in ((a,0,len(fixed)) if extra==1 else (0,len(fixed))):
        rest = query[pos:pos+extra]
        if any(x in words for x in rest):
            continue
        seq = query[:pos]+query[pos+extra:]
        gaps = () if pos==a else (('order',),)
        if extra>1:
            gaps += (('constraint',rest),)
        mismatches = [i for i,(x,y) in enumerate(zip(seq,fixed)) if x!=y]
        proof = {}
        overlap = 0
        if mismatches:
            if len(mismatches)!=1:
                continue
            j, = mismatches
            if j not in (a-1,a) or j in (0,len(seq)-1):
                continue
            x,y = seq[j],fixed[j]
            for cue,flip,u,v in aliases((y,)):
                if flip or cue!=(x,) or (row.witness.owner==v.owner
                                        and v.address.end>row.address.start):
                    continue
                proof[u] = proof[v] = None
            if proof:
                gaps += (('equivalence',),)
            else:
                if pos==a:
                    continue
                overlap = SequenceMatcher(None,x,y,autojunk=False).find_longest_match().size
                if not overlap:
                    continue
                gaps += (('form',),)
        rank = (len(fixed)-len(mismatches),bool(proof),overlap,-len(gaps))
        yield rank,gaps,tuple(proof)


def _insets(s,exp,query,inline):
    """The middle column of an existing partition can itself be a filler."""
    pool = exp.relations if inline else (
        r for e in s.views['attestations'] for r in induction.partitions(e,s.budget))
    ranked = defaultdict(dict)
    local = None

    def aliases(key):
        nonlocal local
        if local is None:
            local = equations(exp.relations)
        return chain(local.get(key,()),s.views['role_equations'].get(key,()))

    for row in pool:
        edge = row.witness
        if edge.path[0]!='surface':
            continue
        a,b = row.cut
        n = len(edge.value)
        if (a+n-b>=len(query) or edge.value[0][0].casefold() not in query
                or edge.value[-1][0].casefold() not in query):
            continue
        for rank,gaps,proof in _context(row,query,aliases):
            coords = ((0,a),(a,b),(b,n))
            args = tuple(' '.join(w for w,_,_ in edge.value[i:j]) for i,j in coords)
            spans = tuple(edge.address.span(edge.value[i][1],edge.value[j-1][2])
                          for i,j in coords)
            if 'cut' in edge.path:
                gaps += (('boundary',),)
            if (n-1)*(n-2)//2>s.budget:
                gaps += (('budget',),)
            cue = (row.pair,)
            view = Binding(cue,args,tuple(t.casefold() for t in args),row.cut,edge,spans,proof)
            ranked[rank][induction.Proposal(view,1,view.witnesses,gaps)] = None
    if ranked:
        options = tuple(ranked[max(ranked)])
        contexts = tuple(dict.fromkeys(o.row.cue[0] for o in options))
        return (induction.Interpretation(contexts,repr(contexts),1,options),)
    return ()


def extend(s,exp,tokens,inline,readings):
    linked = _linked(s,exp,tokens,inline,readings)
    if len(tokens)<3 or not s.budget:
        return linked
    # Do not displace an observed field, an event forecast, or a reversible
    # alignment. Reopen incomplete one-sided context matches.
    if linked and not all(any(g[0]=='constraint' for g in o.missing)
                          for r in linked for o in r.options):
        return linked
    query = tuple(t.casefold() for t in tokens)
    options = defaultdict(dict)
    for row in _reports(s,exp,inline):
        for port in (0,1):
            fixed = tuple(row.pair[1-port].split())
            if (query[:-1]==fixed+row.cue if port else query[1:]==row.cue+fixed):
                if query[-1 if port else 0] in row.pair:
                    continue
                op = induction.Proposal(row,port,row.witnesses,row.open_roles)
                options[row.cue,row.pair[1-port],port][op] = None
    if options:
        return _combine(options)
    return _insets(s,exp,query,inline) or linked
