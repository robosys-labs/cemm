"""Anonymous relation hypotheses over addressed observations.

An observed string, a partition of it into ports, and a proposed equivalence
of partitions are different objects. Only observations go into the journal.
"""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import re
from math import log, fsum

from .algebra import Edge, Frame
from .solve import Factor, Solver
from .validation import Binding, NativeSolution


def source_id(text):
    return 'passage.' + sha256(text.encode()).hexdigest()


def field(cue, port):
    return 'relation.' + sha256(repr((cue,port)).encode()).hexdigest()


def windows(line, address, minimum=3):
    """Keep clause boundaries and offsets. No meaning is assigned to delimiters."""
    for n, group in enumerate(re.finditer(r'[^,;:，；：—]+', line)):
        words = tuple((w.group(),address.start+w.start(),address.start+w.end())
                      for w in re.compile(r'\S+').finditer(line,*group.span()))
        if len(words) >= minimum:
            boundary = ('cut' if group.start() else 'outer','cut' if group.end()<len(line) else 'outer')
            yield address.child(str(n)).span(words[0][1],words[-1][2]), words, boundary


def observation(address, words, boundary):
    owner = address.document
    return Edge(owner, ('surface',*boundary), words, address, Frame(owner,'attestation'))


def index(snapshot,context='attestation'):
    live = (edge for edge in snapshot.supports if isinstance(edge,Edge)
            and edge.frame.context == context)
    return tuple(sorted(live, key=lambda e: (e.owner,e.address.start)))


@dataclass(frozen=True, slots=True)
class Relation:
    cue: tuple
    arguments: tuple
    pair: tuple
    cut: tuple
    witness: Edge

    @property
    def address(self):
        return self.witness.address

    @property
    def witnesses(self):
        return (self.witness,)

    @property
    def ports(self):
        a, words = self.address, self.witness.value
        i,j = self.cut
        return a.span(a.start, words[i-1][2]),a.span(words[j][1], a.end)

    @property
    def predicate(self):
        i,j = self.cut
        return self.address.span(self.witness.value[i][1],self.witness.value[j-1][2])


def partitions(edge, budget):
    """Enumerate binary cuts independently of any question, narrower cues first."""
    words = tuple(w[0] for w in edge.value)
    normalized = tuple(w.casefold() for w in words)
    for width in range(1,len(words)-1):
        for i in range(1,len(words)-width):
            if not budget:
                return
            j = i + width
            yield Relation(normalized[i:j], (' '.join(words[:i]),' '.join(words[j:])),
                           (' '.join(normalized[:i]),' '.join(normalized[j:])), (i,j),edge)
            budget -= 1


def contrasts(rows):
    """Two variable ports require variation of both columns, not a vote count."""
    return all(len({row.pair[i] for row in rows}) > 1 for i in (0,1))


def parallels(row, examples):
    """The invariant interval ends where both immediate neighbors can vary."""
    def neighbors(r):
        i,j = r.cut
        words = r.witness.value
        return words[i-1][0].casefold(), words[j][0].casefold()
    left,right = neighbors(row)
    for other in examples:
        if other.address != row.address:
            a,b = neighbors(other)
            if a != left and b != right:
                yield other.witness


def group(rows):
    result = defaultdict(list)
    for row in rows:
        result[row.cue].append(row)
    return result


@dataclass(frozen=True, slots=True)
class Indirect:
    """A later measurement in an independently aligned observation frame."""
    site: object
    address: object
    relation: str
    key: str
    value: str
    witnesses: tuple

    @property
    def fact(self):
        return self.address,self.relation,self.key,self.value


