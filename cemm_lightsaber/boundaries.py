"""Directional span hypotheses learned from a later, different context.

The observable is how far an operand survives in that context. It supplies
evidence for a segmentation, never an identity, a world change or a label
for the question. These are disposable projections of active attestations.
"""
from collections import defaultdict
from typing import NamedTuple

from . import induction, learning
from .validation import Binding, NativeSolution


class Trial(NamedTuple):
    origin: object
    measurement: object
    cue: tuple
    port: int
    domain: tuple
    width: int
    family: str
    inputs: tuple
    prediction: object
    mass: float

    @property
    def actual(self):
        return self.domain[self.width-1]


def domain(row, port):
    words = row.arguments[port].split()
    return tuple(' '.join(words[:i] if port else words[-i:]) for i in range(1,len(words)+1))


def _reappearance(row, port, later):
    """Measure the maximal contiguous overlap at the inner edge of a port.

    The original cue must be absent at that edge. Do not let a restatement,
    a second candidate start or a truncated clause settle the boundary.
    """
    current = row.pair[port].split()
    if not port:
        current.reverse()
        later = later[::-1]
    if later.count(current[0]) != 1:
        return
    i = later.index(current[0])
    if i and later[i-1] == row.cue[0]:
        return
    matched = 0
    for a,b in zip(current,later[i:]):
        if a != b:
            break
        matched += 1
    return matched


def _forecast(origin, values, history, noise):
    """Transfer widths to disjoint material, one average per source family."""
    support, rows = {}, []
    codes = tuple(range(1,len(values)+1))
    outputs = dict(zip(codes,values))
    for t in history:
        if (t.origin.owner == origin.owner and t.measurement.address.end > origin.address.start):
            continue
        if set(values[-1].casefold().split()) & set(t.domain[-1].casefold().split()):
            continue
        # Finishing the whole observed port is a length-relative operation.
        # An interior boundary outside the available port supplies no trial.
        width = len(values) if t.width == len(t.domain) else t.width
        if width > len(values):
            continue
        rows.append(((t.domain,t.width),t.family,width))
        support[t.origin] = support[t.measurement] = None
    if not rows:
        return
    posterior = learning.predictive(rows,codes,noise)
    weights = learning.project_values(posterior,outputs)
    if weights:
        return posterior,weights,tuple(support)


def observe(edges, budget, noise, family=None):
    """Freeze predictions before opening each next observation.

    Retain only discriminating measurements. A skipped observation is not
    a negative vote. No cross-document pair supplies a measurement.
    """
    if noise == 1:
        return
    history = defaultdict(list)
    pending = []
    for edge in edges:
        later = tuple(w.casefold() for w,_,_ in edge.value)
        for row,port,values,forecast in pending:
            if (row.witness.owner != edge.owner or row.witness.address.path[:-1] == edge.address.path[:-1]
                    or row.address.end > edge.address.start):
                continue
            width = _reappearance(row,port,later)
            if not width:
                continue
            prediction, inputs, mass = None, (), 1/len(values)
            if forecast:
                _,scores,inputs = forecast
                prediction = learning._winner(scores)
                mass = scores.get(values[width-1],0.)
            event = Trial(row.witness,edge,row.cue,port,values,width,family or edge.owner,
                          inputs,prediction,mass)
            history[row.cue,port].append(event)
            yield event
        pending = []
        for row in induction.partitions(edge,budget):
            if len(row.cue) > 1:
                break
            for port in (0,1):
                if edge.path[1+port] == 'cut':
                    continue
                values = domain(row,port)
                if not 1 < len(values) <= budget:
                    continue
                prefix = history.get((row.cue,port),())
                forecast = _forecast(edge,values,prefix,noise) if prefix else None
                pending.append((row,port,values,forecast))


def index(snapshot,noise):
    per_source = defaultdict(list)
    for e in induction.index(snapshot):
        per_source[e.owner].append(e)
    result = []
    for owner,edges in per_source.items():
        source = snapshot.evidence[owner]
        if source.channel == 'exposure':
            result.extend(observe(edges,source.payload[-1],noise,source.family))
    return tuple(result)


def _basis(row, port, trials, noise):
    values = domain(row,port)
    if len(values) < 2:
        return
    history = [t for t in trials if (t.cue,t.port) == (row.cue,port)]
    if not history:
        return
    # A new context can refine the original role retrospectively, but it
    # was never available as a prediction for that occurrence.
    direct = [t for t in history if t.origin == row.witness and t.domain == values]
    if direct:
        evidence = [(t.domain,t.family,t.width) for t in direct]
        codes = tuple(range(1,len(values)+1))
        posterior = learning.predictive(evidence,codes,noise)
        scores = learning.project_values(posterior,dict(zip(codes,values)))
        return posterior,scores,tuple(t.measurement for t in direct)
    return _forecast(row.witness,values,history,noise)


def align(exp, stored, tokens, noise):
    """Recover a fixed argument at a learned cut. Keep the residual open."""
    trials = (*stored,*exp.boundaries)
    query = tuple(w.casefold() for w in tokens)
    adjacent = set(zip(query,query[1:]))
    cues = {t.cue for t in trials}
    ranked = defaultdict(lambda:defaultdict(list))
    for row in exp.relations:
        if row.cue not in cues or row.cue[0] not in query:
            continue
        for port in (0,1):
            edge = row.pair[port].split()[0 if port else -1]
            pair = (row.cue[0],edge) if port else (edge,row.cue[0])
            if pair not in adjacent:
                continue
            forecast = _basis(row,port,trials,noise)
            if not forecast:
                continue
            _,weights,inputs = forecast
            value = learning._winner(weights)
            if not value or value == row.arguments[port]:
                continue
            fixed = tuple(value.casefold().split())
            phrase = row.cue+fixed if port else fixed+row.cue
            if len(phrase) >= len(query):
                continue
            for i in range(len(query)-len(phrase)+1):
                if query[i:i+len(phrase)] != phrase:
                    continue
                gaps = (('residual',),)
                if len(phrase) != len(query)-1 or i not in (0,1):
                    gaps += (('constraint',i,i+len(phrase)),)
                item = induction.Proposal(row,1-port,(row.witness,*inputs),gaps)
                rank = len(phrase),weights[value]
                ranked[rank][row.cue,value,1-port].append(item)
    if ranked:
        return tuple(induction.Interpretation(*key,tuple(items))
                     for key,items in ranked[max(ranked)].items())
    return ()


def project(q, match, exp, gaps, stored, noise):
    if len(match.options) != 1:
        return
    option, = match.options
    row,port = option.row,option.port
    if len(row.cue) != 1 or row.cue != match.cue:
        return
    forecast = _basis(row,port,(*stored,*exp.boundaries),noise)
    if not forecast:
        return
    posterior,weights,inputs = forecast
    evidence = tuple(dict.fromkeys(option.support+inputs))
    pending = gaps + option.missing + (('extent',),)
    a = row.ports[port]
    for ref in exp.references:
        if a.start <= ref.address.start and ref.address.end <= a.end:
            pending += (('identity',),)
            evidence = tuple(dict.fromkeys(evidence+ref.support))
    local = tuple(e for e in evidence if e in exp.attestations)
    # All alternative extents retain the material they fail to explain.
    # A length prior cannot by itself discharge an unresolved scope.
    bindings = tuple(Binding(v,evidence,pending,(),weights[v])
                     for v in sorted(weights,key=lambda v:(-weights[v],v)))
    facts = ((a,match.relation,match.key,option.answer),)
    return NativeSolution(q,bindings,posterior,reconstruction=(facts,exp.references,None),
                          inline=local,interpretation=match)
