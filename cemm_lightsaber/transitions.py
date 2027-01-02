"""Defeasible dynamics on anonymous relations.

A shared key is an alignment hypothesis. Different reports can concern
different fields. Keep that alternative inside the same program posterior.
No inferred state or forecast is an attestation.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from math import exp, fsum, log

from . import induction, learning
from .continuity import Context, Continuity, operation, trajectories
from .situation import Site, expand
from .validation import Binding, NativeSolution


@dataclass(frozen=True, slots=True)
class Reading:
    edge: object
    key: tuple
    port: int
    cue: tuple
    value: str

    @property
    def field(self):
        return induction.field(self.cue,self.port)

    @property
    def signature(self):
        return self.field,self.value.casefold()


@dataclass(frozen=True, slots=True)
class Forecast:
    origin: object
    action: object
    site: Site
    programs: tuple
    outputs: tuple
    inputs: tuple
    prior: tuple
    prediction: object
    rows: tuple
    basis: tuple
    sensors: tuple
    context: Context
    identity: tuple

    @property
    def participants(self):
        alias = (' '.join(self.context.alias),) if self.context.alias else ()
        return frozenset(x.casefold() for x in self.site.targets+self.site.arguments+alias)


@dataclass(frozen=True, slots=True)
class Trial:
    forecast: Forecast
    report: object
    sensor: tuple
    actual: str
    family: str
    likelihood: tuple
    updated: tuple
    preference: object
    readings: tuple
    alignment: tuple

    @property
    def evidence(self):
        f = self.forecast
        return tuple(dict.fromkeys((*f.basis,*f.identity,*self.alignment,f.origin,f.action,self.report)))


@dataclass(frozen=True, slots=True)
class Change:
    before: Reading
    after: Reading
    family: str
    prior: tuple
    updated: tuple
    alignment: tuple = ()

    @property
    def actual(self):
        return self.after.value


@dataclass(frozen=True, slots=True)
class Successors:
    before: Reading
    inputs: tuple
    weights: tuple
    prediction: object


@dataclass(frozen=True, slots=True)
class Trace:
    events: tuple = ()
    changes: tuple = ()
    pending: tuple = ()
    states: tuple = ()
    incomplete: tuple = ()
    equations: tuple = ()


def _words(edge):
    return tuple(w.casefold() for w,_,_ in edge.value)


def _locations(words,key):
    return [i for i,w in enumerate(words) if w==key[0] and words[i:i+len(key)]==key]


def _readings(edge,rows):
    """Project a single atomic value against a possibly multi-token key.

    A clause cut leaves an open endpoint. Keep the report for conditional
    state comparisons but do not credit an event on this evidence.
    """
    words = _words(edge)
    for row in rows:
        for p in (0,1):
            if ' ' in row.pair[1-p]:
                continue
            key = tuple(row.pair[p].split())
            if len(_locations(words,key)) == 1:
                yield Reading(edge,key,p,row.cue,row.arguments[1-p])


def _mentions(words,key,context):
    for i in _locations(words,key):
        yield i,key,()
    if context.alias:
        for i in _locations(words,context.alias):
            yield i,context.alias,context.witnesses


def _site(pre,action,words,i,mention):
    """Abstract the key, repeated old state, and available peripheral roles.

    Keep every interior literal and relative role position. The measurement
    cannot choose which argument to mask or which literal to drop.
    """
    end = i+len(mention)
    old = pre.value.casefold()
    if old in pre.key or old in mention or words.count(old)>1:
        return
    pattern,arguments = [],[]
    for j,w in enumerate(words):
        if i<=j<end:
            if i==j:
                pattern.append(('target',))
        elif w==old:
            pattern.append(('before',))
        elif (j==0 and i>1) or (j==len(words)-1 and j>end):
            pattern.append(('argument',len(arguments)))
            arguments.append(action.value[j][0])
        else:
            pattern.append(w)
    if (not arguments or not any(isinstance(x,str) for x in pattern)
            or len({a.casefold() for a in arguments})!=len(arguments)):
        return
    return Site(tuple(pattern),pre.field,tuple(arguments),(' '.join(pre.key),),
                (pre.value,),action.address)


# An independent report has a uniform predictive distribution over all
# distinct proposed outputs and a single escape category.
_NULL = ('unrelated',)


def _mass(solution,codes=(False,True)):
    # Retain zero-mass alternatives in the replay domain at zero noise.
    joint = solution.component_of('program').joint
    return tuple((code,joint.get((code,),0.)) for code in codes)


def _vote(f,readings,noise):
    """Marginalize the unknown operand boundary in probability space.

    Conditional on the proposed target, all distinct cuts of an unfamiliar
    measurement start equally weighted. They share one family observation.
    """
    outputs = {code:v.casefold() for code,v in f.outputs}
    outputs[_NULL] = None
    masses = defaultdict(list)
    for actual in readings:
        value = actual.casefold()
        if value not in outputs.values():
            value = None
        for code,w in learning.contrast(outputs,value,noise):
            masses[code].append(0. if w is None else exp(w))
    weights = {c:fsum(ws)/len(readings) for c,ws in masses.items()}
    weights[_NULL] = 1/len(set(outputs.values()))
    return tuple((c,log(w) if w else None) for c,w in weights.items())


def _row(f,readings,family,likelihood):
    identity = family,f.site.targets,f.site.before,f.site.arguments,tuple(x.casefold() for x in readings)
    return repr(identity),(family,likelihood,None)


def _history(pre,site,context,trials):
    """Target and event roles must be fresh. A state can recur."""
    target = {s.casefold() for s in site.targets+site.arguments}
    if context.alias:
        target.add(' '.join(context.alias))
    for t in trials:
        f = t.forecast
        if t.report.owner==pre.edge.owner and t.report.address.end>pre.edge.address.start:
            continue
        if target.intersection(f.participants):
            continue
        yield t


def _extend(site,history):
    """An escaped label can propose a new context argument for the same
    initial state and operation. It cannot also score that new program.
    """
    labels,basis = {},{}
    for t in history:
        original = t.forecast.site
        if (t.preference=='unrelated' and len(t.readings)==1 and original.block==site.block
                and original.before==site.before
                and t.actual.casefold() not in {v.casefold() for v in site.before+site.arguments}):
            labels.setdefault(t.actual.casefold(),t.actual)
            basis.update(dict.fromkeys(t.evidence))
    if labels:
        order = tuple(sorted(labels))
        context = ('consequence',site.before,order)
        site = replace(site,pattern=site.pattern+(context,),
                       arguments=site.arguments+tuple(labels[x] for x in order))
    return site,tuple(basis)


def _forecast(pre,action,site,page,history,basis,context,identity):
    outputs = tuple((p.code,v[0]) for p,v in zip(page.programs,page.predictions))
    codes = tuple(c for c,_ in outputs)+(_NULL,)
    rows,inputs,sensors = {},dict.fromkeys((*basis,*identity)),{}
    learned = set(trajectories(history,site))
    for t in history:
        f = t.forecast
        op = ()
        if f.site.pattern!=site.pattern and f.site.block not in learned:
            op = context.bridge(operation(f.site),operation(site),t.evidence)
            if not op:
                continue
        if f.site.relation!=site.relation:
            proof = context.bridge(f.site.relation,site.relation,t.evidence)
            if not proof and f.site.block not in learned:
                continue
            inputs.update(dict.fromkeys(proof))
        inputs.update(dict.fromkeys(op))
        key,val = _row(f,t.readings,t.family,t.likelihood)
        rows[key] = val
        inputs.update(dict.fromkeys(t.evidence))
        if t.preference in ('write','read'):
            sensors[t.sensor] = None
    prior = _mass(learning.posterior(rows,codes),codes)
    winner = learning._winner(dict(prior))
    return Forecast(pre.edge,action,site,page.programs,outputs,tuple(inputs),prior,
                    dict(outputs).get(winner),tuple(rows.items()),basis,tuple(sensors),context,identity)


def _measure(f,post,family,noise,identity):
    """The result word cannot choose its own segmentation or equation."""
    words = tuple(w for w,_,_ in post.edge.value)
    k = len(post.key)
    choices = []
    for width in range(1,len(words)-k):
        i,j = (width,len(words)-k) if post.port else (k,len(words)-width)
        cue = tuple(w.casefold() for w in words[i:j])
        field = induction.field(cue,post.port)
        support = f.context.bridge(f.site.relation,field)
        actual = ' '.join(words[:i] if post.port else words[j:])
        choices.append((actual,cue,field==f.site.relation or bool(support),support))
    anchored = [c for c in choices if c[2]]
    choices = anchored or choices
    readings = tuple(c[0] for c in choices)
    proof = tuple(dict.fromkeys((*identity,*(e for c in choices for e in c[3]))))
    likelihood = _vote(f,readings,noise)
    rows = dict(f.rows)
    key,val = _row(f,readings,family,likelihood)
    rows[key] = val
    codes = tuple(c for c,_ in f.prior)
    updated = _mass(learning.posterior(rows,codes),codes)
    weights = learning._unpack(likelihood)
    best = learning._winner(weights)
    kind = ('unresolved' if best is None else 'unrelated' if best==_NULL else
            'read' if best[1] else 'write')
    # A program may predict an entire multi-token outcome supplied by an
    # earlier observation. Preserve the complete marginal alongside its mode.
    value = dict(f.outputs).get(best)
    actual,cue,_,_ = next((c for c in choices if value and c[0].casefold()==value.casefold()),
                         choices[0])
    return Trial(f,post.edge,(cue,post.port),actual,family,likelihood,updated,kind,readings,proof)


def _compatible(before,after):
    # Account for a complete cue in the same orientation. A shared marginal
    # token with incompatible residuals is insufficient to identify a field.
    if before.port!=after.port:
        return False
    a,b = sorted((before.cue,after.cue),key=len)
    return a==(b[:len(a)] if before.port else b[-len(a):])


def _successors(pre,changes,noise):
    """Learn a distribution of successors conditioned on the old value.

    Never install an observed replacement as a rule. Pool distinct pairs
    within families and predict on a different target only.
    """
    rows,inputs,labels = [],{},{}
    for t in changes:
        if pre.signature!=t.before.signature or t.before.key==pre.key:
            continue
        if t.after.edge.owner==pre.edge.owner and t.after.edge.address.end>pre.edge.address.start:
            continue
        v = t.actual.casefold()
        labels.setdefault(v,t.actual)
        rows.append(((t.before.key,v),t.family,v))
        inputs[t.before.edge] = inputs[t.after.edge] = None
        inputs.update(dict.fromkeys(t.alignment))
    if rows:
        labels.setdefault(pre.value.casefold(),pre.value)
        solution = learning.predictive(rows,tuple(labels),noise)
        values = learning.project_values(solution,labels)
        return Successors(pre,tuple(inputs),tuple(values.items()),learning._winner(values))


def _change(pre,post,family,noise,history):
    rows = [((t.before.key,t.actual.casefold()),t.family,t.before.value.casefold()!=t.actual.casefold())
            for t in history if pre.signature==t.before.signature and t.before.key!=pre.key
            and (t.after.edge.owner!=pre.edge.owner or t.after.edge.address.end<=pre.edge.address.start)]
    prior = _mass(learning.predictive(rows,(False,True),noise))
    rows.append(((pre.key,post.value.casefold()),family,pre.value.casefold()!=post.value.casefold()))
    return Change(pre,post,family,prior,_mass(learning.predictive(rows,(False,True),noise)))


def observe(edges,budget,noise,stored=Trace(),family=None):
    """Consume source windows once in order. Only the next mention can
    measure a frozen event. Other entities may be interleaved freely.
    """
    if noise==1:
        return Trace()
    active,pending = {},{}
    links = Continuity(stored.equations)
    events,changes,short = [],[],[]
    for edge in edges:
        words = _words(edge)
        rows = tuple(induction.partitions(edge,budget))
        reports = {r.key:r for r in _readings(edge,rows)}
        owner = family or edge.owner
        for key,f in tuple(pending.items()):
            hits = tuple(_mentions(words,key,f.context))
            if not hits:
                continue
            del pending[key]
            if len(hits)!=1:
                continue
            _,mention,identity = hits[0]
            post = reports.get(mention)
            if (post and 'cut' not in edge.path and f.action.address.end<=edge.address.start
                    and words not in (_words(f.action),_words(f.origin))):
                events.append(_measure(f,post,owner,noise,identity))
        candidates = defaultdict(list)
        for key,(pre,context) in tuple(active.items()):
            hits = tuple(_mentions(words,key,context))
            if not hits:
                continue
            del active[key]
            if (len(hits)==1 and pre.edge.address.end<=edge.address.start
                    and _words(pre.edge)!=words):
                candidates[pre.edge,pre.port].append((pre,context,*hits[0]))
        for choices in candidates.values():
            # Nested equal-end anchors describe one occurrence. Prefer
            # maximal shared material, independently of the outcome.
            pre,context,i,mention,identity = max(choices,key=lambda x:len(x[3]))
            post = reports.get(mention)
            bridge = context.bridge(pre.field,post.field) if post else ()
            if post and (_compatible(pre,post) or bridge):
                change = _change(pre,post,owner,noise,(*stored.changes,*changes))
                changes.append(replace(change,alignment=identity+bridge))
                if pre.field==post.field:
                    continue
            if 'cut' in pre.edge.path or 'cut' in edge.path:
                continue
            site = _site(pre,edge,words,i,mention)
            if site:
                history = tuple(_history(pre,site,context,(*stored.events,*events)))
                site,basis = _extend(site,history)
                page = expand(edge.address.revision,site,budget)
                if page.cursor:
                    short.append(site.address)
                else:
                    pending[pre.key] = _forecast(pre,edge,site,page,history,basis,context,identity)
        for key,r in reports.items():
            active[key] = r,links.context(r)
        if 'cut' not in edge.path:
            links.add(reports.values(),rows)
    return Trace(tuple(events),tuple(changes),tuple(pending.values()),
                 tuple(r for r,_ in active.values()),tuple(short),links.equations())


def index(snapshot,noise):
    sources = defaultdict(list)
    for edge in snapshot.views['attestations']:
        sources[edge.owner].append(edge)
    events,changes,equations = [],[],()
    for owner in sorted(sources,key=lambda k:snapshot.evidence[k].sequence):
        edges = sources[owner]
        root = snapshot.evidence[owner]
        if root.channel=='exposure':
            earlier = Trace(tuple(events),tuple(changes),equations=equations)
            trace = observe(edges,root.payload[-1],noise,earlier,root.family)
            events.extend(trace.events)
            changes.extend(trace.changes)
            equations = trace.equations
    return Trace(tuple(events),tuple(changes),equations=equations)


def successors(trace,stored,noise):
    for pre in trace.states:
        f = _successors(pre,(*stored.changes,*trace.changes),noise)
        if f:
            yield f


def align(exp,snapshot,tokens,noise):
    """Reconstruct the pre-field via a measured output orientation.

    This association is local to this program. It is not a synonym
    assertion about either cue.
    """
    if len(tokens)<3 or len(exp.attestations)<2:
        return ()
    query = tuple(t.casefold() for t in tokens)
    mentions = {x for row in exp.relations for x in row.pair}
    stored = index(snapshot,noise)
    trace = observe(exp.attestations,snapshot.budget,noise,stored)
    options = []
    for f in trace.pending:
        key, = f.site.targets
        if not f.rows:
            continue
        names = [(tuple(key.split()),())]
        if f.context.alias:
            names.append((f.context.alias,f.context.witnesses))
        for row in exp.relations:
            if row.witness!=f.origin:
                continue
            for i in (0,1):
                if row.pair[i]!=key or induction.field(row.cue,i)!=f.site.relation:
                    continue
                for fixed,witnesses in names:
                    forms = f.sensors+(((row.cue,i),) if witnesses else ())
                    for cue,p in forms:
                        if p==0:
                            hit = query[:-1]==fixed+cue and query[-1] not in mentions
                        else:
                            hit = query[1:]==cue+fixed and query[0] not in mentions
                        if not hit:
                            continue
                        proof = (f.origin,f.action,*f.inputs,*witnesses)
                        gaps = (('alignment',),) + ((('identity',),) if witnesses else ())
                        proposal = induction.Proposal(row,1-i,proof,gaps)
                        options.append(induction.Interpretation(row.cue,key,1-i,(proposal,)))
    return tuple(dict.fromkeys(options))


def project(q,match,exp,gaps,snapshot,noise):
    """Use a learned forecast at a still open event, never as a fact."""
    if not match.options or len(exp.attestations)<2:
        return
    stored = index(snapshot,noise)
    trace = observe(exp.attestations,snapshot.budget,noise,stored)
    for f in trace.pending:
        site = f.site
        if not f.rows or site.relation!=match.relation or site.targets!=(match.key,):
            continue
        # The initial observation and operation can also appear as two
        # static readings. Preserve their alternatives and evidence once.
        witnesses = {o.row.witness for o in match.options}
        available = set(dict(f.outputs).values())
        if (f.origin not in witnesses or witnesses-{f.origin,f.action}
                or any(o.answer not in available for o in match.options)):
            continue
        return conditional(q,match,exp,gaps,f,(('identity',),) if f.identity else ())
    from . import recurrence
    return recurrence.project(q,match,exp,gaps,snapshot,noise)


def conditional(q,match,exp,gaps,f,obligations):
    """Reconstruct the proposed effect with its alternatives and open obligations."""
    site = f.site
    posterior = learning.posterior(dict(f.rows),tuple(c for c,_ in f.prior))
    values = dict(f.outputs)
    values[_NULL] = None
    weights = learning.project_values(posterior,values)
    support = tuple(e for o in match.options for e in o.support)
    evidence = tuple(dict.fromkeys((*support,*f.inputs,f.origin,f.action)))
    local = tuple(e for e in evidence if e in exp.attestations)
    residual = tuple(g for o in match.options for g in o.missing)
    missing = tuple(dict.fromkeys(gaps+residual+obligations+(('alignment',),('effect',))))
    bindings = tuple(Binding(v,evidence,missing,(),weights[v])
                     for v in sorted(weights,key=lambda v:(-weights[v],repr(v))))
    facts = ((f.origin.address,match.relation,match.key,site.before[0]),)
    return NativeSolution(q,bindings,posterior,reconstruction=(facts,exp.references,site),
                          inline=local,interpretation=match)
