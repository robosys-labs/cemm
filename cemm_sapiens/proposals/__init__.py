"""Optional extractive proposals. Never emit an assertion or change a proof."""
from dataclasses import replace

from ..journal import digest

_NEGATIVE = frozenset("""
    not never no none neither nor nothing nobody nowhere without cannot denied denies deny
""".split())
_UNCERTAIN = _NEGATIVE | frozenset("""
    if unless whether suppose assuming imagine would could might may should will
    maybe perhaps allegedly reportedly planned intended tried attempted
    wanted wants claims claimed said reported says either or
    failed refused prevented instead except shall supposed
""".split())


def _unsafe(forms, flags=_UNCERTAIN):
    return any(w in flags or w.endswith("n't") for w in forms)


def _compatible(claims, program):
    """Respect bound roles in each compiled reading, including reversed events."""
    if not program:
        return True
    for plan in program:
        events = [p for p in plan if p[0] == 'event']
        # A contiguous text interval cannot stand in for a derived state,
        # comparison, or join across different events.
        unresolved = any(p[0] == 'denotes' for p in plan)
        if unresolved and not events and all(p[0] in ('denotes', 'state') for p in plan):
            return True
        if len(events) != 1 or any(p[0] not in ('event', 'role', 'denotes') for p in plan):
            continue
        _, event, op = events[0]
        roles = [(p[2], p[3]) for p in plan if p[0] == 'role' and p[1] == event]
        if not any(value == '?answer' for _, value in roles):
            continue
        matching = [c for c in claims if c.op == op]
        # An unresolved description is not a bound role. Recover an excerpt
        # from such prose only if there is no conflicting concrete argument.
        # A var-only reading (e.g. a defeasible fallback whose operator
        # never occurs) likewise imposes no concrete port constraint.
        if not matching and all(str(v).startswith('?') for _, v in roles):
            return True
        for claim in matching:
            actual = dict(claim.roles)
            if all(role in actual and (str(value).startswith('?') or actual[role] == value)
                   for role, value in roles):
                return True
    return False


def _eligible(view, question, decision):
    """Filter at report granularity before computing any contextual feature."""
    from .alignment import qwords, key
    from .prose import scan, tag, question_type

    q = qwords(question)
    kind = question_type(q)
    if not kind or _unsafe(q) or '?' in question.rstrip().removesuffix('?'):
        return ()
    names = {key(w.casefold()) for a, _, w in scan(question) if a and w[0].isupper()
             and tag(w.casefold()) >= 13}
    anchors = {key(w) for w in q if tag(w) >= 13}
    if not anchors or any(len(view.resolve(w, loose=False)) > 1 for w in q):
        return ()
    blocked = {uid.partition('.')[0] for uid, reason, *_ in view.blocked
               if reason != 'no grounded clause'}
    claims = {}
    for c in view.claims:
        rid = c.uid.partition('.')[0]
        if c.context or c.sign <= 0 or c.phase not in ('actual', 'completed', 'result'):
            blocked.add(rid)
        claims.setdefault(rid, []).append(c)
    location = kind == 3 or any(p[:2] == ('state', 'location')
                                for plan in decision.program for p in plan)
    rows = []
    patterns = {}
    for record in view.records:
        if record.kind != 'text' or record.key in blocked or record.key in view.conditionals:
            continue
        if not _compatible(claims.get(record.key, ()), decision.program):
            continue
        data = record.data
        raw = data['text']
        forms = qwords(raw)
        if '?' in raw or _unsafe(forms):
            continue
        terms = set(map(key, forms))
        if not names <= terms or len(anchors & terms) < min(2, len(anchors)):
            continue
        if location and not set(forms).intersection(
                {'in','on','at','to','from','near','by','inside','outside','into','within',
                 'under','over','between','beside','around','through','along','across'}):
            continue
        # Different fillers in otherwise indistinguishable reports require
        # a clarification. Journal order must never choose between sources.
        pattern = tuple(w if key(w) in anchors or tag(w) < 13 else None for w in forms)
        if patterns.setdefault(pattern, forms) != forms:
            return ()
        rows.append((record, data))
    return rows


def _reversed(claims, program):
    """A participant known to occupy a different port is not interchangeable."""
    for plan in program:
        for term in plan:
            if term[0] != 'event':
                continue
            _, event, op = term
            fixed = [(p[2], p[3]) for p in plan if p[0] == 'role' and p[1] == event
                     and not str(p[3]).startswith('?')]
            actual = [dict(c.roles) for c in claims if c.op == op]
            if actual and all(any(value in row.values() and row.get(role) != value
                                  for role, value in fixed) for row in actual):
                return True
    return False


