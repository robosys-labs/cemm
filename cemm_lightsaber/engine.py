"""Infer alignments from paired scenes and expose residual spans in arrival order."""
from dataclasses import dataclass, replace
from . import induction
from itertools import product
import re
from .source import Address, name
from .situation import Site, propose


def _tokens(text):
    return tuple(m.group() for m in re.finditer(r'\S+', text))


def _spans(tokens, term):
    parts = _tokens(term)
    for i in range(len(tokens) - len(parts) + 1):
        if tokens[i:i+len(parts)] == parts:
            yield i, i+len(parts)


def _abstract(tokens, intervals):
    result = []
    i = 0
    for a, b, label in sorted(intervals):
        if a < i:
            return ()
        result.extend(tokens[i:a])
        result.append(label)
        i = b
    result.extend(tokens[i:])
    return tuple(result)


def align(seed):
    patterns = {}
    for text, (relation, key, value) in seed:
        tokens = _tokens(name(text))
        for (a, b), (i, j) in product(_spans(tokens, name(key)), _spans(tokens, name(value))):
            pattern = _abstract(tokens, ((a, b, 0), (i, j, 1)))
            if pattern:
                patterns[pattern, name(relation)] = None
    return tuple(patterns)


def _captures(patterns, tokens):
    for pattern, relation in patterns:
        extra = len(tokens) - len(pattern)
        for cut in range(extra + 1):
            widths = (1 + cut, 1 + extra - cut)
            values = [None, None]
            at = 0
            for item in pattern:
                if type(item) is int:
                    width = widths[item]
                    values[item] = (at, at + width)
                    at += width
                elif tokens[at] == item:
                    at += 1
                else:
                    break
            else:
                yield (pattern, relation), tuple(values)


def observations(patterns, tokens):
    """Variable-length alignment retains all exact contiguous alternatives."""
    return tuple(dict.fromkeys((r, *(' '.join(tokens[i:j]) for i,j in slots))
                               for (_,r),slots in _captures(patterns, tokens)))


@dataclass(frozen=True, slots=True)
class Reference:
    address: Address
    role: int
    surface: str
    candidates: tuple
    origins: tuple
    support: tuple

    @property
    def antecedent(self):
        return self.origins[0] if len(self.origins) == 1 else None


def _references(tokens, spans, origins, rules):
    if not rules:
        return
    folded = tuple(t.casefold() for t in tokens)
    for (role, form), support in rules.items():
        for i, j in _spans(folded, form):
            choices = origins[role]
            addresses = tuple(a for a, _ in choices.values())
            premises = dict.fromkeys(support)
            for _, edges in choices.values():
                premises.update(dict.fromkeys(edges))
            yield Reference(spans(i,j), role, ' '.join(tokens[i:j]), tuple(choices),
                            addresses, tuple(premises))


def _extensions(clauses, frames, descriptions):
    """Project a witnessed join onto other aligned frames, in either direction.

    Keep the source of the join and of the predicate. The shared head is a
    property of the embedded construction, independent of its parent's role.
    """
    result = {key: (edges, False) for key, edges in clauses.items()}
    for (pattern, (_, head)), edges in clauses.items():
        if head is None:
            continue
        # Require a separate boundary between the head and the other operand.
        if pattern[0] == head:
            join = pattern[1:pattern.index(1-head)]
            left = True
        elif pattern[-1] == head:
            join = pattern[pattern.index(1-head)+1:-1]
            left = False
        else:
            continue
        if not join:
            continue
        for frame, relation in frames:
            for slot in (0, 1):
                residual = tuple(x for x in frame if x != slot)
                if len(residual) == 1:
                    continue
                form = (slot,*join,*residual) if left else (*residual,*join,slot)
                key = form, (relation,slot)
                if key in clauses:
                    continue
                support = edges + descriptions.get((frame,relation), ())
                previous = result.get(key, ((), True))[0]
                result[key] = tuple(dict.fromkeys(previous+support)), True
    return result