class Frontier:
    """Pre-outcome field environments, including competing first mentions."""
    def __init__(self):
        self.rows = defaultdict(dict)
        self.terms = defaultdict(set)
        self.signatures = {}
        self.endpoints = defaultdict(list)
        self.instruments = defaultdict(list)

    def add(self, incoming):
        for row in incoming:
            if row.pair in self.rows[row.cue]:
                continue
            self.rows[row.cue][row.pair] = row
            for port, value in enumerate(row.arguments):
                self.terms[value.split()[0]].add((row.cue, port, value))
                self.endpoints[row.pair[port]].append((row,port))

    def _align(self, cue):
        """One endpoint is shared. Compare the other at the predicate edge.

        The independent frame must predict *both* roles across two different
        assignments. Unaligned surrounding text never becomes a new fact.
        """
        examples = self.rows[cue].values()
        if not contrasts(examples):
            return
        maps = defaultdict(dict)
        for row in examples:
            for i,term in enumerate(row.pair):
                for other,j in self.endpoints[term]:
                    if (other.cue == cue or other.address == row.address or
                            other.pair[0] == other.pair[1]):
                        continue
                    full = row.pair[1-i].split()
                    value = other.pair[1-j].split()
                    near = full[-len(value):] if i else full[:len(value)]
                    if near == value:
                        maps[other.cue,i^j][other.pair] = (row.witness,other.witness)
        for (sensor,flip),pairs in maps.items():
            if (sensor,1-flip) in maps:
                continue
            roles = [{pair[i] for pair in pairs} for i in (0,1)]
            if min(map(len,roles)) < 2:
                continue
            if any(pair not in pairs and any(pair[i] in roles[i] for i in (0,1))
                   for pair in self.rows[sensor]):
                continue
            # A different residual is allowed. A conflicting value next
            # to the shared endpoint is evidence against this alignment.
            clash = False
            for row in examples:
                for i,term in enumerate(row.pair):
                    j = i^flip
                    if term not in roles[j]:
                        continue
                    near = row.pair[1-i].split()
                    if not any(pair[j] == term and value == (
                            near[:len(value)] if not i else near[-len(value):])
                            for pair in pairs for value in (pair[1-j].split(),)):
                        clash = True
            if clash:
                continue
            support = tuple(e for pair in pairs.values() for e in pair)
            if len(set(support)) == len(support):
                yield sensor,flip,support

    def freeze(self, sites):
        """Capture the mapping before the event or any of its consequences."""
        aligned = {}
        for site in sites:
            if site.relation not in self.signatures:
                continue
            cue,port = self.signatures[site.relation]
            if cue not in aligned:
                aligned[cue] = tuple(self._align(cue))
            for sensor,flip,support in aligned[cue]:
                for key in site.targets:
                    item = site.address,site.relation,key,port^flip,support
                    if item not in self.instruments[sensor]:
                        self.instruments[sensor].append(item)

    def indirect_outcomes(self, incoming):
        for row in incoming:
            for site,relation,key,port,support in self.instruments.get(row.cue,()):
                if site.end <= row.address.start and row.arguments[port] == key:
                    yield Indirect(site,row.address,relation,key,row.arguments[1-port],support)

    def environments(self, tokens, incoming):
        occupied = {row.cue for row in incoming}
        hits = defaultdict(lambda: (set(), set()))
        for i,t in enumerate(tokens):
            for cue,j,term in self.terms.get(t,()):
                if cue in occupied:
                    continue
                words = tuple(term.split())
                if tokens[i:i+len(words)] == words:
                    hits[cue][j].add(term)
        for cue, ends in sorted(hits.items()):
            for port in (0,1):
                if len(ends[port]) != 1 or not ends[1-port]:
                    continue
                rows = self.rows[cue].values()
                priors = [r for r in rows if r.arguments[port] in ends[port]]
                if len(priors) != 1:
                    continue
                identity = field(cue,port)
                self.signatures[identity] = cue,port
                if len(ends[1-port]) > 1 and contrasts(rows):
                    yield {(identity,r.arguments[port]):r.arguments[1-port] for r in rows}, ()
                    continue
                # The same two bound endpoints reappear around an unknown
                # operation. Mask one residual position per hypothesis. Keep
                # the other positions literal, so length alone cannot transfer.
                row, = priors
                if row.arguments[1-port] not in ends[1-port]:
                    continue
                known = {w for term in row.arguments for w in term.split()}
                residual = [i for i,t in enumerate(tokens) if t not in known]
                if len(residual) < 2:
                    continue
                state = {(identity,row.arguments[port]):row.arguments[1-port]}
                for i in residual:
                    yield state, ((i,i+1,1,tokens[i]),)

    def outcomes(self, incoming, active):
        for row in incoming:
            for port in (0,1):
                key = row.arguments[port]
                identity = field(row.cue,port)
                if (identity,key) in active and identity in self.signatures:
                    yield row.address,identity,key,row.arguments[1-port]


