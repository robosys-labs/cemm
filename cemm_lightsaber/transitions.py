"""Defeasible dynamics on anonymous relations.

A shared key is an alignment hypothesis. Different reports can concern
different fields. Keep that alternative inside the same program posterior.
No inferred state or forecast is an attestation.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from math import log

from . import induction, learning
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

    @property
    def evidence(self):
        return (*self.forecast.basis,self.forecast.origin,self.forecast.action,self.report)


@dataclass(frozen=True, slots=True)
class Change:
    before: Reading
    after: Reading
    family: str
    prior: tuple
    updated: tuple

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


def _words(edge):
    return tuple(w.casefold() for w,_,_ in edge.value)


def _locations(words,key):
    return [i for i,w in enumerate(words) if w==key[0] and words[i:i+len(key)]==key]


def _readings(edge,budget):
    """Project a single atomic value against a possibly multi-token key.

    A clause cut leaves an open endpoint. Keep the report for conditional
    state comparisons but do not credit an event on this evidence.
    """
    words = _words(edge)
    for row in induction.partitions(edge,budget):
        for p in (0,1):
            if ' ' in row.pair[1-p]:
                continue
            key = tuple(row.pair[p].split())
            if len(_locations(words,key)) == 1:
                yield Reading(edge,key,p,row.cue,row.arguments[1-p])


def _site(pre,action,words,i):
    """Abstract the key, repeated old state, and available peripheral roles.

    Keep every interior literal and relative role position. The measurement
    cannot choose which argument to mask or which literal to drop.
    """
    end = i+len(pre.key)
    old = pre.value.casefold()
    if old in pre.key or words.count(old)>1:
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


def _vote(f,actual,noise):
    outputs = {code:v.casefold() for code,v in f.outputs}
    outputs[_NULL] = None
    observed = actual.casefold()
    if observed not in outputs.values():
        observed = None
    weights = dict(learning.contrast(outputs,observed,noise))
    weights[_NULL] = -log(len(set(outputs.values())))
    return tuple(weights.items())


def _row(f,actual,family,likelihood):
    identity = family,f.site.targets,f.site.before,f.site.arguments,actual.casefold()
    return repr(identity),(family,likelihood,None)


def _history(pre,site,trials):
    """Target and event roles must be fresh. A state can recur."""
    target = {s.casefold() for s in site.targets+site.arguments}
    for t in trials:
        f = t.forecast
        if t.report.owner==pre.edge.owner and t.report.address.end>pre.edge.address.start:
            continue
        if target.intersection(x.casefold() for x in f.site.targets+f.site.arguments):
            continue
        yield t


def _extend(site,history):
    """An escaped label can propose a new context argument for the same
    initial state and operation. It cannot also score that new program.
    """
    labels,basis = {},{}
    for t in history:
        original = t.forecast.site
        if (t.preference=='unrelated' and original.block==site.block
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


def _forecast(pre,action,site,page,history,basis):
    outputs = tuple((p.code,v[0]) for p,v in zip(page.programs,page.predictions))
    codes = tuple(c for c,_ in outputs)+(_NULL,)
    rows,inputs,sensors = {},dict.fromkeys(basis),{}
    for t in history:
        f = t.forecast
        if f.site.block!=site.block:
            continue
        key,val = _row(f,t.actual,t.family,t.likelihood)
        rows[key] = val
        inputs.update(dict.fromkeys(t.evidence))
        if t.preference!='unrelated':
            sensors[t.sensor] = None
    prior = _mass(learning.posterior(rows,codes),codes)
    winner = learning._winner(dict(prior))
    return Forecast(pre.edge,action,site,page.programs,outputs,tuple(inputs),prior,
                    dict(outputs).get(winner),tuple(rows.items()),basis,tuple(sensors))


def _measure(f,post,family,noise):
    likelihood = _vote(f,post.value,noise)
    rows = dict(f.rows)
    key,val = _row(f,post.value,family,likelihood)
    rows[key] = val
    codes = tuple(c for c,_ in f.prior)
    updated = _mass(learning.posterior(rows,codes),codes)
    weights = learning._unpack(likelihood)
    best = max(weights,key=weights.get)
    kind = 'unrelated' if best==_NULL else ('read' if best[1] else 'write')
    return Trial(f,post.edge,(post.cue,post.port),post.value,family,likelihood,updated,kind)


def _compatible(before,after):
    # Compare from the measured value outwards. The interior may have
    # insertions or substitutions. No learned equivalence is implied.
    return before.cue[-1 if before.port==0 else 0] == after.cue[-1 if after.port==0 else 0]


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
    events,changes,short = [],[],[]
    for edge in edges:
        words = _words(edge)
        reports = {r.key:r for r in _readings(edge,budget)}
        owner = family or edge.owner
        for key,f in tuple(pending.items()):
            if not _locations(words,key):
                continue
            del pending[key]
            post = reports.get(key)
            if (post and 'cut' not in edge.path and f.action.address.end<=edge.address.start
                    and words not in (_words(f.action),_words(f.origin))):
                events.append(_measure(f,post,owner,noise))
        candidates = defaultdict(list)
        for key,pre in tuple(active.items()):
            hits = _locations(words,key)
            if not hits:
                continue
            del active[key]
            if (len(hits)==1 and pre.edge.address.end<=edge.address.start
                    and _words(pre.edge)!=words):
                candidates[pre.edge,pre.port].append((pre,hits[0]))
        for choices in candidates.values():
            # Nested equal-end anchors describe one occurrence. Prefer
            # maximal shared material, independently of the outcome.
            pre,i = max(choices,key=lambda x:len(x[0].key))
            post = reports.get(pre.key)
            if post and _compatible(pre,post):
                changes.append(_change(pre,post,owner,noise,(*stored.changes,*changes)))
                if pre.field==post.field:
                    continue
            if 'cut' in pre.edge.path or 'cut' in edge.path:
                continue
            site = _site(pre,edge,words,i)
            if site:
                history = tuple(_history(pre,site,(*stored.events,*events)))
                site,basis = _extend(site,history)
                page = expand(edge.address.revision,site,budget)
                if page.cursor:
                    short.append(site.address)
                else:
                    pending[pre.key] = _forecast(pre,edge,site,page,history,basis)
        active.update(reports)
    return Trace(tuple(events),tuple(changes),tuple(pending.values()),tuple(active.values()),tuple(short))


def index(snapshot,noise):
    sources = defaultdict(list)
    for edge in snapshot.views['attestations']:
        sources[edge.owner].append(edge)
    events,changes = [],[]
    for owner in sorted(sources,key=lambda k:snapshot.evidence[k].sequence):
        edges = sources[owner]
        root = snapshot.evidence[owner]
        if root.channel=='exposure':
            earlier = Trace(tuple(events),tuple(changes))
            trace = observe(edges,root.payload[-1],noise,earlier,root.family)
            events.extend(trace.events)
            changes.extend(trace.changes)
    return Trace(tuple(events),tuple(changes))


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
        for cue,p in f.sensors:
            fixed = tuple(key.split())
            if p==0:
                hit = query[:-1]==fixed+cue and query[-1] not in mentions
            else:
                hit = query[1:]==cue+fixed and query[0] not in mentions
            if not hit:
                continue
            for row in exp.relations:
                if row.witness!=f.origin:
                    continue
                for i in (0,1):
                    if row.pair[i]==key and induction.field(row.cue,i)==f.site.relation:
                        proof = (f.origin,f.action,*f.inputs)
                        proposal = induction.Proposal(row,1-i,proof,(('alignment',),))
                        options.append(induction.Interpretation(row.cue,key,1-i,(proposal,)))
    return tuple(dict.fromkeys(options))


def project(q,match,exp,gaps,snapshot,noise):
    """Use a learned forecast at a still open event, never as a fact."""
    if len(match.options)!=1 or len(exp.attestations)<2:
        return
    stored = index(snapshot,noise)
    trace = observe(exp.attestations,snapshot.budget,noise,stored)
    for f in trace.pending:
        site = f.site
        if (not f.rows or site.relation!=match.relation or site.targets!=(match.key,)
                or f.origin!=match.options[0].row.witness):
            continue
        posterior = learning.posterior(dict(f.rows),tuple(c for c,_ in f.prior))
        values = dict(f.outputs)
        values[_NULL] = None
        weights = learning.project_values(posterior,values)
        evidence = tuple(dict.fromkeys((*match.options[0].support,*f.inputs,f.origin,f.action)))
        local = tuple(e for e in evidence if e in exp.attestations)
        missing = tuple(dict.fromkeys(gaps+match.options[0].missing+(('alignment',),('effect',))))
        bindings = tuple(Binding(v,evidence,missing,(),weights[v])
                         for v in sorted(weights,key=lambda v:(-weights[v],repr(v))))
        facts = ((f.origin.address,match.relation,match.key,site.before[0]),)
        return NativeSolution(q,bindings,posterior,reconstruction=(facts,exp.references,site),
                              inline=local,interpretation=match)
