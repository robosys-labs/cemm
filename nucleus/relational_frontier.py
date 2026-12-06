"""Source-owned relational completion and episode-local inflection hypotheses.

A native relation's incomplete supplement must not make the lexical prefix
win as a different predicate. Number morphology supplies a provisional
concept handle only with separately owned grammatical evidence; never a
persistent alias, subtype, cardinality, or exact semantic equivalence.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, atom, encode
from .grounding import atoms, constraints, resolve
from .language import Grounder, PRONOUN, ARTICLE, BE, HAVE, AUX, FUNCTION_WORDS, unresolved
from .reasoning import free_vars, WorkLimit
from .meaning_graph import Choice, mention_refs
from .concept_frontier import positive
from .source_review import describe, full
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)
DEICTIC=PRONOUN|{'my','your','his','its','our','their','this','these','those','here','there','then'}


def supplement_relation(world,text,group,*,limit=8):
    """Recover a native relational matrix with an open separate utterance.

    Only a trailing action-led parenthetical, not a generic parenthesis or
    adjective, qualifies. Both the independent strict matrix and the full
    partial native composition must agree. No projection through modality,
    attribution, disjunction, negation, or reference guess.
    """
    info={'status':'not_applicable','checks':0}
    if world.chronological or limit<2 or len(group)>limit or any(full(c) for c in group) or any(c.occurrence or not c.lexical or c.scope_open or c.bindings for c in group):return group,info
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    if not 5<=len(ts)<=96 or low.count('(')!=1 or low.count(')')!=1 or low[-1]!=')' or text.rstrip().endswith(('?','!')):return group,info
    i=low.index('(');base=ts[:i];aside=low[i+1:-1]
    if len(base)<3 or not aside or set(low[:i])&DEICTIC:return group,info
    # A separate action-led utterance may have unresolved addressee/objects;
    # unlike a nominal restriction it has no syntactic matrix argument slot.
    # Restrict to imperative-like native action forms, not past/inflected forms.
    frame=world.seed['frames'].get(world.forms.get(aside[0],''),{})
    if not frame or frame.get('stative') or not frame.get('forms') or aside[0]!=frame['forms'][0]:return group,info
    blocked=set(world.seed['modal_forms'])|{'not','no','never','if','unless','or','but','although','though','except','only','perhaps','maybe','possibly','according','fiction','fictional','story','dream','pretend','hypothetical','imagine','suppose','question','?','!',';','"','“','”'}
    if set(low)&blocked:return group,info
    info['checks']+=1
    try:
        matrix=describe(world,text,base)
        spec=world.seed['frames'].get(matrix.predicate,{}) if isinstance(matrix,Atom) else {}
        if not spec.get('stative') or not spec.get('concept_roles') or spec.get('effects'):return group,info
        roles=dict(matrix.roles);owner=roles.get('subject')
        if not isinstance(owner,Ref) or owner.sort!='kind':return group,info
        if any(not isinstance(v,Ref) or v.sort!='kind' for v in roles.values()):return group,info
        base_spans={(t.start,t.end) for t in base}
        # Only displaced incomplete prefix categories owned by this subject;
        # a distinct relation or a complete competitor must remain open.
        for c in group:
            if not c.deferred or not isinstance(c.node,Atom) or c.node.predicate!='isa' or dict(c.node.roles).get('subject')!=owner or not set(c.selected)<=base_spans:return group,info
        trial=world.fork();trial.diagnostics=False;trial.continuous_partial=True
        info['checks']+=1
        node,occ=Grounder(trial).decode_words(ts,text);node=resolve(trial,node,occurrence=occ)
        if occ or free_vars(node) or not constraints(trial,node) or trial.entities!=world.entities or trial.events!=world.events or trial.history!=world.history or trial.claims!=world.claims:return group,info
        roots=list(positive(node));holes=[n for n in roots if isinstance(n,Atom) and n.predicate=='unresolved_fragment' and dict(n.roles).get('reason')=='parenthetical_content']
        if len(holes)!=1 or [n for n in roots if n not in holes]!=[matrix]:return group,info
        if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(node)):return group,info
        deferred=((ts[i].start,ts[-1].end),)
        info.update(status='native_relation_with_open_supplement',meaning=encode(matrix),deferred=deferred,displaced=[encode(c.node) for c in group])
        return (Choice(node,False,3.+len(ts)*.55,True,text,tuple((t.start,t.end) for t in ts),deferred,False,'native_relational_supplement',anchors=(owner,)),),info
    except ERRORS as exc:info['failure']=str(exc);return group,info


def _number_evidence(token_rows,label,unit):
    """Bounded grammatical plurality evidence from a distinct clause.

    Explicit present/past plural agreement or a reciprocal argument following
    one predicate token supplies number, not the truth of that predicate.
    A clause with other participants before the reciprocal does not qualify.
    """
    words=label.split();width=len(words);out=[]
    for index,ts,low in token_rows:
        if index==unit:continue
        if len(ts)>96:continue
        for j in range(len(ts)-width):
            if low[j:j+width]!=words or any(str(t)!=str(t).casefold() for t in ts[j:j+width] if t is not ts[0]):continue
            # Own a complete clause-initial nominal, optionally definite.
            start=j-1 if j and low[j-1]=='the' else j
            if start and low[start-1] not in {',',';'}:continue
            tail=low[j+width:]
            if not tail:continue
            form=None
            if tail[0] in {'are','were'}:form='plural_agreement'
            elif len(tail)>=4 and tail[0].isalpha() and tail[0] not in BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS and tail[1] in {'on','onto','with','to','against','from','beside','near','through','around','at','over','under'} and tail[2:4] in (['one','another'],['each','other']) and (len(tail)==4 or tail[4] in {',',';'}):form='reciprocal_subject'
            if form:out.append({'unit':index,'span':(ts[j].start,ts[j+width-1].end),'cue':form})
    return out


def refine_identities(world,groups,rows,*,limit=128):
    """Project provisional singular *kind* handles, not concrete witnesses.

    Source must own the exact unregistered plural phrase in a positive direct
    concept-role relation. An independent grammatical cue supports productive
    regular inflection, but not full lemma certainty. Preserve the original
    relation and keep the projection open; don't globally rename anything.
    """
    info={'checks':0,'exhausted':False,'hypotheses':[]}
    if world.chronological or len(rows)>32:return groups,info
    out=list(groups);receipts=info['hypotheses'];g=Grounder(world);token_rows=[]
    for row in rows:
        ts=g.tokens(row['text']);token_rows.append((row['index'],ts,[str(t).casefold() for t in ts]))
    registered=set(world.seed['kinds'])|set(world.learned_kinds)|{r.name for r in world.kind_edges()}
    for i,group in enumerate(groups):
        if not group or len(group)>8 or any(not full(c) or c.bindings for c in group) or len({c.node for c in group})!=1:continue
        c=group[0];n=c.node
        spec=world.seed['frames'].get(n.predicate,{}) if isinstance(n,Atom) else {}
        if not spec.get('stative') or not spec.get('concept_roles') or spec.get('effects'):continue
        ts=g.tokens(c.source);low=[str(t).casefold() for t in ts];selected=set(c.selected)
        if selected!={(t.start,t.end) for t in ts}:continue
        additions=[];deferred=[]
        for role,value in n.roles:
            if role not in spec['concept_roles'] or not isinstance(value,Ref) or value.sort!='kind' or value.name in registered:continue
            words=value.name.split();head=words[-1];stem=g.singular(head)
            # Known/exact names, plural-only words with recognized stems,
            # irregular and ambiguous orthographic endings stay untouched.
            if len(words)<2 or head in registered or stem in registered or head in world.forms or stem in world.forms or stem==head or head!=stem+'s' or len(stem)<4 or head.endswith(('ss','us','is','ies','ses','xes','zes','ches','shes','ics')):continue
            if any(not w.isalpha() or w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN or w in world.seed['non_head_modifiers'] for w in words):continue
            matches=[j for j in range(len(ts)-len(words)+1) if low[j:j+len(words)]==words]
            if len(matches)!=1:continue
            j=matches[0];span=(ts[j].start,ts[j+len(words)-1].end)
            if j and low[j-1] in ARTICLE or any(str(t)!=str(t).casefold() for t in ts[j:j+len(words)]):continue
            if info['checks']>=limit:return groups,{'checks':info['checks'],'exhausted':True,'hypotheses':[]}
            info['checks']+=1;evidence=_number_evidence(token_rows,value.name,i)
            if not evidence:continue
            identity=Ref(' '.join(words[:-1]+[stem]),'kind');q=atom(n.predicate,**{**dict(n.roles),role:identity})
            if not constraints(world,q):continue
            additions.append(q);deferred.append(span)
            receipts.append({'unit':i,'role':role,'original':encode(value),'hypothesis':encode(identity),'meaning':encode(q),'source_span':span,'evidence':evidence,'status':'provisional_inflection','closed':False})
        if additions:
            out[i]=tuple(replace(c,node=Form('and',(c.node,*additions)),deferred=tuple(dict.fromkeys((*c.deferred,*deferred))),anchors=mention_refs(c)) for c in group)
    return out,info