@dataclass(frozen=True, slots=True)
class Join:
    """A two-edge equation candidate, with a separate witness at each end."""
    first: Relation
    i: int
    second: Relation
    j: int

    @property
    def cue(self):
        return (self.first.cue,self.i,self.second.cue,self.j)

    @property
    def witnesses(self):
        return self.first.witness,self.second.witness

    @property
    def pair(self):
        return self.first.pair[self.i],self.second.pair[self.j]

    @property
    def arguments(self):
        return self.first.arguments[self.i],self.second.arguments[self.j]

    def endpoint(self,port):
        return (self.second,self.j) if port else (self.first,self.i)


def joins(inventory):
    # Paths cannot cross documents or combine cuts of one occurrence.
    # Build only signatures capable of testing a repeated endpoint equation.
    by_middle = defaultdict(list)
    for rows in inventory.values():
        if not contrasts(rows):
            continue
        for row in rows:
            if row.pair[0] != row.pair[1]:
                for i in (0,1):
                    by_middle[row.address.document,row.pair[1-i]].append((row,i))
    for alternatives in by_middle.values():
        for n,(a,i) in enumerate(alternatives):
            for b,j in alternatives[:n]:
                if a.address != b.address and a.pair[i] != b.pair[j]:
                    yield Join(a,i,b,j) if (a.cue,i) <= (b.cue,j) else Join(b,j,a,i)


def correspondences(inventory):
    """Align two anonymous roles on different observed argument pairs.

    A shared pair suggests a correspondence. A distinct pair must reproduce
    it. A competing assignment over the same endpoints keeps the map open.
    """
    by_pair = defaultdict(set)
    for cue, rows in inventory.items():
        if contrasts(rows):
            for row in rows:
                by_pair[row.pair].add(cue)
    mappings = defaultdict(dict)
    for pair, cues in by_pair.items():
        if pair[0] == pair[1]:
            continue
        for source in sorted(cues,key=repr):
            for reverse in (False,True):
                other = pair[::-1] if reverse else pair
                for target in sorted(by_pair.get(other, ()),key=repr):
                    if source != target and isinstance(target[0],str):
                        mappings[source,target].setdefault(reverse,set()).add(pair)
    for (source,target), directions in mappings.items():
        if len(directions) != 1:
            continue
        (reverse, pairs), = directions.items()
        if not all(len({p[i] for p in pairs}) > 1 for i in (0,1)):
            continue
        lhs = inventory[source]
        rhs = inventory[target]
        # Disjoint fresh instances are transferable. Disagreement on an
        # already paired argument remains a counterexample.
        left = {row.pair for row in lhs}
        right = {row.pair[::-1] if reverse else row.pair for row in rhs}
        covered = tuple({p[i] for p in pairs} for i in (0,1))
        if any(any(p[i] in covered[i] for i in (0,1)) for p in left ^ right):
            continue
        premise = {e for row in lhs if row.pair in pairs for e in row.witnesses}
        check = {e for row in rhs if (row.pair[::-1] if reverse else row.pair) in pairs
                 for e in row.witnesses}
        if premise.isdisjoint(check):
            support = tuple(sorted(premise|check,key=lambda e:(e.owner,e.address.start)))
            yield source, target, reverse, support


@dataclass(frozen=True, slots=True)
class Proposal:
    row: Relation
    port: int
    support: tuple
    missing: tuple = ()

    @property
    def answer(self):
        return self.row.arguments[self.port]


