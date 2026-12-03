"""Source-owned open operation roles and scope. No lexical or causal admission.

The existing Grounder supplies the scoped tree. Local reference alternatives
are enumerated with its own binding gate; a participial property can also be
an existential patient-oriented action candidate. Scope never licenses writes.
"""
from .model import Atom, Form, Ref, Var, atom, encode, decode
from .grounding import constraints
from .reasoning import free_vars, WorkLimit
from .world import Gap
from .concepts import references, action_rule_parts
from .acquisition import surface_relation
from .relational import kind_evidence
from .language import Grounder, unresolved
from .external_learning import _source_context


def surface_bases(word):
    """Inverse regular inflection candidates (not a stem or lexical lesson)."""
    from .acquisition import regular_forms
    if not word.isalpha():return set()
    possible={word,word[:-1],word[:-2],word[:-3],word[:-4],word[:-3]+'y',word[:-3]+'e',word[:-2]+'e',word[:-4]+'ie'}
    out=set()
    for b in possible:
        if not b or not b.isalpha():continue
        forms={f for f,_ in regular_forms(b)}
        if not b.endswith('e') and not (b.endswith('y') and len(b)>1 and b[-2] not in 'aeiou'):forms.add(b+'ed')
        forms.add(b[:-1]+'ing' if b.endswith('e') and not b.endswith('ee') else b+'ing')
        if len(b)>=3 and b[-3] not in 'aeiou' and b[-2] in 'aeiou' and b[-1] not in 'aeiouwxy':
            forms.update((b+b[-1]+'ed',b+b[-1]+'ing'))
        if b.endswith('ie'):forms.add(b[:-2]+'ying')
        if word in forms:out.add(b)
    return out


def _unqualify(n):
    if isinstance(n,Atom) and n.predicate=='qualified':
        r=dict(n.roles)
        if set(r)=={'content','occurrence'} and r['occurrence'] is False:return r['content']
    return n


def scope_parts(node):
    """Return the original guard/use and its scope, not a rewritten rule."""
    root=node
    if isinstance(root,Form) and root.op=='generic':root=root.args[0]
    if isinstance(root,Form) and root.op in {'while','if'}:
        a,b=map(_unqualify,root.args)
        return (root.op,b,a) if root.op=='while' else ('if',a,b)
    if isinstance(root,Form) and root.op=='ongoing':return 'ongoing',root.args[0],None
    if isinstance(root,Atom) or isinstance(root,Form) and root.op=='exists':return 'description',root,None
    return None


def _action(node):
    if isinstance(node,Form) and node.op=='exists':node=node.args[0]
    if isinstance(node,Atom) and node.predicate=='unresolved_action':
        roles=dict(node.roles);surface=roles.pop('surface',None)
        if isinstance(surface,str) and set(roles) in ({'subject'},{'subject','object'}) and all(isinstance(v,(Ref,Var)) for v in roles.values()):
            return surface,roles
    return None


def _passive_candidate(guard):
    if not isinstance(guard,Atom) or guard.predicate!='unresolved_property':return None
    r=dict(guard.roles);surface=r.get('surface');patient=r.get('subject')
    if not isinstance(surface,str) or not surface.endswith('ed') or not isinstance(patient,Ref) or patient.sort!='kind':return None
    # A missing agent is a bound variable, not an entity introduced in the world.
    agent=Var('@open_passive_agent','entity')
    return Form('exists',(atom('unresolved_action',surface=surface,subject=agent,object=patient),),agent,Ref('entity','kind'))


def _replace(node,old,new):
    if node==old:return new
    if isinstance(node,Atom):return atom(node.predicate,**{k:_replace(v,old,new) for k,v in node.roles})
    if isinstance(node,Form):return Form(node.op,tuple(_replace(v,old,new) for v in node.args),node.var,node.domain)
    return node