def _retrievable(view, question, decision):
    """Keep full active prose for U5 features, excluding denied or reversed reports."""
    from .alignment import qwords
    from .prose import question_type

    forms = qwords(question)
    if _unsafe(forms, _NEGATIVE) or not (question_type(forms) or '___' in question):
        return ()
    claims = {}
    for c in view.claims:
        claims.setdefault(c.uid.partition('.')[0], []).append(c)
    rows = []
    for record in view.records:
        if record.kind != 'text' or record.key in view.conditionals:
            continue
        group = claims.get(record.key, ())
        if any(c.context.startswith('when ') for c in group):
            continue
        if any(c.sign <= 0 for c in group) or _reversed(group, decision.program):
            continue
        data = record.data
        raw = data['text']
        if not raw.rstrip().endswith('?') and not _unsafe(qwords(raw), _NEGATIVE | {'if','unless'}):
            rows.append((record, data))
    return rows


def retrieve(view,question,decision):
    """Show a broad source excerpt from the active reconstruction."""
    return _excerpt(view,question,decision,_retrievable,'retrieval')

def propose(view,question,decision):
    """Show an excerpt only where suitable for a direct tentative reply."""
    return _excerpt(view,question,decision,_eligible,'ranked')

def _excerpt_projections(view,question,decision):
    """Lazy presentation-only span projections for predict/retrieve.

    Native decide/estimate/reasoning never call this: it is reachable only
    through the explicitly opt-in proposals endpoints, which label results
    tentative/retrieval rather than supported.
    """
    from ..situation import key
    spans,_=span_evidence(view,question)
    if not spans:return ()
    qterms={view._lemma(key(w)) for w in question.split() if key(w)}
    cover=float(getattr(decision,'coverage',0.) or 0.)
    projected=[]
    for value,src,(rid,start,end),likelihood in spans:
        vocab=view.source_vocabulary.get(rid,set())
        common=len(qterms&vocab)/max(1,len(qterms)) if qterms else 0.
        contexts=view.open_scope.get(rid,())
        if contexts and all(x!='actual' for x in contexts):
            continue
        weight=likelihood*common*(1.+cover)/2.
        if weight>0:
            projected.append((value,rid,start,end,likelihood,weight))
    return tuple(projected)


def _excerpt(view,question,decision,presentation,route):
    # These are output policies over the same stored lattice. Neither can
    # recompile a question, discard a hypothesis or change comprehension.
    if (decision.status!='unknown' or decision.value is not None or
            decision.alternatives or decision.evidence or decision.truncated or
            decision.positive or decision.negative or decision.proofs or
            not decision.reasoning or 'ordinal out of range' in decision.missing or
            not isinstance(question,str) or not question.strip() or
            decision.semantic_hash and decision.semantic_hash!=view.semantic_hash or
            view.disputes or any(r.branch for r in view.records)):
        return decision
    sources={r.key:r.source for r,_ in presentation(view,question.strip(),decision)}
    if not sources:return decision
    projections=_excerpt_projections(view,question.strip(),decision)
    # A bare year is insufficient to explain a requested relation.
    if route=='ranked' and projections and str(projections[0][0]).isdigit() and not decision.program:
        return decision
    seen={}
    for value,rid,start,end,likelihood,weight in projections:
        if rid not in sources or weight<=0:continue
        seen.setdefault(value.casefold(),(value,sources[rid],(rid,start,end),weight))
    ranked=sorted(seen.values(),key=lambda c:-c[-1])
    if not ranked or len(ranked)>1 and ranked[0][-1]==ranked[1][-1]:return decision
    value,source,span,_=ranked[0]
    return replace(decision,status='tentative',value=value,route=route,
                   evidence=(source,),spans=(span,),alternatives=tuple(c[0] for c in ranked[:5]),
                   candidate_hash=digest((route,question,ranked)),proofs=(),proof_hash='',probabilities=())

def span_evidence(view,question):
    """Supply the live source lattice without excluding structurally open records."""
    try:
        import numpy as np
    except ModuleNotFoundError:return (),False
    from .decoder import logits
    from .prose import words,cut_features
    from .alignment import domain
    rows=[r for r in view.records if r.kind=='text']
    if not rows:return (),False
    ws=words([dict(id=i,raw=r.data['text'],meta=dict(start=r.data['offset']))
              for i,r in enumerate(rows)])
    if not ws:return (),False
    l,r,features,_,_,contact=cut_features(ws,question)
    if not len(l) or not contact.any():return (),False
    alignment=domain(ws,question,l,r,contact)
    raw=logits(features)
    # A type cue adds evidence. Its absence never erases the interval.
    scores=np.exp(raw-np.max(raw))*(1.+alignment.mask.astype(float))
    scores/=max(float(scores.max()),1.e-20)
    out={}
    for j in np.argsort(-scores,kind='stable'):
        a,b=ws[l[j]],ws[r[j]]
        if a.site!=b.site:continue
        rec=rows[a.site];data=rec.data;offset=data['offset']
        label=data['text'][a.start-offset:b.end-offset]
        address=(rec.key,a.start,b.end)
        out.setdefault(address,(label,rec.source,address,float(scores[j])))
        if len(out)>=view.k.beam:return tuple(out.values()),len(scores)>len(out)
    return tuple(out.values()),False