def _operands(form, tokens, budget):
    """Event captures are occurrence-indexed. Several slots may share a role."""
    stack = [(0,0,())]
    while stack:
        i,j,slots = stack.pop()
        if i == len(form):
            if j == len(tokens):
                yield slots
            continue
        if type(form[i]) is str:
            if j < len(tokens) and tokens[j] == form[i]:
                stack.append((i+1,j+1,slots))
            continue
        last = len(tokens) - (len(form)-i-1)
        for end in range(j+1,last+1):
            if i+1 == len(form) and end != len(tokens):
                continue
            if i+1 < len(form) and type(form[i+1]) is str and tokens[end] != form[i+1]:
                continue
            budget -= 1
            if budget < 0:
                yield None
                return
            stack.append((i+1,end,slots+((j,end),)))


def _decompose(patterns, descriptions, tokens, clauses, budget, events=()):
    """Bottom-up chart over reachable spans. Each edge strictly shortens its input.

    Rank by explained literal positions, preferring attested attachments on a
    tie. Keep all equal readings. Never call a truncated search unambiguous.
    """
    root = 0, len(tokens)
    todo = [root]
    chart, options = {}, {}
    work = 0
    while todo:
        extent = todo.pop()
        if extent in options:
            continue
        i,j = extent
        rows = options[extent] = []
        outer = extent == root
        if outer and clauses:
            for form in events:
                if len(tokens) <= len(form):
                    continue
                for slots in _operands(form, tokens, budget):
                    if slots is None:
                        return None
                    rows.append((form, None, slots, (), (len(form)-len(slots), 0)))
                    todo.extend(slots)
        for rule, offsets in _captures(patterns if outer else clauses, tokens[i:j]):
            slots = tuple((i+a,i+b) for a,b in offsets)
            form, label = rule
            if outer:
                r, head = label, None
                support, projected = descriptions.get(rule, ()), False
            else:
                (r, head), (support, projected) = label, clauses[rule]
                work += 1
                if work > budget:
                    return None
            rows.append((r, head, slots, support, (len(form)-2, -int(projected))))
            if clauses:
                todo.extend(slots)
    for extent in sorted(options, key=lambda interval: interval[1]-interval[0]):
        best, alternatives = None, {}
        for relation, head, slots, support, cost in options[extent]:
            children = []
            for role, slot in enumerate(slots):
                rank, subtree = chart.get(slot, (None, {}))
                if not subtree:
                    children.append(((slot, (), ()),))
                    continue
                cost = tuple(a+b for a,b in zip(cost,rank))
                fallback = tuple(x for x in relation if type(x) is int)[role] if type(relation) is tuple else role
                children.append(tuple((nodes[0][1][fallback if h is None else h], nodes, edges)
                                      for (h,nodes),edges in subtree.items()))
            if type(relation) is tuple and not any(group[0][1] for group in children):
                # Plain events use the existing discovery/instantiation path.
                continue
            if best is not None and cost < best:
                continue
            if best is None or cost > best:
                best, alternatives = cost, {}
            for pair in product(*children):
                heads = tuple(child[0] for child in pair)
                nodes = [(relation, heads, extent, ())]
                edges = dict.fromkeys(support)
                for role, (_, nested, roots) in enumerate(pair):
                    nodes.extend((r,s,a,(str(role),)+path) for r,s,a,path in nested)
                    edges.update(dict.fromkeys(roots))
                key = head, tuple(nodes)
                alternatives.setdefault(key, {}).update(edges)
                if len(alternatives) > budget:
                    return None
        chart[extent] = best, alternatives
    return {nodes: tuple(edges) for (_,nodes),edges in chart[root][1].items()}


@dataclass(frozen=True, slots=True)
class Fragment:
    address: Address
    spans: tuple
    sites: tuple
    unresolved: tuple