@dataclass(frozen=True, slots=True)
class Interpretation:
    cue: tuple
    key: str
    port: int
    options: tuple

    @property
    def block(self):
        return 'binding', self.cue, self.key, self.port

    @property
    def relation(self):
        return field(self.cue, 1-self.port)


def _gaps(row,port,budget):
    n = len(row.witness.value)
    if (n-1)*(n-2)//2 > budget:
        yield ('budget',)
    if row.witness.path[port+1] == 'cut':
        yield ('boundary',)


def _embedded(row,port,inventory):
    """Check competing bindings of the same span under longer invariant cues."""
    value = row.pair[port].split()
    if len(value) < 2:
        return
    words = tuple(w.casefold() for w,_,_ in row.witness.value)
    i,j = row.cut
    forms = (words[i:b] for b in range(j,len(words))) if not port else (
        words[a:j] for a in range(1,i+1))
    for form in forms:
        for candidate in inventory.get(form,()):
            if candidate.address == row.address:
                continue
            term = candidate.pair[1-port].split()
            if len(term) < len(value) and any(
                    value[k:k+len(term)] == term for k in range(len(value)-len(term)+1)):
                yield candidate.witness


def _partial(pool,query,evidence):
    """Keep a connected cue and adjacent operand under explicit residuals.

    A complete fixed operand must be witnessed. Extra query material never
    disappears into the free variable as if it were explained.
    """
    for row in pool:
        for port in (0,1):
            key = row.pair[1-port]
            tokens = tuple(key.split())
            fixed = tokens+row.cue if port else row.cue+tokens
            if len(fixed) >= len(query)-1:
                continue
            for start in range(len(query)-len(fixed)+1):
                if query[start:start+len(fixed)] != fixed:
                    continue
                end = start+len(fixed)
                value = row.pair[port].split()
                if ((port and end<len(query) and query[end] == value[0]) or
                        (not port and start and query[start-1] == value[-1])):
                    # The cut would put a known constraint into the answer.
                    continue
                if start and end < len(query):
                    continue
                anchors = tuple(parallels(row,evidence[row.cue]))
                if not anchors:
                    continue
                missing = (('constraint',start,start+len(fixed)),)
                option = Proposal(row,port,tuple(dict.fromkeys(row.witnesses+anchors)),missing)
                yield (len(fixed),len(tokens)), (row.cue,key,port), option


def project(local, stored, tokens, budget, inline):
    """Bind an open port. Only observed rows can support an equation."""
    if len(tokens) < 3:
        return ()
    remote = tuple(row for edge in stored for row in partitions(edge,budget))
    pool = local if inline else remote
    if not pool:
        return ()
    rows = group(pool)
    evidence = group(remote+local)
    forms = defaultdict(list)
    for cue in rows:
        forms[cue].append((cue,False,()))
    # Reusing an occurrence cannot produce a second alignment. Collapse
    # duplicate deliveries before forming the Cartesian join at a pivot.
    distinct = {cue:list({(r.address.document,r.pair):r for r in items}.values())
                for cue,items in evidence.items()}
    paths = group(joins(distinct))
    local_edges = {r.witness for r in local}
    for source,target,reverse,support in correspondences({**evidence,**paths}):
        if source in paths:
            rows[source] = [p for p in paths[source] if not inline or p.first.witness in local_edges]
        if source in rows:
            forms[target].append((source,reverse,support))
    query = tuple(w.casefold() for w in tokens)
    mentions = {x for row in pool for x in row.pair}
    readings = defaultdict(dict)
    for hole in (0,1):
        if query[-1 if hole else 0] in mentions:
            continue
        fixed = query[:-1] if hole else query[1:]
        for width in range(1,len(fixed)):
            cue = fixed[-width:] if hole else fixed[:width]
            key = ' '.join(fixed[:-width] if hole else fixed[width:])
            for source, reverse, support in forms.get(cue,()):
                for exchange in (False,True):
                    port = hole ^ reverse ^ exchange
                    for row in rows[source]:
                        if row.pair[1-port] != key:
                            continue
                        proof = dict.fromkeys((*row.witnesses,*support))
                        repeated = bool(support)
                        if not support:
                            others = [r for r in remote+local if r.address != row.address
                                      and r.witness.value != row.witness.value]
                            anchors = [r for r in others if r.pair != row.pair and
                                       (r.cue == source or set(r.pair) & set(row.pair))]
                            repeated = any(r.cue == source for r in anchors)
                            if others and not anchors:
                                continue
                            proof.update(dict.fromkeys(r.witness for r in anchors))
                        end, col = row.endpoint(port) if isinstance(row,Join) else (row,port)
                        gaps = tuple(_gaps(end,col,budget))
                        embedded = tuple(_embedded(end,col,evidence))
                        if embedded:
                            proof.update(dict.fromkeys(embedded))
                            gaps += (('embedded',),)
                        rank = (not exchange, repeated, width)
                        option = Proposal(end,col,tuple(proof),gaps)
                        readings[rank].setdefault((cue,key,hole ^ exchange),{})[option] = None
    if not readings:
        for rank,k,option in _partial(pool,query,evidence):
            readings[rank].setdefault(k,{})[option] = None
    if not readings:
        return ()
    return tuple(Interpretation(*k,tuple(options)) for k,options in readings[max(readings)].items())