def scoped_sources(world,text,gaps,group,*,limit=8):
    """Enumerate complete source-local candidates within a small branch budget.

    Any incomplete branch suppresses a preferred result. The independent
    decoder has no prior discourse witnesses. The native reader's source gap
    is still retained; this is a complementary nonlexical provider.
    """
    empty={'candidates':[],'checks':0,'exhausted':False}
    if not gaps or any(c.lexical for c in group):return empty
    tokens=Grounder(world).tokens(text);low=[w.lower() for w in tokens]
    if not (any(w in {'if','when','while'} for w in low) or any(g['reason'].startswith(('unknown_property:','unknown_action:')) for g in gaps)):return empty
    queue=[{}];seen=set();out=[];checks=0;failed=False
    while queue and checks<limit:
        bindings=queue.pop(0);key=tuple(sorted(bindings.items()))
        if key in seen:continue
        seen.add(key);checks+=1
        view=_source_context(world);view.diagnostics=False
        view._decode_scoped_operations=True;view._decode_local_bindings=bindings
        try:node,occ=Grounder(view).decode(text)
        except Gap as exc:
            span=tuple(exc.detail.get('local_span',()))
            choices=exc.detail.get('local_choices',[])
            if len(span)==2 and span[0]>=0 and span not in bindings and choices:
                queue.extend({**bindings,span:decode(r)} for r in choices)
            else:failed=True
            continue
        except (WorkLimit,ValueError,TypeError,KeyError):failed=True;continue
        if occ or view.entities or view.history or view.events or view.claims!=world.claims or free_vars(node) or not constraints(view,node):failed=True;continue
        parts=scope_parts(node)
        if parts is None:failed=True;continue
        scope,guard,result=parts
        passive=_passive_candidate(guard)
        if not _action(guard) and passive is None:failed=True;continue
        # A plain complete unknown action is already handled by M73. Do not
        # recover an unowned active root by bypassing its retained-source gate.
        if scope=='description' and passive is None:failed=True;continue
        # Preserve local result ownership; a separately introduced indefinite
        # category is not the original participant. For temporal roots that
        # cannot bind the result, keep the tree but no effect association.
        owned=bool(result is not None and not unresolved(result) and set(references(result))<=set(references(guard)) and
                   all('conditional_participant:'+r.name in view.interpretation_refs for r in references(result)))
        receipt={'scope':scope,'bindings':[{'span':list(s),'ref':encode(r)} for s,r in sorted(bindings.items())],
                 'result_bound':owned,'references':list(view.interpretation_refs)}
        out.append({**receipt,'meaning':encode(node),'reading':'property' if passive else 'action'})
        if passive is not None:
            out.append({**receipt,'meaning':encode(_replace(node,guard,passive)),'reading':'agentless_action_candidate'})
    exhausted=bool(queue)
    # If a branch was not fully decoded, retain its source gap and do not
    # present a surviving branch as exhaustive agreement.
    return {'candidates':list({(repr(x['meaning']),repr(x['bindings'])):x for x in out}.values()),
            'checks':checks,'exhausted':exhausted,'incomplete':failed}



def resolve_conditional(world,row):
    """Revalidate a previously ambiguous explicit rule using independent types.

    No score selects a candidate. Every eliminated binding needs a positive
    native proof of the incompatible person type (for `it`), or a proven
    disjoint living domain (for personal pronouns). The existing decoder and
    conditional validator must independently agree with the surviving root.
    """
    source=row.get('scoped_operation',{});cs=source.get('candidates',[])
    if source.get('exhausted') or source.get('incomplete') or len(cs)<2:return None
    if any(c['scope']!='if' or c['reading']!='action' or not c['result_bound'] or not c['bindings'] or action_rule_parts(decode(c['meaning'])) is None for c in cs):return None
    from .external_learning import open_action_source
    try:node,refs=open_action_source(world,row['text'])
    except (Gap,WorkLimit,ValueError,TypeError,KeyError):return None
    survivors=[c for c in cs if decode(c['meaning'])==node]
    if len(survivors)!=1:return None
    parts=action_rule_parts(node)
    if any('conditional_participant:'+r.name not in refs for r in references(parts[1])):return None
    if any(kind_evidence(world,r,'entity',world.step)[0] is not True for r in references(node)):return None
    excluded=[]
    for c in cs:
        if c is survivors[0]:continue
        evidence=[]
        for binding in c['bindings']:
            a,b=binding['span'];word=row['text'][a:b].casefold();ref=decode(binding['ref'])
            domain='person' if word=='it' else 'living thing'
            state,proof=kind_evidence(world,ref,domain,world.step)
            if word=='it' and state is True:
                pass
            elif word in {'he','she','him','her'} and state is False:
                known,proof=kind_evidence(world,ref,'entity',world.step)
                if known is not True:continue
            else:continue
            # The rejected reference must be constrained by an actual,
            # independently admitted taxonomy source, not a role expectation.
            owners=sorted({int(world.traces[t].input_id.rsplit(':',1)[1]) for t in proof
                           if t in world.traces and world.traces[t].input_id.startswith('hypothetical:consensus:')})
            if not owners or row['index'] in owners:continue
            evidence.append({'span':[a,b],'ref':binding['ref'],'pronoun':word,'expected':domain,'compatible':state,
                             **({'person_status':state} if word=='it' else {}),
                             'proof':list(proof),'evidence_units':owners})
        if not evidence:return None
        excluded.append({'meaning':c['meaning'],'evidence':evidence})
    return {'unit':row['index'],'meaning':encode(node),'excluded':excluded,'status':'reference_grounded'}