def _attached_event(action, tokens, address, span, links, state, effects):
    """Bind the heads of decomposed operands without rewriting the source."""
    pattern, slots, _, _ = action
    roles = tuple(x for x in pattern if type(x) is int)
    spans, sites = [], []
    known = ({k for r,k in state}, set(state.values()))
    for role, (i,j) in zip(roles, slots):
        pos = span(i,j)
        link = links.get((pos, role))
        term = ' '.join(tokens[i:j])
        if link:
            if not link.antecedent:
                return Fragment(address, tuple(spans), (), (pos,))
            term, = link.candidates
        elif j-i > 1 and term not in known[role]:
            return Fragment(address, tuple(spans), (), (pos,))
        spans.append((pos,role,term))
    args = tuple(t for _,role,t in spans if role == 1)
    for block in effects:
        shape, field, positions, _, _ = block
        if shape == pattern:
            refs = tuple(dict.fromkeys(spans[j][2] for j in positions))
            prior = tuple(state.get((field,k)) for k in refs)
            site = Site(pattern, field, args, refs, prior, address, positions)
            if site.block == block:
                sites.append(site)
    return Fragment(address, tuple(spans), tuple(sites), ())


def _alignments(tokens, keys, participants, links=()):
    """Scan every overlapping mention. Branch when span or role is ambiguous."""
    starts = {}
    for group, terms in enumerate((keys, participants)):
        for term in dict.fromkeys(terms):
            for i, j in _spans(tokens, term):
                starts.setdefault(i, []).append((i, j, group, term))
    for i, j, role, target in links:
        starts.setdefault(i, []).append((i, j, role, target))
    stack = [(0, ())]
    while stack:
        i, path = stack.pop()
        if i == len(tokens):
            yield path
        elif i in starts:
            for item in starts[i]:
                stack.append((item[1], path + (item,)))
        else:
            stack.append((i + 1, path))


def expose(line, address, state, cap=64, links=()):
    words = tuple(re.finditer(r'\S+', line))
    tokens = tuple(m.group() for m in words)
    keys = tuple(k for r, k in state)
    sites, spans, unknowns = {}, {}, {}
    for n, places in enumerate(_alignments(tokens, keys, state.values(), links)):
        if n >= cap:
            return Fragment(address, tuple(spans), (), (address,))
        args = tuple(t for _, _, role, t in places if role == 1)
        targets = tuple(dict.fromkeys(t for _, _, role, t in places if role == 0))
        shape = _abstract(tokens, ((i, j, role) for i, j, role, _ in places))
        covered = set()
        for i, j, role, term in places:
            covered.update(range(i, j))
            span = address.span(address.start + words[i].start(), address.start + words[j-1].end())
            spans[span, role, term] = None
        for i, word in enumerate(words):
            if i not in covered:
                unknowns[address.span(address.start + word.start(),
                                      address.start + word.end())] = None
        if len(covered) == len(tokens):
            continue
        for relation in dict.fromkeys(r for r, _ in state):
            refs = tuple(k for k in targets if (relation, k) in state)
            if refs:
                positions = tuple(i for i, (_, _, role, t) in enumerate(places)
                                  if role == 0 and t in refs)
                before = tuple(state[relation, k] for k in refs)
                sites[Site(shape, relation, args, refs, before, address, positions)] = None
    return Fragment(address, tuple(spans), tuple(sites), tuple(unknowns))