def _assignment_mass(options):
    """Project each joint attachment once, including the independent branch.

    For inverse probes some assignments do not satisfy the fixed operand.
    Their mass remains unresolved. Equal structural alternatives are a
    mixture, not repeated evidence about the same outcome.
    """
    groups = defaultdict(dict)
    other = set()
    for option in options:
        row = option.row
        weights = getattr(row,'assignment',())
        if not weights:
            other.add(option.answer)
            continue
        identity = row.witness, row.dependencies, row.cut, row.source_cut, weights
        groups[identity][row.slot] = option.answer
    if not groups:
        return {}
    projections = defaultdict(list)
    for (*_,weights), assignments in groups.items():
        for slot,mass in enumerate(weights):
            projections[assignments.get(slot)].append(mass)
    if other:
        for value in other:
            projections[value].append(1/len(other))
    return {v:fsum(ms) for v,ms in projections.items()}


def solve(q,match,exp,gaps=()):
    """Competing filler values share one finite native variable."""
    attached = defaultdict(dict)
    dependencies = defaultdict(list)
    for option in match.options:
        attached[option.answer].update(dict.fromkeys(option.support))
        pending = list(option.missing)
        a = option.row.ports[option.port]
        for link in exp.references:
            if a.start <= link.address.start and link.address.end <= a.end:
                pending.append(('identity',))
                attached[option.answer].update(dict.fromkeys(link.support))
        dependencies[option.answer].append(tuple(pending))
    var = ('operand',)
    masses = _assignment_mass(match.options)
    factors = ()
    if masses:
        if masses.get(None,0)>0:
            attached[None].update(dict.fromkeys(e for o in match.options for e in o.support))
            dependencies[None].append((('implicit',),('independent',)))
        factors = (Factor(var,{(v,):log(w) for v,w in masses.items() if w>0}),)
    inference = Solver().solve({var[0]:tuple(attached)}, factors, query=var)
    bindings = tuple(Binding(v,tuple(edges),gaps+min(dependencies[v],key=len),
                             tuple(e for w in attached if w != v for e in attached[w]),
                             inference.mass(var,(v,))) for v,edges in attached.items())
    if masses:
        bindings = tuple(sorted(bindings,key=lambda b:-b.weight))
    witnesses = {row.witness for row in exp.relations}
    witnesses.update(exp.fragments)
    local = tuple(dict.fromkeys(e for b in bindings for e in b.witnesses if e in witnesses))
    facts = tuple((p.row.address, match.relation, match.key, p.answer) for p in match.options)
    return NativeSolution(q, bindings, inference, reconstruction=(facts,(),None),
                          inline=local, interpretation=match)
