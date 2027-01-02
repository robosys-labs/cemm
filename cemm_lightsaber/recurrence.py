"""Discover role correspondence between episodes before the later report.

An earlier action and its observed continuation supply training evidence.
Only the actions and their prior states are aligned. The continuation
of the new action is never a search input.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from math import log

from . import induction, learning
from .situation import Site, expand
from .transitions import _locations, _mass, _readings, _words, _NULL, conditional


@dataclass(frozen=True, slots=True)
class Episode:
    context: object
    action: object
    report: object
    family: str


@dataclass(frozen=True, slots=True)
class Partner:
    source: object
    context: object
    positions: tuple
    offset: int
    flank: tuple
    prediction: str
    order: int


@dataclass(frozen=True, slots=True)
class Forecast:
    site: Site
    action: object
    origin: object
    field: str
    offset: int
    frame: tuple
    inputs: tuple
    rows: tuple
    outputs: tuple
    prior: tuple
    prediction: object
    gain: int
    structural: bool
    partners: tuple = ()

    @property
    def partner(self):
        bindings = {(p.offset,p.flank,p.prediction.casefold(),p.order) for p in self.partners}
        return self.partners[0] if len(bindings)==1 else None


@dataclass(frozen=True, slots=True)
class Transfer:
    forecast: Forecast
    report: object
    actual: object
    correct: bool
    updated: tuple

    @property
    def pair_correct(self):
        f = self.forecast
        p = f.partner
        if not self.correct or not p:
            return False
        other = _observe(self.report,p.offset,p.flank)
        distance = (f.offset%len(self.report.value))-(p.offset%len(self.report.value))
        return bool(other and other.casefold()==p.prediction.casefold() and distance*p.order>1)


@dataclass(frozen=True, slots=True)
class Trace:
    trials: tuple
    pending: tuple
    incomplete: tuple


def _consecutive(a,b):
    if not a or a.owner!=b.owner or a.address.end>b.address.start:
        return False
    i,u = map(int,a.address.path[-2:])
    j,v = map(int,b.address.path[-2:])
    return (j==i+1 and v==0) or (i==j and v==u+1)


def _pairs(edges,family):
    for i in range(1,len(edges)):
        a,b = edges[i-1:i+1]
        if _consecutive(a,b):
            pre = edges[i-2] if i>1 and _consecutive(edges[i-2],a) else None
            yield Episode(pre,a,b,family)


def _state(pre,action,budget):
    if not pre or 'cut' in pre.path or 'cut' in action.path:
        return ()
    observed = _words(action)
    options = []
    for r in _readings(pre,induction.partitions(pre,budget)):
        hits = _locations(observed,r.key)
        if len(hits)==1 and r.value.casefold() not in r.key:
            options.append(r)
    # A nested shorter description of the very same occurrence is
    # redundant. Disjoint participants remain separate alternatives.
    return tuple(r for r in options if not any(len(r.key)<len(t.key) and
                 _locations(t.key,r.key) for t in options))


def _frame(edge,state):
    words = _words(edge)
    positions = list(range(len(words)))
    if state:
        i, = _locations(words,state.key)
        k = i+len(state.key)
        words = words[:i]+(0,)+words[k:]
        positions[i:k] = [i]
        old = state.value.casefold()
        if words.count(old)==1:
            words = tuple(1 if x==old else x for x in words)
    return words,positions


def _align(earlier,current,left=None,right=None,*,boundaries=False):
    """Find substitutions flanking preserved intervals, in either order.

    When the surface intersection is empty, two separately grounded
    roles can anchor the ordered gaps. Such a pattern needs independent
    variation before it can be reused.
    """
    a,source = _frame(earlier,left)
    b,target = _frame(current,right)
    if a==b:
        return
    if left and tuple(x for x in a if type(x)==int)!=tuple(x for x in b if type(x)==int):
        return
    blocks = SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks()[:-1]
    kept = sum(n for _,_,n in blocks)
    bare = not any(isinstance(w,str) for i,_,n in blocks for w in a[i:i+n])
    if not kept or (bare and not (left and 1 in a and 1 in b)):
        return
    # Compare identical roles between anchors. At unaligned margins
    # compare from the nearest anchor, not from the edge of a sentence.
    pairs = set()
    frame = []
    prev = end = 0
    for i,j,n in (*blocks,(len(a),len(b),0)):
        if i>prev or j>end:
            frame.append(('gap',))
            width = min(i-prev,j-end)
            if bare or boundaries:
                # Compare both ends of each interval between grounded
                # landmarks, including the outer boundaries. Different
                # lengths leave the interior unaligned.
                if width and (width>1 or i-prev==j-end):
                    pairs.update(((prev,end),(i-1,j-1)))
            else:
                if not left:
                    width = min(1,width)
                if prev:
                    pairs.update((prev+d,end+d) for d in range(width))
                if n:
                    pairs.update((i-d-1,j-d-1) for d in range(width))
        frame.extend(a[i:i+n])
        prev,end = i+n,j+n
    slots = []
    for i,j in sorted(pairs):
        if (type(a[i])==str and type(b[j])==str and a[i] not in b and b[j] not in a
                and a.count(a[i])==b.count(b[j])==1):
            slots.append((source[i],target[j]))
    if not slots:
        return
    # Competing placements are not resolved by the held-out report.
    if any(len({p[k] for p in slots})!=len(slots) for k in (0,1)):
        return
    gain = kept-(max(len(a),len(b))-kept-len(slots))
    return tuple(frame),tuple(slots),gain,bare


def _port(ep,index):
    source,words = _words(ep.action),_words(ep.report)
    term = source[index]
    if words.count(term)!=1:
        return
    i = words.index(term)
    # A fragment of a longer repeated span is not an independently
    # observed single operand.
    if ((i and index and words[i-1]==source[index-1]) or
            (i+1<len(words) and index+1<len(source) and words[i+1]==source[index+1])):
        return
    if i<len(words)-i-1:
        return i,words[:i]
    return i-len(words),words[i+1:]


def _observe(report,offset,frame):
    words = _words(report)
    i = offset if offset>=0 else len(words)+offset
    if not 0<=i<len(words):
        return
    flank = words[:i] if offset>=0 else words[i+1:]
    if flank==frame:
        return report.value[i][0]


def _partners(f,prev,history):
    """Recover an independently mentioned participant by an earlier alignment.

    Require separate histories for the two events. Their witnesses cannot
    be recycled as two independent votes for the original transfer.
    """
    if f.field or not f.prediction or len(f.inputs)!=2:
        return ()
    action,report = f.inputs
    earlier,current = {},{}
    for ep in history:
        for e in (ep.action,ep.report):
            if e.owner==action.owner and e.address.end<=action.address.start:
                earlier[e] = None
            if (e.owner==f.action.owner and e.address.end<=f.action.address.start
                    and (e.owner!=report.owner or e.address.start>=report.address.end)):
                current[e] = None
    if prev and (prev.owner!=report.owner or prev.address.start>=report.address.end):
        current[prev] = None
    # No access to the unobserved continuation of the second episode.
    source_terms = set(_words(report))-set(_words(action))
    unavailable = set(_words(f.action)) | set(_words(report)) | set(_words(action))
    ranked = defaultdict(list)
    for a in earlier:
        if source_terms.isdisjoint(_words(a)):
            continue
        for b in current:
            alignment = _align(a,b,boundaries=True)
            if not alignment:
                continue
            pattern,pairs,gain,_ = alignment
            for i,j in pairs:
                if _words(a)[i] not in source_terms or _words(b)[j] in unavailable:
                    continue
                port = _port(Episode(None,a,report,''),i)
                if not port:
                    continue
                offset,flank = port
                distance = f.offset%len(report.value)-offset%len(report.value)
                if abs(distance)<2:
                    continue
                binding = Partner(a,b,(i,j),offset,flank,b.value[j][0],1 if distance>0 else -1)
                rank = sum(isinstance(w,str) for w in pattern),gain
                ranked[rank].append(binding)
    return tuple(ranked[max(ranked)]) if ranked else ()


def _label(output,actual,noise):
    """All aligned arguments, persistence and an unrelated observation."""
    possible = {k:v.casefold() for k,v in output if v is not None}
    possible[_NULL] = None
    value = actual.casefold() if actual else None
    if value not in possible.values():
        value = None
    row = dict(learning.contrast(possible,value,noise))
    row[_NULL] = -log(len(set(possible.values())))
    return tuple(row.items())


def _programs(site,budget):
    page = expand(site.address.revision,site,budget)
    if not page.cursor:
        return tuple((p.code,v[0]) for p,v in zip(page.programs,page.predictions)
                     if v[0] is not None)


def _training(ep,action,left,right,aligned,ports=()):
    frame,pairs,gain,bare = aligned
    targets = tuple(j for _,j in pairs)
    args = tuple(action.value[j][0] for j in targets)
    source = tuple(ep.action.value[i][0] for i,_ in pairs)
    if left:
        # A state trial requires the same oriented, bound field in the
        # earlier report. A new property cannot supply the measurement.
        if 'cut' in ep.report.path:
            return
        fixed = left.key+left.cue if not left.port else left.cue+left.key
        offset = len(fixed) if not left.port else -1-len(fixed)
        if len(ep.report.value)!=len(fixed)+1 or _observe(ep.report,offset,fixed) is None:
            return
        flank = right.key+right.cue if not right.port else right.cue+right.key
        ports = [(offset,fixed,flank)]
    for offset,source_flank,flank in ports:
        label = _observe(ep.report,offset,source_flank)
        if label is None:
            continue
        field = right.field if right else ''
        if right:
            offset = len(flank) if not right.port else -1-len(flank)
        relation = field or induction.field(flank,offset)
        key = ' '.join(right.key) if right else relation
        site = Site(frame,relation,args,(key,),(right.value if right else None,),
                    action.address,targets)
        original = replace(site,arguments=source,address=ep.action.address,
                           positions=tuple(i for i,_ in pairs),
                           targets=(' '.join(left.key) if left else relation,),
                           before=(left.value if left else None,))
        support = (left.edge,ep.action,ep.report) if left else (ep.action,ep.report)
        yield (site,field,offset,flank), (original,label,ep.family,support,gain,bare)


def _proposals(prev,action,history,budget):
    states = _state(prev,action,budget)
    roles = defaultdict(list)
    channels = defaultdict(dict)
    for ep in history:
        if ep.report.owner==action.owner and ep.report.address.end>action.address.start:
            continue
        if _words(ep.report)==_words(ep.action):
            continue
        aligned = _align(ep.action,action)
        if aligned:
            frame,pairs,_,_ = aligned
            signature = frame,tuple(j for _,j in pairs)
            roles[signature].append((ep,aligned))
            for i,_ in pairs:
                port = _port(ep,i)
                if port:
                    offset,flank = port
                    channels[signature][offset,flank,flank] = None
        if not states or not ep.context:
            continue
        if ep.report.owner==action.owner and ep.report.address.end>prev.address.start:
            continue
        for left in _state(ep.context,ep.action,budget):
            for right in states:
                if left.field!=right.field or left.key==right.key:
                    continue
                aligned = _align(ep.action,action,left,right)
                if aligned:
                    yield from _training(ep,action,left,right,aligned)
    # Once observed, a channel must also explain compatible reports
    # that did not repeat any argument. Keep those negative trials.
    for key,ports in channels.items():
        for ep,aligned in roles[key]:
            yield from _training(ep,action,None,None,aligned,ports)


def forecast(action,prev,history,budget,noise):
    groups = defaultdict(list)
    for signature,item in _proposals(prev,action,history,budget):
        groups[signature].append(item)
    ranked = defaultdict(lambda:defaultdict(list))
    incomplete = len(groups)>budget
    ordered = sorted(groups.items(),key=lambda item:-max(x[4] for x in item[1]))
    for (site,field,offset,flank),instances in ordered[:budget]:
        outputs = _programs(site,budget)
        if not outputs:
            incomplete = True
            continue
        rows,support,owners,values,arguments = {},{},set(),set(),set()
        gain = max(x[4] for x in instances)
        bare = instances[0][-1]
        for old,label,family,edges,_,_ in instances:
            if bare:
                owners.add(old.targets)
                arguments.add(tuple(v.casefold() for v in old.arguments))
                values.add(label.casefold())
            vote = _label(_programs(old,budget),label,noise)
            identity = repr((family,tuple(_words(e) for e in edges)))
            rows[identity] = family,vote,None
            support.update(dict.fromkeys(edges))
        if bare and min(map(len,(owners,values,arguments)))<2:
            continue
        codes = tuple(c for c,_ in outputs)+(_NULL,)
        prior = _mass(learning.posterior(rows,codes),codes)
        winner = learning._winner(dict(prior))
        predicted = dict(outputs).get(winner)
        f = Forecast(site,action,prev if field else None,field,offset,flank,
                     tuple(support),tuple(rows.items()),outputs,prior,predicted,gain,bare)
        # Incompatible frames at one output position compete. Distinct
        # report positions may be predicted together.
        channel = (field,site.targets) if field else ('',offset)
        ranked[channel][gain].append(f)
    selected = []
    for ranks in ranked.values():
        choices = ranks[max(ranks)]
        if len(choices)==1 and not incomplete:
            selected.extend(choices)
        else:
            selected.extend(replace(f,prediction=None) for f in choices)
    return tuple(replace(f,partners=_partners(f,prev,history)) for f in selected),incomplete


def _test(f,report,family,noise):
    actual = _observe(report,f.offset,f.frame)
    if f.field and (len(report.value)!=len(f.frame)+1 or 'cut' in report.path):
        actual = None
    updated = f.prior
    if actual is not None:
        rows = dict(f.rows)
        label = _label(f.outputs,actual,noise)
        history = (f.origin,f.action,report) if f.field else (f.action,report)
        identity = repr((family,tuple(_words(e) for e in history)))
        rows[identity] = family,label,None
        codes = tuple(c for c,_ in f.prior)
        updated = _mass(learning.posterior(rows,codes),codes)
    hit = bool(actual and f.prediction and actual.casefold()==f.prediction.casefold())
    return Transfer(f,report,actual,hit,updated)


def observe(edges,budget,noise,earlier=(),family=None,*,last_only=False):
    if noise==1 or not edges:
        return Trace((),(),())
    trials,incomplete,history = [],[],list(earlier)
    pending = ()
    for i,action in enumerate(edges):
        prev = edges[i-1] if i and _consecutive(edges[i-1],action) else None
        if prev:
            trials.extend(_test(f,action,family or action.owner,noise) for f in pending)
        pending = ()
        if not last_only or i==len(edges)-1:
            pending,short = forecast(action,prev,history,budget,noise)
            if short:
                incomplete.append(action.address)
        if prev:
            older = edges[i-2] if i>1 and _consecutive(edges[i-2],prev) else None
            history.append(Episode(older,prev,action,family or action.owner))
    return Trace(tuple(trials),pending,tuple(incomplete))


def _sources(snapshot):
    groups = defaultdict(list)
    for edge in snapshot.views['attestations']:
        groups[edge.owner].append(edge)
    for root in sorted(groups,key=lambda k:snapshot.evidence[k].sequence):
        source = snapshot.evidence[root]
        if source.channel=='exposure':
            yield tuple(groups[root]),source


def index(snapshot,noise):
    history = []
    for edges,src in _sources(snapshot):
        yield from observe(edges,src.payload[-1],noise,history,src.family).trials
        history.extend(_pairs(edges,src.family))


def preview(snapshot,exp,noise):
    history = (ep for edges,src in _sources(snapshot) for ep in _pairs(edges,src.family))
    return observe(exp.attestations,snapshot.budget,noise,history,last_only=True)


def project(q,match,exp,gaps,snapshot,noise):
    """Only a requested, anchored field can receive a conditional prediction."""
    if len(exp.attestations)<2:
        return
    trace = preview(snapshot,exp,noise)
    if trace.incomplete:
        return
    relevant = [f for f in trace.pending
                if f.field==match.relation and f.site.targets==(match.key,)]
    if len(relevant)!=1:
        return
    f, = relevant
    if {o.row.witness for o in match.options}!={f.origin}:
        return
    return conditional(q,match,exp,gaps,f,(('recurrence',),))