@dataclass(frozen=True, slots=True)
class Exposure:
    groups: tuple
    observed: tuple
    facts: tuple
    pending: tuple
    blocked: frozenset
    references: tuple = ()
    supports: tuple = ()
    query_edges: tuple = ()
    exhausted: tuple = ()
    relations: tuple = ()
    attestations: tuple = ()
    fragments: tuple = ()
    local_rows: tuple = ()
    incomplete_fields: tuple = ()
    indirect: tuple = ()
    boundaries: tuple = ()

    def labels(self, site, until=None):
        """Keep the direct observations separate from derived measurements."""
        later = (m.fact for m in self.indirect if m.site == site.address)
        return [(a,k,v) for a,r,k,v in (*self.observed,*later)
                if r == site.relation and k in site.targets and site.address.end <= a.start
                and (until is None or a.end <= until)]

    @property
    def fragment(self):
        return next((f for f, pages in self.groups if pages),
                    self.groups[0][0] if self.groups else None)

    @property
    def pages(self):
        return tuple(item for _, pages in self.groups for item in pages)

    def usable(self, site):
        return not any((site.relation, key) in self.blocked for key in site.targets)

    def since(self, relation, key, before):
        """Only a subsequent intervention can affect an observed field."""
        return max((a.end for a,r,k,_ in self.facts
                    if (r,k) == (relation,key) and a.end <= before), default=0)

    def interventions(self, key, since, executed=None, until=None):
        """A later gap is local only when its targets are demonstrably disjoint."""
        gaps = set()
        used = executed if isinstance(executed, tuple) else (executed,)
        def relevant(a):
            return since <= a.start and (until is None or a.start < until)
        for a, tokens in self.exhausted:
            if relevant(a) and any(_spans(tokens, key)):
                gaps.add(('budget',))
        for link in self.references:
            if (relevant(link.address) and not link.antecedent
                    and (link.role or not link.candidates or key in link.candidates)):
                gaps.add(('identity',))
        for fragment, _ in self.groups:
            if not relevant(fragment.address) or fragment.address in used:
                continue
            targets = {t for _,role,t in fragment.spans if role == 0}
            if key in targets or (not targets and executed is None):
                gaps.add(('interference',))
        for a, alternatives in self.pending:
            if relevant(a) and any(k == key for _,k,_ in alternatives):
                gaps.add(('alignment',))
        return tuple(sorted(gaps))


# Document framing only. A boundary never supplies a relation or a participant.
_BOUNDARY = re.compile(r'([.!?。！？]+)(?=\s|$)|[\r\n]+')
_INTERROGATIVE = frozenset('?？')


def units(text):
    start = 0
    for m in _BOUNDARY.finditer(text):
        if text[start:m.start()].strip():
            yield start, m.start(), bool(_INTERROGATIVE.intersection(m.group()))
        start = m.end()
    if text[start:].strip():
        yield start, len(text), False