def open_scope_guards(rows):
    """Potentially relevant unresolved conditional guards block effect selection."""
    for row in rows:
        source=row.get('scoped_operation',{})
        for c in source.get('candidates',[]):
            parts=scope_parts(decode(c['meaning']))
            if parts and parts[0]=='if' and (a:=_action(parts[1])):
                yield row['index'],*a
        # If the source explicitly identifies a conditional but its search
        # was truncated, a known unresolved action surface can still veto
        # selection. Unknown syntax with no identifiable action stays open.
        if (source.get('exhausted') or source.get('incomplete')) and 'if' in row['text'].casefold().replace(',',' ').split():
            for g in row['gaps']:
                if g['reason'].startswith('unknown_action:'):
                    yield row['index'],g['reason'].split(':',1)[1],None


def project_scopes(rows,consensus,*,limit):
    """Connect open scope alternatives to other source-owned action handles.

    Matches are typed candidate links only. Temporal links, existential agents
    and ambiguous effect bearers do not become conditional transition models.
    """
    world=consensus['closed_world'];out=[];checks=0;exhausted=False
    sources=[]
    verified={d['unit']:d for d in consensus['operation_dependencies'] if d['status']=='partial_operation_model' and 'reference_resolution' in d}
    for row in rows:
        node=decode(row['open_operation']) if 'open_operation' in row else decode(verified[row['index']]['meaning']) if row['index'] in verified else None
        if node is None:continue
        parts=action_rule_parts(node);guard=parts[0] if parts else node
        if (a:=_action(guard)):sources.append((row['index'],*a))
    for row in rows:
        source=row.get('scoped_operation')
        if not source:continue
        entry={'unit':row['index'],'status':'open_scope','source_complete':False,'causal_rule':False,'checks':source['checks'],
               'incomplete':source.get('incomplete',False),'exhausted':source['exhausted'],'alternatives':[]}
        out.append(entry)
        for c in source['candidates']:
            scope,guard,result=scope_parts(decode(c['meaning']));a=_action(guard)
            alt={**c,'surface':a[0] if a else dict(guard.roles)['surface'],'roles':encode(a[1]) if a else {},'links':[]}
            if a and not source['exhausted'] and not source.get('incomplete'):
                for unit,surface,expected in sources:
                    if unit==row['index']:continue
                    if checks>=limit:exhausted=True;break
                    checks+=1;link=surface_relation(world,a[0],surface,extended=True)
                    if not link or set(a[1])!=set(expected):continue
                    role_evidence=[]
                    for k,ref in a[1].items():
                        if isinstance(ref,Var):role_evidence.append({'role':k,'status':'unbound','candidate_type':encode(expected[k]),'proof':[]});continue
                        state,proof=kind_evidence(world,ref,expected[k].name,world.step)
                        if state is False or state is None and ref!=expected[k]:break
                        role_evidence.append({'role':k,'status':'supported' if state is True else 'same_handle_open','proof':list(proof)})
                    else:alt['links'].append({'unit':unit,'surface_match':link['relation'],'surface_relation':link,'role_evidence':role_evidence,'shared_sense':'hypothesis'})
            entry['alternatives'].append(alt)
        if len(entry['alternatives'])>1:entry['status']='competing_scoped_meanings'
        elif entry['alternatives'] and entry['alternatives'][0]['scope']=='while':entry['status']='temporal_association'
        elif entry['alternatives'] and entry['alternatives'][0]['scope']=='ongoing':entry['status']='ongoing_operation'
        if source['exhausted'] or source.get('incomplete'):entry['status']='scope_search_incomplete'
        if row['index'] in verified:
            entry['status']='reference_grounded_model'
            entry['reference_resolution']=verified[row['index']]['reference_resolution']

    if exhausted:
        for entry in out:
            for alt in entry['alternatives']:alt['links']=[]
            entry['status']='scope_link_budget'
    return {'scoped_operation_dependencies':out,'scope_link_checks':checks,'scope_link_budget_exhausted':exhausted}
