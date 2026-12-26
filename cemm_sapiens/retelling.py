"""Plan short narrative answers over source-bound occurrences.

No story enters the journal by asking for a retelling.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from math import comb

from .journal import digest

def requested(view, question):
    """Only an unqualified narrative request belongs here. Retain time,
    person and place restrictions for the ordinary question compiler.
    """
    if not view.language:return False
    tokens=tuple(w for chunk in view.language.lexicon.chunks(question) for w in chunk)
    if not tokens:return False
    # The interface accepts explicit commands as well as order requests.
    # Both vocabularies are curriculum tags, not interface spellings.
    content_words=[w for w in tokens if not w.has('drop')]
    content=[w.form for w in content_words]
    if content_words and content_words[0].has('retell_command'):
        return len(content)==1 or len(content)==2 and content_words[1].has('narrative_noun')
    if not tokens[0].has('interrogative') or len(content) not in (2,4):return False
    if len(content)==4 and not content_words[-1].has('narrative_noun'):return False
    if any(w.has('sequence','before','after','ordinal','neg','negative','modal',
                 'conditional','clause_link','context_link') for w in tokens):return False
    for row in view.language.questions(question):
        if row.requested!='order' or row.operator:continue
        fields=dict(row.roles)
        if not fields and len(content)==2:return True
        _loc=str(fields.get('location','')).casefold().split()
        if (set(fields)=={'relation','location'}
                and _loc and view.language.lexicon.word(_loc[-1]).has('narrative_noun')
                and len(content)==4 and tokens[2].has('inside')):return True
    return False

@dataclass(frozen=True,slots=True)
class Scene:
    key:str
    participants:frozenset=frozenset()
    actors:frozenset=frozenset()
    predicates:frozenset=frozenset()
    depends:frozenset=frozenset()
    explanations:frozenset=frozenset()
    writes:frozenset=frozenset()
    goals:frozenset=frozenset()
    outcomes:frozenset=frozenset()
    unresolved:bool=False
    requirements:tuple=()

def protagonist(scenes):
    """A central actor recurs across incidents, not across parser alternatives."""
    records=Counter(x for s in scenes for x in s.participants)
    actors=Counter(x for s in scenes for x in s.actors)
    if not actors:return None
    ranks={x:(actors[x],records[x]) for x in actors if records[x]>1}
    best=max(ranks.values(),default=None)
    names=[x for x,r in ranks.items() if r==best]
    return names[0] if len(names)==1 else None

def choose(scenes,limit):
    """Rank whole plans. One complete motivation or change is stronger
    evidence of a plot than several isolated high-frequency participants.
    The budget counts source records even if adjacent events can be fused.
    """
    if limit<1 or not scenes:return ()
    n=min(limit,len(scenes))
    if n==len(scenes):return tuple(scenes)
    main=protagonist(scenes)
    positions={s.key:i for i,s in enumerate(scenes)}
    def rank(group):
        keys={s.key for s in group}
        links=len(set().union(*(s.explanations for s in group))&keys)
        goals=set()
        achieved=set()
        values=defaultdict(set)
        for scene in sorted(group,key=lambda s:positions[s.key]):
            achieved.update(goals&scene.outcomes)
            goals.update(scene.goals)
            for axis,x,y in scene.writes:values[axis,x].add(y)
        changes={x for (_,x),v in values.items() if len(v)>1}
        roles=Counter(x for s in group for x in s.participants)
        shared=sum(count>1 for count in roles.values())
        gaps=sum(len(s.depends-keys) for s in group)
        stranded=sum(not keys.intersection(options) for s in group for options in s.requirements)
        carried=roles[main] if main is not None else 0
        interactions=set().union(*(s.predicates for s in group))
        # Prefer a witnessed arc, then a connected account with its referents.
        return (-stranded,len(achieved)+links+bool(changes),shared+carried,
                -gaps,-sum(s.unresolved for s in group),len(interactions),
                len(values),len(roles),max(positions[s.key] for s in group))
    if comb(len(scenes),n)<=4096:
        return max(combinations(scenes,n),key=rank)
    # Bound the search on long documents. Start from the strongest
    # pair when affordable, then add the best compatible incident.
    remaining={s.key:s for s in scenes}
    chosen=[]
    if n>=2 and comb(len(scenes),2)<=4096:
        chosen.extend(max(combinations(scenes,2),key=rank))
        for s in chosen:del remaining[s.key]
    while len(chosen)<n:
        scene=max(remaining.values(),key=lambda s:rank((*chosen,s)))
        chosen.append(scene)
        del remaining[scene.key]
    return tuple(sorted(chosen,key=lambda s:positions[s.key]))

@dataclass(frozen=True,slots=True)
class Clause:
    actor:str
    signature:tuple
    subject_end:int
    predicate_start:int
    safe:bool

def fuse(left,right,first,second,connector):
    """Delete only a repeated grammatical subject. Preserve both predicates
    and their arguments, and never generate a causal connective here."""
    if not (first and second and first.safe and second.safe and
            first.actor==second.actor and first.actor and
            first.signature==second.signature and connector and
            left.endswith('.') and right.endswith('.')):return None
    if not 0<second.subject_end<=second.predicate_start<len(right):return None
    if right[second.subject_end:second.predicate_start].strip():return None
    return left[:-1]+' '+connector+' '+right[second.predicate_start:]

def _record(uid):
    return uid.removeprefix('frame:').split('.',1)[0]

def _inventory(view):
    """Only live, unmodified source spans are eligible for narration.
    Uncertain sentences are preserved intact. Their hypotheses do not
    become edges for a change, achievement, reference or causal inference.
    """
    journal={r.key:r for r in view.records if r.kind=='text'}
    rows=defaultdict(list)
    for c in view.claims:
        key=_record(c.uid)
        if key in journal:rows[key].append(c)
    writes=defaultdict(set)
    for uid,axis,x,y,_,sign,*_ in view.transitions:
        if sign>0 and view.k.relation_schema(axis).functional:writes[uid].add((axis,x,y))
    eligible={c.uid for c in view.claims if c.sign>0 and not c.interpretation
        and not c.context and c.phase in ('actual','completed','result') and
        c.tense!='future' and view._key(c) not in view.disputes}
    reasons=defaultdict(set)
    for edge in view.k.causes.values():
        cause,effect=(v.removeprefix('frame:') for v in (edge.cause,edge.effect))
        if cause in eligible and effect in eligible:
            reasons[_record(effect)].add(_record(cause))
    books={};scenes=[];incomplete=[]
    last_record=None
    for key,record in journal.items():
        previous,last_record=last_record,key
        if (not rows[key] or not view.k.check_account(key,text=record.data['text'])
            or any(view._key(c) in view.disputes for c in rows[key])):
            incomplete.append(key)
            continue
        book=books[key]=view.k.account(key)
        if not book['targets_complete']:incomplete.append(key)
        actors=set();participants=set();changes=set();goals=set()
        outcomes=set();ops=set()
        for c in rows[key]:
            if c.uid not in eligible:continue
            ports=dict(c.roles)
            actor=ports.get('actor')
            item=ports.get('item')
            if actor:actors.add(actor)
            participants.update(x for port,x in c.roles
                if port in ('actor','item','to','location','origin','instrument','companion'))
            if c.op!='state':ops.add(c.op)
            changes.update(writes[c.uid])
            if actor and item:
                if view._has(c.op,'goal','objective'):goals.add((actor,item))
                elif view._has(c.op,'receive','acquire','own_state'):outcomes.add((actor,item))
            if item and ports.get('to') and view._has(c.op,'give','transfer'):
                outcomes.add((ports['to'],item))
        deps={_record(p) for ref in book['references'] for p in ref['parents'] if _record(p)!=key}
        # A free third-person form ahead of any explicit subject needs
        # discourse context even if reference resolution failed altogether.
        requirements=[]
        if previous and _dangling(view,book):
            deps.add(previous)
            requirements.append(frozenset({previous}))
        # A pronoun can be introduced by any one compatible antecedent.
        # A direct source name may replace it when context is omitted.
        for ref in book['references']:
            _,parents=_edits(view,key,book,books,set(),eligible,only=ref)
            if parents:requirements.append(frozenset(parents))
        scenes.append(Scene(key,*map(frozenset,(participants,actors,ops,deps,reasons[key],
                                            changes,goals,outcomes)),not book['targets_complete'],tuple(requirements)))
    return scenes,journal,rows,books,incomplete,eligible

def _dangling(view,book):
    # A named subject cannot discharge an unbound object reference.
    # Repeated forms can have a live referent without a unique token link.
    for u in book['units']:
        if any(path[0]=='role' and path[2]=='item' for path in u['links']):break
        if not u['links'] and view._has(u['surface'].casefold(),'object_ref'):return True
    for u in book['units']:
        if any(link[0]=='role' and link[2]=='actor' for link in u['links']):break
        word=u['surface'].casefold()
        if (view._has(word,'pron_person','pron_object','poss_ref','pron_plural')
                and not view._has(word,'first_person')
                and not any(link[0]=='reference' for link in u['links'])):return True
    return False

def _clause(view,book,claims):
    """A generated coordination needs one unqualified assertion, one
    unambiguous initial subject and one fully witnessed predicate per side."""
    surface=[c for c in claims if c.op!='state']
    if len(surface)!=1 or not book['targets_complete'] or not view.language:return
    c=surface[0]
    if (c.interpretation or c.context or c.sign<1 or c.phase not in ('actual','completed')
            or c.tense=='future' or c.missing_roles):return
    units=book['units']
    if not units or units[-1]['surface']!='.':return
    actor=dict(c.roles).get('actor')
    if not actor or actor in view.k.collections:return
    subjects=[];heads=[]
    for i,u in enumerate(units):
        w=view.language.lexicon.word(u['surface'].casefold())
        if w.has('quote','modal','conditional','clause_link','conj','neg','negative',
                 'relative','aux','disjunction','poss_ref'):return
        for path in u['links']:
            if path[1]!=c.uid:continue
            if path[0] in ('role','reference') and path[2:]==['actor',actor]:subjects.append(i)
            if path[0]=='predicate':heads.append(i)
    if len(heads)!=1 or subjects!=[0] or heads[0]!=1:return
    if not view.k.reconstruct(c.uid)['complete']:return
    return Clause(actor,(c.phase,c.tense,c.aspect),units[0]['end'],units[1]['start'],True)

def _edits(view,key,book,books,seen,eligible,only=None):
    """When a source antecedent was omitted, name a participant using
    its unique direct name span. Never invent a new description.
    """
    edits=[];missing=set()
    for ref in ([only] if only else book['references']):
        parents=[_record(uid) for uid in ref['parents']]
        if any(p in seen or p==key for p in parents):continue
        uid=ref['uid'];x=ref['entity']
        positions=[u for u in book['units'] if ['reference',uid,ref['role'],x] in u['links']]
        alternatives={}
        if len(positions)==1 and uid in eligible and x not in view.k.collections:
            for p in ref['parents']:
                if p not in eligible or _record(p) not in books:continue
                source=books[_record(p)]
                matches=[u for u in source['units'] if any(
                    path[0]=='role' and path[1]==p and path[3]==x for path in u['links'])]
                if len(matches)!=1:continue
                hit=matches[0]
                name=hit['surface']
                if (view.language and view.language.lexicon.proper_surface(name)
                        and name==str(view.display(x))
                        and name.isalpha() and not view._has(name.casefold(),'person_ref','poss_ref',
                            'thing','place','container','food','plural_ref','object_ref')):
                    alternatives[name]=(_record(p),hit)
        if len(alternatives)!=1 or view._has(positions[0]['surface'].casefold(),
                                         'poss_ref','first_person','plural_ref','reflexive'):
            missing.update(parents);continue
        [(name,(source,hit))]=alternatives.items()
        edit=dict(start=positions[0]['start'],end=positions[0]['end'],entity=x,
                  name=name,record=source,span=[hit['start'],hit['end']])
        if edit not in edits:edits.append(edit)
    return sorted(edits,key=lambda e:e['start']),missing

def _realize(view,chosen,books,journal,rows,eligible):
    connector=None
    if view.language:
        joins=[word for word,tags in view.language.lexicon.forms.items()
               if {'conj','together','clause_link'}<=tags and not {'disjunction','contrast'}&tags]
        if len(joins)==1:connector=joins[0]
    points=[];evidence=[];missing=set();seen=set();previous=None
    for scene in chosen:
        key=scene.key;book=books[key];text=book['text'];source=journal[key]
        descriptor=_clause(view,book,rows[key])
        # Only adjacent full clauses may share a syntactic subject.
        joined=None
        if previous is not None:
            joined=fuse(points[-1],text,previous,descriptor,connector)
        edits,unresolved=_edits(view,key,book,books,seen,eligible)
        if edits or unresolved or missing:joined=None
        if _dangling(view,book):unresolved.update(scene.depends-seen)
        missing.update(unresolved)
        if joined is not None:
            points[-1]=joined
            previous=None
        else:
            for e in reversed(edits):text=text[:e['start']]+e['name']+text[e['end']:]
            points.append(text)
            previous=descriptor
        evidence.append(dict(record=key,source=source.source,span=[0,len(book['text'])],
            offset=source.data.get('offset',0),claims=list(book['claims']),point=len(points)-1,
            join=connector if joined is not None else '',edits=edits))
        seen.add(key)
    return points,evidence,sorted(missing)

def summarize(view,limit=None):
    """The budget counts original records, not generated lines. All
    positions are half-open Python character offsets in each source record.
    'verified' checks the provenance of the wording, not the truth of a source.

    With no explicit limit the budget scales with the document (half
    the eligible scenes, at least two, at most six) instead of always
    truncating to two sentences regardless of length.
    """
    scenes,journal,rows,books,gaps,eligible=_inventory(view)
    if limit is None:
        limit=min(6,max(2,(len(scenes)+1)//2)) if scenes else 2
    if type(limit) is not int or limit<1:raise ValueError('positive record limit required')
    chosen=choose(scenes,limit)
    points,proof,missing=_realize(view,chosen,books,journal,rows,eligible)
    dependencies={edit['record'] for e in proof for edit in e['edits']}
    selected=[s.key for s in chosen]
    sources=list(dict.fromkeys(r.source for k,r in journal.items()
                               if k in selected or k in dependencies))
    central=protagonist(scenes)
    arcs=trajectory(chosen)
    identities={value:view.display(value) for edge in arcs for role,value in edge.items()
                if role in ('actor','item','subject','old','new')}
    return dict(text=' '.join(points),points=points,records=selected,sources=sources,
        incomplete=gaps,missing_context=missing,limit=limit,evidence=proof,
        protagonist=view.display(central) if central else None,arcs=arcs,identities=identities,
        verified=bool(points) and _faithful(view,proof,points,journal,rows,books,eligible),
        world=view.world_hash)

def _faithful(view,proof,points,journal,rows,books,eligible):
    """Validate generated text without using the realization functions."""
    texts={k:r.data['text'] for k,r in journal.items()}
    for e in proof:
        key=e['record']
        if e['source']!=journal[key].source or e['claims']!=list(books[key]['claims']):return False
        if not view.k.check_account(key,text=texts[key]):return False
    preceding={e['record']:p['record'] for p,e in zip(proof,proof[1:])}
    def can_name(e,edit):
        x=edit['entity'];source=books[edit['record']];target=books[e['record']]
        parents={path[1] for u in source['units'] if [u['start'],u['end']]==edit['span']
                 for path in u['links'] if path[0]=='role' and path[3]==x and path[1] in eligible}
        children={path[1] for u in target['units'] if u['start']==edit['start'] and u['end']==edit['end']
                  for path in u['links'] if path[0]=='reference' and path[3]==x and path[1] in eligible}
        return any(ref['entity']==x and ref['uid'] in children and parents.intersection(ref['parents'])
                   for ref in target['references'])
    def can_join(e):
        tags=view.language.lexicon.forms.get(e['join'],set())
        if not {'clause_link','conj','together'}<=tags or tags&{'disjunction','contrast'}:return
        k=e['record']
        if k not in preceding:return
        subjects=[]
        for key in (preceding[k],k):
            events=[c for c in rows[key] if c.op!='state']
            if len(events)!=1 or events[0].uid not in eligible:return
            claim=events[0];units=books[key]['units']
            if not any(link[0] in ('role','reference') and link[1]==claim.uid and
                       link[2]=='actor' for link in units[0]['links']):return
            if not any(link[:2]==['predicate',claim.uid] for link in units[1]['links']):return
            subjects.append((dict(claim.roles)['actor'],claim.phase,claim.tense,claim.aspect))
        if subjects[0]==subjects[1]:return units[1]['start']
    return replay_text(proof,texts,can_name,can_join)==points

def verify(view,report):
    """Check the complete plan against live records, not just its text.
    Reselecting prevents an edited report from silently omitting a dependency.
    """
    if not isinstance(report,dict) or type(report.get('limit')) is not int:return False
    if report['limit']<1 or report.get('world')!=view.world_hash or not report.get('verified'):return False
    expected=summarize(view,report['limit'])
    return expected==report

def decision(view,question):
    from .decision import Decision
    if not requested(view,question):return
    report=summarize(view)
    if not report['verified']:
        return Decision('unknown',missing=('no live narrative',),route='retelling')
    program=tuple((e['record'],tuple(e['claims']),e['join']) for e in report['evidence'])
    proof=tuple((e['record'],e['source'],digest(e)) for e in report['evidence'])
    sources=tuple(report['sources'])
    spans=tuple((e['record'],e['offset'],e['offset']+e['span'][1]) for e in report['evidence'])
    return Decision('supported',report['text'],evidence=sources,positive=sources,
        missing=tuple('omitted context '+k for k in report['missing_context']),
        route='retelling',program=program,proofs=proof,spans=spans,
        plan_hash=digest([question,program]),proof_hash=digest(report),
        semantic_hash=view.semantic_hash,candidate_hash=digest(report['points']))

def verify_decision(view,question,result):
    return result.status=='supported' and decision(view,question)==result

def replay_text(proof,texts,can_name,can_join):
    """Independent, monotone reconstruction from half-open spans.
    Each substitution and coordination needs a separate semantic witness.
    An output character is either directly sourced or licensed by grammar.
    """
    points=[]
    for e in proof:
        text=texts[e['record']]
        if e['span']!=[0,len(text)]:return
        if e['join']:
            if not points or e['edits'] or not points[-1].endswith('.'):return
            boundary=can_join(e)
            if not boundary or not 0<boundary<len(text):return
            points[-1]=' '.join((points[-1][:-1],e['join'],text[boundary:]))
        else:
            cursor=0;chunks=[]
            for edit in e['edits']:
                original=texts[edit['record']]
                lo,hi=edit['span']
                if not 0<=lo<hi<=len(original) or original[lo:hi]!=edit['name']:return
                if not cursor<=edit['start']<edit['end']<=len(text) or not can_name(e,edit):return
                chunks.extend((text[cursor:edit['start']],original[lo:hi]))
                cursor=edit['end']
            points.append(''.join(chunks)+text[cursor:])
        if e['point']!=len(points)-1:return
    return points

def trajectory(scenes):
    """A minimal semantic synopsis, without attributing intent from order.
    Only declared causes and literal goal/participant matches receive edges.
    Changes are observed endpoint differences, not predicted transitions.
    """
    selected={s.key for s in scenes}
    chain=[];goals={};before={}
    for s in scenes:
        for origin in sorted(s.explanations&selected):
            chain.append(dict(kind='explanation',source=origin,target=s.key))
        for x,y in sorted(s.outcomes&goals.keys()):
            chain.append(dict(kind='goal_match',source=goals.pop((x,y)),target=s.key,actor=x,item=y))
        for pair in s.goals:goals[pair]=s.key
        snapshot=defaultdict(set)
        for relation,x,y in s.writes:snapshot[relation,x].add(y)
        for axis in sorted(snapshot):
            values=snapshot[axis]
            if len(values)!=1:
                before.pop(axis,None);continue
            value=next(iter(values))
            if axis in before and before[axis][1]!=value:
                key,old=before[axis]
                chain.append(dict(kind='change',source=key,target=s.key,
                    relation=axis[0],subject=axis[1],old=old,new=value))
            before[axis]=(s.key,value)
    return chain