def read(snapshot, patterns, text, address, budget=64, on_frontier=None, *, project=False, noise=.1):
    """Consume ordered observations. Freeze each site before exposing its suffix."""
    state, facts, observed, pending = {}, [], [], []
    groups, active, blocked = [], set(), set()
    descriptions, clauses, rules = (snapshot.views.get(k, {}) if project else {}
                                    for k in ('descriptions','clauses','references'))
    patterns = tuple(dict.fromkeys((*patterns, *descriptions)))
    clauses = _extensions(clauses, patterns, descriptions)
    effects = snapshot.views.get('effects', {}) if project else {}
    source = induction.source_id(text) if project else address.document
    relations, attestations, incomplete, fragments = [], [], {}, []
    indirect = []
    frontier = induction.Frontier()
    events = tuple(dict.fromkeys(block[0] for block in effects))
    origins = ({}, {})
    references, supports, exhausted = [], [], []
    for n, (start, end, question) in enumerate(units(text)):
        line = text[start:end]
        start += len(line) - len(line.lstrip())
        end = start + len(line.strip())
        line = text[start:end]
        a = address.child(str(n)).span(address.start + start, address.start + end)
        if question:
            pending.append((a, ()))
            continue
        words = tuple(re.finditer(r'\S+', line))
        tokens = tuple(w.group() for w in words)

        def span(i, j):
            return a.span(a.start + words[i].start(), a.start + words[j-1].end())

        links = {(link.address, link.role): link
                 for link in _references(tokens, span, origins, rules)}
        choices = _decompose(patterns, descriptions, tokens, clauses, budget, events)
        if choices is None:
            pending.append((a, ()))
            exhausted.append((a, tokens))
            continue
        action = None
        if choices:
            branch, edges = next(iter(choices.items()))
            if len(choices) > 1:
                shared = set(branch).intersection(*choices)
                # Retain only facts shared under the same chain of governors.
                paths = {path for _,_,_,path in shared}
                branch = tuple(row for row in branch if all(row[-1][:i] in paths
                               for i in range(len(row[-1])+1)))
                rivals = tuple(dict.fromkeys((r, *(' '.join(tokens[i:j]) for i,j in slots))
                               for tree in choices for r,slots,extent,path in tree if type(r) is str
                               if (r,slots,extent,path) not in branch))
                pending.append((a, rivals))
                blocked.update((r,k) for r,k,_ in rivals)
                edges = tuple(dict.fromkeys(e for row in choices.values() for e in row))
            if branch and type(branch[0][0]) is tuple:
                action, *branch = branch
            for relation, slots, extent, path in branch:
                location = span(*extent)
                if len(branch) > 1:
                    location = location.child('0')
                    for step in path:
                        location = location.child(step)
                terms, sources = [], list(edges)
                for role, (i,j) in enumerate(slots):
                    mention = span(i,j)
                    link = links.get((mention,role))
                    if link is None:
                        terms.append(' '.join(tokens[i:j]))
                    else:
                        if link not in references:
                            references.append(link)
                        if link.antecedent is None:
                            break
                        sources.extend(link.support)
                        terms.append(link.candidates[0])
                if len(terms) != 2:
                    pending.append((location, ()))
                    continue
                key, value = terms
                sources = tuple(dict.fromkeys(sources))
                if rules:
                    for role, term in enumerate(terms):
                        origins[role].setdefault(term, (span(*slots[role]), sources))
                fact = location, relation, key, value
                facts.append(fact)
                if sources:
                    supports.append((location, relation, key, sources))
                if (relation, key) in active:
                    observed.append(fact)
                state[relation, key] = value
        if action:
            references.extend(link for link in links.values() if link not in references)
            fragment = _attached_event(action, tokens, a, span, links, state, effects)
        elif not choices:
            prior_count = len(relations)
            for loc, words_at, boundary in induction.windows(line, replace(a,document=source),1):
                witness = induction.observation(loc, words_at, boundary)
                if len(words_at)<3:
                    if 'cut' in witness.path:
                        fragments.append(replace(witness,frame=replace(witness.frame,context='fragment')))
                    continue
                attestations.append(witness)
                relations.extend(induction.partitions(witness, budget))
            references.extend(links.values())
            starts = {a.start+w.start(): i for i,w in enumerate(words)} if links else {}
            positions = tuple((i, i + len(_tokens(link.surface)), link.role, link.candidates[0])
                              for link in links.values() if link.antecedent
                              for i in (starts[link.address.start],))
            fragment = expose(line, a, state, budget, positions)
            incoming = relations[prior_count:]
            if active:
                observed.extend(frontier.outcomes(incoming, active))
                indirect.extend(frontier.indirect_outcomes(incoming))
            if not fragment.sites:
                # Only preceding observations supply a candidate environment.
                unfinished = False
                for env, mask in frontier.environments(tokens, incoming):
                    if unfinished:
                        incomplete.update(dict.fromkeys((a,r,k) for r,k in env))
                        continue
                    extra = expose(line, a, env, budget, mask)
                    if len(fragment.sites) + len(extra.sites) > budget:
                        # Retain the partial proposals without attributing an
                        # outcome to a winner of an unfinished comparison.
                        incomplete.update(dict.fromkeys((a,r,k) for r,k in env))
                        unfinished = True
                        continue
                    if extra.sites:
                        fragment = replace(fragment,
                            spans=tuple(dict.fromkeys(fragment.spans+extra.spans)),
                            sites=fragment.sites+extra.sites)
            frontier.freeze(fragment.sites)
            frontier.add(incoming)
            blocked.update((r,k) for addr,r,k in incomplete if addr == a)
        if action or not choices:
            pages = tuple((s, propose(snapshot, s, budget)) for s in fragment.sites)
            groups.append((fragment, pages))
            if not pages:
                pending.append((a, ()))
                continue
            # Separate object-local gaps. Repeated touches of a field require
            # ordering or a joint attachment and remain explicit alternatives.
            here = set()
            for site, _ in pages:
                for key in site.targets:
                    port = site.relation, key
                    if port in active and (port not in here or site.relation not in frontier.signatures):
                        blocked.add(port)
                    active.add(port)
                    here.add(port)
            if on_frontier:
                on_frontier(pages)
    from . import boundaries
    trials = tuple(boundaries.observe(attestations,budget,noise)) if project else ()
    return Exposure(tuple(groups), tuple(observed), tuple(facts), tuple(pending),
                    frozenset(blocked), tuple(references), tuple(supports),
                    exhausted=tuple(exhausted), relations=tuple(relations),
                    attestations=tuple(attestations), fragments=tuple(fragments), incomplete_fields=tuple(incomplete),
                    indirect=tuple(indirect), boundaries=trials)

def instantiate(exposure, prefix, relation, key, blocks, budget, *, sequence=False):
    """Bind a learned pattern when forward discovery lacks a pre-state.

    Reuse the learned slot order. Only a singleton token or an already grounded
    phrase can occupy a slot. Unknown intervening material must remain visible.
    """
    if not sequence and (relation, key) in exposure.blocked:
        return
    for fragment, _ in exposure.groups:
        work = 0
        a = fragment.address
        tokens = _tokens(prefix[a.start:a.end])
        prior = {(r, k): v for addr,r,k,v in exposure.facts if addr.end <= a.start}
        keys = {k for r,k in prior}
        witnessed = {}
        for pos,role,term in fragment.spans:
            surface = _tokens(prefix[pos.start:pos.end])
            witnessed.setdefault((role,surface), {})[term] = None
        # Reuse a witnessed argument's width across orthographic variation.
        # A folded match alone cannot redirect a write to another object.
        folded = tuple(t.casefold() for t in tokens)
        for term in dict.fromkeys(prior.values()):
            for i,j in _spans(folded, term.casefold()):
                witnessed.setdefault((1,tokens[i:j]), {})[term] = None
        links = {(link.role,link.surface): link for link in exposure.references if a.contains(link.address)}
        for block in blocks:
            pattern, field, positions, _, count = block
            if field != relation or count != 1 or pattern.count(0) != 1:
                continue
            stack = [(0, 0, (), ())]
            while stack:
                i, j, args, refs = stack.pop()
                if i == len(pattern):
                    if j != len(tokens) or not refs:
                        continue
                    target, = refs
                    missing = ()
                    if target != key and not sequence:
                        if key in keys and target in keys:
                            continue
                        # A repeated but differently addressed mention permits a
                        # conditional reading only. It cannot merge two identities.
                        if (not any(t.casefold() == target.casefold() for t in keys)
                                or not any(any(_spans(_tokens(t), key)) for t in keys)):
                            continue
                        missing = (('identity',),)
                    state = (prior.get((relation, target)),)
                    site = Site(pattern, relation, args, refs, state, a, positions)
                    if site.block == block:
                        yield site, missing
                    continue
                if j == len(tokens):
                    continue
                part = pattern[i]
                if type(part) is str:
                    if part == tokens[j]:
                        stack.append((i+1, j+1, args, refs))
                    continue
                work += 1
                if work > budget:
                    yield None
                    return
                widths = {1}
                widths.update(len(t) for role,t in witnessed
                              if role == part and tokens[j:j+len(t)] == t)
                for width in sorted(widths):
                    surface = ' '.join(tokens[j:j+width])
                    link = links.get((part,surface))
                    if link and not link.antecedent:
                        continue
                    terms = witnessed.get((part,tokens[j:j+width]), (surface,))
                    for term in link.candidates if link else terms:
                        stack.append((i+1, j+width, args+(term,) if part else args,
                                      refs if part else refs+(term,)))
