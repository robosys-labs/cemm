"""Nonasserting semantic-obligation diagnostics over the native meaning view.

The denominator is explicit: one predicate and one obligation per owned role,
plus each retained open attachment. Scope and binders are preserved, not counted
as extra recognized words. Ratios describe these native obligations, never a
human comprehension probability or fidelity to arbitrary external prose.
"""
from copy import copy
from .model import Atom, Form, Ref, Var, Number, atom, encode, decode
from .world import Gap


def _policy(threshold, central_policy):
    if isinstance(threshold,bool) or not isinstance(threshold,(int,float)) or not 0<=threshold<=1:
        raise Gap('invalid_grounding_threshold')
    if central_policy not in {'either','both'}:raise Gap('invalid_central_grounding_policy')


def _predicate_known(world,node):
    if not isinstance(node,Atom) or node.predicate.startswith('unresolved_'):return False
    from .native_contracts import operator_shape, builtin_literal_problem
    if not operator_shape(world,node)['valid'] or builtin_literal_problem(node):return False
    roles=dict(node.roles)
    if node.predicate=='state':
        slots=set(world.seed.get('dimensions',{}))|set(world.seed.get('property_units',{}))
        slots.update(value[0] for value in world.seed.get('properties',{}).values() if isinstance(value,list) and value)
        return set(roles)=={'subject','dimension','value'} and roles['dimension'] in slots
    return True


def meaningful_native_query(world,node):
    """Known-relation tier; useful role bindings have a separate report tier."""
    if isinstance(node,Form):return all(meaningful_native_query(world,child) for child in node.args)
    if not isinstance(node,Atom):return False
    roles=dict(node.roles)
    if node.predicate=='described_part':return meaningful_native_query(world,roles.get('content'))
    if node.predicate=='qualified':
        return roles.get('occurrence') is False and meaningful_native_query(world,roles.get('content'))
    if node.predicate in {'marked_argument','member'} or node.predicate.startswith('unresolved_'):return False
    return _predicate_known(world,node)


def _role_queries(node):
    """Probe owned participants without promoting an unresolved action sense.

    Reuse the native action adapter and keep its exact context. This discovers
    binding queries, never accepts equality with an unchanged opaque root.
    Other scoped forms remain outside this bounded discovery path.
    """
    if not isinstance(node,Atom):return ()
    from .concepts import guarded_action_view,open_description_parts
    fields=dict(node.roles)
    if node.predicate=='described_part':
        content=fields.get('content');view=guarded_action_view(content,instances=True);queries=[]
        for query,role in _role_queries(content):
            # A projected passive/structured core already has its actual
            # owner guard. Drop only the adapter's redundant self-core guard;
            # real inner wrappers and their open obligations stay intact.
            if (view is not None and view['core']==content and isinstance(query,Atom)
                    and query.predicate=='described_part' and dict(query.roles)['context']==content):
                query=dict(query.roles)['content']
            queries.append((atom('described_part',content=query,context=fields['context']),role))
        return tuple(queries)
    if node.predicate=='qualified' and fields.get('occurrence') is False and set(fields)=={'content','occurrence'}:
        return tuple((atom('qualified',content=query,occurrence=False),role)
                     for query,role in _role_queries(fields['content']))
    view=guarded_action_view(node,instances=True)
    if view is None:
        info=open_description_parts(node)
        if info is None:return ()
        view={'core':node,'action':info,'context_guard':None}
    core=view['core'];roles=dict(core.roles);queries=[]
    for role,value in view['action'][1].items():
        if isinstance(value,Ref):sort=value.sort
        elif isinstance(value,(Atom,Form)):sort='meaning'
        else:continue
        query=atom(core.predicate,**{**roles,role:Var('bound_'+role,sort)})
        if view['context_guard'] is not None:
            query=atom('described_part',content=query,context=view['context_guard'])
        queries.append((query,role))
    return tuple(queries)


def _selected_role_variables(node,binding=None):
    """Only owned operand slots count; surface/metadata wildcards are not use."""
    while isinstance(node,Atom) and node.predicate in {'described_part','qualified'}:
        roles=dict(node.roles)
        if node.predicate=='qualified' and roles.get('occurrence') is not False:return ()
        node=roles.get('content')
    from .concepts import open_description_parts
    info=open_description_parts(node,variables=True)
    if info is None and isinstance(node,Atom):
        # A query may select source positions inside an otherwise complete
        # pending operand. Reporting can name its top-level selector, but use
        # requires the actual binding to close every nonselected operand.
        # Keep the original surface and scalar fields; never turn a surface
        # wildcard into a declared action through its returned binding.
        from .reasoning import free_vars,substitute
        fields={}
        for role,value in node.roles:
            if isinstance(value,(Atom,Form)):
                if binding is None:value=Var('@role_shape:'+role,'meaning')
                else:
                    assigned={var:decode(binding[var.name]) for var in free_vars(value) if var.name in binding}
                    try:value=substitute(value,assigned) if assigned else value
                    except (TypeError,ValueError):return ()
            fields[role]=value
        info=open_description_parts(atom(node.predicate,**fields),variables=True)
    participants={'subject','object','patient','agent','recipient','instrument','attachment'}
    return tuple((role,value) for role,value in node.roles
                 if role in participants and isinstance(value,Var)) if info else ()


def _role_binding_use(value,query):
    if value is None or value.get('status')!='supported' or value.get('dependency_conflicts'):return False
    def bound_operand(role,variable,binding):
        if variable.name not in binding:return False
        operand=decode(binding[variable.name])
        if role!='attachment':return isinstance(operand,(Ref,Atom,Form,Number))
        # A marked argument is useful as a complete owned operand even when
        # its value remains open. A label, head guess or bare metadata value
        # cannot stand in for the marker and its actual native argument.
        if not isinstance(operand,Atom) or operand.predicate!='marked_argument':return False
        fields=dict(operand.roles)
        from .reasoning import free_vars
        return (set(fields)=={'marker','value'} and isinstance(fields['marker'],str)
                and bool(fields['marker'].strip()) and isinstance(fields['value'],(Ref,Atom,Form,Number))
                and not free_vars(operand))
    for binding in value.get('bindings',()):
        variables=_selected_role_variables(query,binding)
        if variables and all(bound_operand(role,variable,binding) for role,variable in variables):return True
    return False


def _assertion_sources(answer,binding=None):
    """Exclude asserting premises, not independent reference descriptions.

    Answer traces also expand interpretation links. Those links remain in the
    proof and in operand-dependency checks, but do not turn an earlier type
    description into the source asserting this relationship. Missing ownership
    provenance keeps the conservative whole-trace exclusion.
    """
    if not answer:return set()
    if binding is not None:
        answer=next((row for row in answer.get('binding_results',())
                     if row['status']=='supported' and row['binding']==binding),answer)
    trace=answer.get('trace',{})
    fallback={row['input'] for row in trace.values()}
    projections=answer.get('projection',{})
    if not projections:return fallback
    sources={owner['source'] for row in projections.values()
             for owner in (row.get('ownership',{}),row.get('ownership',{}).get('model',{}))
             if owner.get('source') is not None}
    pending=[];seen=set()
    for row in projections.values():
        # Owned active projections also carry independent guard/reference
        # traces as dependencies. Their exact source owner asserts the
        # selected relationship; auxiliary evidence does not assert it.
        # _Evidence still rejects any operand path depending on that owner.
        if row.get('ownership',{}).get('source') is not None:continue
        dependencies=row.get('dependencies')
        if dependencies is None:return fallback|sources
        pending.extend(dependencies)
    while pending:
        key=pending.pop()
        if key in seen:continue
        seen.add(key);row=trace.get(key)
        if row is None:return fallback|sources
        sources.add(row['input']);pending.extend(row.get('dependencies',()))
    return sources or fallback


def _taxonomy_queries(world,node):
    """Existing owned classification consequences, not new taxonomy facts."""
    if not isinstance(node,Atom):return ()
    fields=dict(node.roles)
    if node.predicate=='described_part':
        if isinstance(fields.get('context'),Atom) and fields['context'].predicate=='unresolved_nominal':
            # A hypothesized nominal head is not an independently grounded
            # category. Its ancestors must not turn that guess into a new
            # qualifying derived relation by changing the denominator.
            return ()
        return tuple(atom('described_part',content=query,context=fields['context'])
                     for query in _taxonomy_queries(world,fields.get('content')))
    if node.predicate=='qualified' and fields.get('occurrence') is False and set(fields)=={'content','occurrence'}:
        return tuple(atom('qualified',content=query,occurrence=False)
                     for query in _taxonomy_queries(world,fields['content']))
    if node.predicate!='isa' or set(fields)!={'subject','kind'} or not isinstance(fields['kind'],Ref):return ()
    return tuple(atom('isa',subject=fields['subject'],kind=parent)
                 for parent in sorted(world.type_paths(fields['kind']),key=lambda ref:(ref.sort,ref.name))
                 if parent!=fields['kind'])


class _Evidence:
    """Reuse the native taxonomy, filtering source dependencies per target."""
    def __init__(self,world):
        self.world=world;self.graph=world.kind_edges();self.views={};self.sources={}

    def trace_sources(self,trace,seen=()):
        if trace in self.sources:return self.sources[trace]
        if trace in seen:return frozenset()
        value=self.world.traces.get(trace)
        if value is None:return frozenset()
        result={value.input_id}
        for dependency in value.dependencies:
            result.update(self.trace_sources(dependency,(*seen,trace)))
        for marker in value.interpretation:
            for prefix in ('designation:','concept_reference:','meaning_reference:','concept_constituent:'):
                if marker.startswith(prefix):result.update(self.trace_sources(marker[len(prefix):],(*seen,trace)))
        self.sources[trace]=frozenset(result);return self.sources[trace]

    def view(self,exclude):
        key=frozenset(exclude)
        if key not in self.views:
            def allowed(trace):return not self.trace_sources(trace).intersection(key)
            graph={ref:[(parent,deps) for parent,deps in rows
                        if all(allowed(dep) for dep in (deps if isinstance(deps,tuple) else (deps,)))]
                   for ref,rows in self.graph.items()}
            view=copy(self.world)
            view.assertions=[row for row in self.world.assertions if allowed(row[2])]
            self.views[key]=(view,graph)
        return self.views[key]

    def operand(self,value,exclude,domains,depth=0):
        world=self.world
        if depth>16:return False,[],[],'operand_depth_limit'
        if isinstance(value,Var):
            domain=domains.get(value)
            return self.operand(domain,exclude,{},depth+1) if domain is not None else (False,[],[],'unbound_or_unknown_domain')
        if isinstance(value,Ref):
            if value.sort=='kind' and value.name in world.seed['kinds']:
                return True,[{'kind':value.name,'basis':'native_kind'}],[],'grounded'
            from .transitions import state_value
            for dimension,spec in world.seed.get('dimensions',{}).items():
                if spec.get('type')!='enum' or spec.get('sort')!=value.sort:continue
                try:state_value(world.seed,dimension,value)
                except Gap:continue
                return True,[{'basis':'native_state_value','dimension':dimension}],[],'grounded'
            view,graph=self.view(exclude)
            from .relational import kind_evidence
            paths=world.type_paths(value,graph=graph)
            for parent,deps in sorted(paths.items(),key=lambda row:(len(row[1]),row[0].name)):
                if parent.name not in world.seed['kinds']:continue
                state,evidence=kind_evidence(view,value,parent.name,world.step,graph=graph)
                if state is True:
                    return True,[{'kind':parent.name,'basis':'independent_native_type'}],list(evidence),'grounded_part'
            return False,[],[],'unknown_or_disputed_identity'
        if isinstance(value,Number):
            from .quantities import quantity_unit
            known=quantity_unit(value) is not None
            return known,([{'basis':'native_quantity','unit':value.unit}] if known else []),[],('grounded' if known else 'unknown_unit')
        if isinstance(value,bool):return True,[{'basis':'boolean_literal'}],[],'grounded'
        if isinstance(value,Atom):
            if value.predicate.startswith('unresolved_') or value.predicate=='marked_argument':
                return False,[],[],'unresolved_operand'
            if _predicate_known(world,value):
                return True,[{'basis':'explicit_native_relation','predicate':value.predicate}],[],'grounded_part'
        return False,[],[],'unknown_operand'


def _assess(evidence,meaning,exclude,threshold,central_policy,address=(),_domains=None,_scope=None):
    world=evidence.world;rows=[];coverage=True;visited=0;coverage_reasons=[];metadata=[];candidates=[]
    def nominal_metadata(node,path,domains):
        fields=dict(node.roles)
        for role in ('surface','start','end','expected','conceptual'):
            if role in fields:metadata.append({'address':[*path,role],'role':role,'value':encode(fields[role])})
        if 'head' in fields:
            grounded,parts,deps,status=evidence.operand(fields['head'],exclude,domains)
            candidates.append({'address':[*path,'head'],'value':encode(fields['head']),
                               'candidate_grounded':grounded,'grounded_parts':parts,'dependencies':deps,
                               'status':status,'counts_as_semantic_grounding':False})
    def obligation(role,value,path,domains,scope,*,predicate=False,reason=None,propositions=None,passive_subject=False):
        nonlocal coverage
        if predicate:
            grounded=_predicate_known(world,value);parts=[{'basis':'native_predicate','predicate':value.predicate}] if grounded else []
            deps=[];status='grounded' if grounded else 'unknown_predicate'
        elif reason:
            grounded=False;parts=[];deps=[];status=reason
        else:grounded,parts,deps,status=evidence.operand(value,exclude,domains)
        row={'role':role,'address':list(path),'component':'predicate' if predicate else 'value',
                     'value':encode(value.predicate if predicate else value),'grounded':grounded,
                     'grounded_parts':parts,'dependencies':deps,'status':status,'scope':scope,
                     'proposition_addresses':propositions or [list(path if predicate else path[:-1])],
                     'central_role':'predicate' if predicate else 'subject' if role=='subject' or passive_subject else None,
                     **({'central_role_basis':'explicit_passive_patient'} if passive_subject else {}),
                     **({'bound_domain':encode(domains[value])} if isinstance(value,Var) and value in domains else {})}
        # A native relation head alone cannot hide ungrounded owned operands.
        # Enumerate the native nested predicate and roles in the denominator.
        # Unknown leaf identities score zero without requiring subtree closure.
        expanded=domains.get(value,value) if isinstance(value,Var) else value
        nested_address=path;nested_domains=domains
        if isinstance(value,Var) and expanded is not value:
            binder=next((item for item in reversed(scope) if item.get('bound_variable')==encode(value)),None)
            if binder is not None:nested_address=tuple(binder['domain_address'])
            nested_domains={key:domain for key,domain in domains.items() if key!=value}
        if not reason and isinstance(expanded,Atom) and expanded.predicate=='unresolved_nominal':
            nominal_metadata(expanded,nested_address,nested_domains)
        if (not predicate and not reason and isinstance(expanded,(Atom,Form))
                and (isinstance(expanded,Form) or _predicate_known(world,expanded)
                     or expanded.predicate in {'unresolved_action','unresolved_fragment','qualified','described_part'})):
            nested=_assess(evidence,expanded,exclude,threshold,central_policy,nested_address,nested_domains,scope)
            metadata.extend(nested['excluded_metadata']);candidates.extend(nested['candidate_evidence'])
            if not nested['coverage_known']:
                coverage=False;coverage_reasons.append('nested_role_coverage_open')
            for child in nested['obligations']:
                rows.append({**child,'owner_role':role,'central_role':row['central_role'],
                             'central_role_basis':row.get('central_role_basis'),
                             'proposition_addresses':row['proposition_addresses'],
                             **({'bound_occurrence_address':list(path),
                                 'bound_occurrence_addresses':[list(path),*child.get('bound_occurrence_addresses',[])]}
                                if isinstance(value,Var) else {})})
            return
        rows.append(row)
    def walk(node,path,domains,scope):
        nonlocal coverage,visited
        visited+=1
        if visited>512 or len(path)>64:
            coverage=False;coverage_reasons.append('semantic_traversal_budget');return
        if isinstance(node,Form):
            nested=dict(domains)
            if node.var is not None:nested[node.var]=node.domain
            enclosed=[*scope,{'operator':node.op,'address':list(path),
                              **({'bound_variable':encode(node.var),'domain_address':[*path,'domain']} if node.var is not None else {})}]
            for i,child in enumerate(node.args):walk(child,(*path,i),nested,enclosed)
            return
        if not isinstance(node,Atom):coverage=False;coverage_reasons.append('no_native_meaning');return
        fields=dict(node.roles)
        if node.predicate=='unresolved_nominal':
            nominal_metadata(node,path,domains)
            coverage=False;coverage_reasons.append('unresolved_nominal_structure')
            obligation('nominal',node,path,domains,scope,reason='unresolved_nominal');return
        if node.predicate=='qualified':
            walk(fields.get('content'),(*path,'content'),domains,[*scope,{'qualification':fields.get('occurrence'),'address':list(path)}]);return
        if node.predicate=='quotation' and set(fields)=={'content'} and isinstance(fields['content'],(Atom,Form)):
            # Quotation owns the body's scope, not an additional grounded
            # subject or predicate that could license an otherwise open body.
            walk(fields['content'],(*path,'content'),domains,[*scope,{'quotation':True,'address':list(path)}]);return
        if node.predicate=='modal_unspecified' and isinstance(fields.get('content'),(Atom,Form)):
            # The modal's sense remains open, but its content owns a real
            # proposition. Keep that proposition's anchors and original
            # denominator instead of relabelling all children as metadata.
            start=len(rows)
            walk(fields['content'],(*path,'content'),domains,
                 [*scope,{'modal':fields.get('form'),'address':list(path)}])
            owners=[list(p) for p in dict.fromkeys(tuple(p) for row in rows[start:] for p in row['proposition_addresses'])]
            obligation('predicate',node,path,domains,scope,predicate=True,propositions=owners)
            for role,value in node.roles:
                if role!='content':obligation(role,value,(*path,role),domains,scope,propositions=owners)
            return
        if node.predicate=='described_part':
            start=len(rows)
            walk(fields.get('content'),(*path,'content'),domains,scope)
            owners=list(dict.fromkeys(tuple(p) for row in rows[start:] for p in row['proposition_addresses']))
            obligation('context',fields.get('context'),(*path,'context'),domains,scope,reason='guarded_context',propositions=[list(p) for p in owners]);return
        if node.predicate=='unresolved_fragment':
            reason=fields.get('reason');content=fields.get('content')
            if reason=='native_clause_alternatives' or not isinstance(content,(Atom,Form)):
                coverage=False;coverage_reasons.append('unresolved_structure')
                obligation('unresolved_structure',node,path,domains,scope,reason=reason or 'unresolved_structure');return
            start=len(rows)
            walk(content,(*path,'content'),domains,[*scope,{'unresolved_context':reason,'address':list(path)}])
            owners=[list(p) for p in dict.fromkeys(tuple(p) for row in rows[start:] for p in row['proposition_addresses'])]
            if reason=='native_event_attachment_open':
                attachments=[key for key in fields if key not in {'content','reason','surface','start','end','subject','context_source'}]
                if attachments:
                    for key in attachments:obligation(key,fields[key],(*path,key),domains,scope,reason='unresolved_attachment',propositions=owners)
                else:obligation('attachment',node,path,domains,scope,reason='unresolved_attachment',propositions=owners)
            elif reason not in {'concept_reference_open','native_nominal_preference','native_search_pending'}:
                obligation('context',node,path,domains,scope,reason='unresolved_context',propositions=owners)
            return
        obligation('predicate',node,path,domains,scope,predicate=True)
        for role,value in node.roles:
            if node.predicate.startswith('unresolved_') and role in {'surface','reason','start','end','expected','conceptual','head','context_source'}:
                metadata.append({'address':[*path,role],'role':role,'value':encode(value)});continue
            if node.predicate=='state' and role=='dimension':
                known=_predicate_known(world,node)
                obligation(role,value,(*path,role),domains,scope,reason=None if known else 'unknown_dimension')
                if known:rows[-1].update(grounded=True,grounded_parts=[{'basis':'native_state_dimension','dimension':value}],status='grounded')
            else:
                # The source-owned unknown passive core stores its explicit
                # grammatical subject as patient; it never invents an actor.
                # This preserves central ownership at the same role address,
                # without promoting another operator's patient or any object.
                passive_subject=(node.predicate=='unresolved_action' and role=='patient' and 'subject' not in fields)
                obligation(role,value,(*path,role),domains,scope,passive_subject=passive_subject)
    walk(meaning,tuple(address),_domains or {},list(_scope or ()))
    count=sum(row['grounded'] for row in rows);total=len(rows)
    subject=any(row['central_role']=='subject' and row['grounded'] for row in rows)
    predicate=any(row['central_role']=='predicate' and row['grounded'] for row in rows)
    groups={tuple(p):[] for row in rows for p in row['proposition_addresses']}
    for row in rows:
        for path in row['proposition_addresses']:groups[tuple(path)].append(row)
    propositions=[]
    for path,items in groups.items():
        sub=any(row['central_role']=='subject' and row['grounded'] for row in items)
        pred=any(row['central_role']=='predicate' and row['grounded'] for row in items)
        propositions.append({'address':list(path),'central_subject':sub,'central_predicate':pred,
                             'central_valid':(sub or pred) if central_policy=='either' else (sub and pred)})
    central=bool(propositions) and all(row['central_valid'] for row in propositions)
    fraction=count/total if coverage and total else None
    return {'obligations':rows,'grounded':count,'total':total if coverage else None,
            'retained_obligation_count':total,'coverage_known':coverage and bool(total),'fraction':fraction,
            'central_subject':subject,'central_predicate':predicate,'central_valid':central,
            'propositions':propositions,'coverage_unknown_reasons':sorted(set(coverage_reasons)),
            'excluded_metadata':metadata,'candidate_evidence':candidates,
            'threshold':threshold,'central_policy':central_policy,
            'threshold_met':fraction is not None and fraction>=threshold,
            'valid_grounding_fraction':fraction if central else None,
            'qualified_grounding':bool(central and fraction is not None and fraction>=threshold),
            'excluded_sources':sorted(exclude),'metric':'native_semantic_obligations_not_comprehension_probability'}


def assess_meaning(world,meaning,*,exclude_sources=(),threshold=0.5,central_policy='either'):
    """Target-side grounding; a supplied meaning is not evidence it was read."""
    _policy(threshold,central_policy)
    if isinstance(exclude_sources,str):exclude_sources=(exclude_sources,)
    result=_assess(_Evidence(copy(world)),meaning,exclude_sources,threshold,central_policy)
    result['assessment_scope']='declared_native_target'
    return result


def report(world,*,probes=(),source_ids=None,sources=(),threshold=0.5,central_policy='either',max_queries=128):
    """Inspect retained sources, central anchors and actual native query use.

    Optional sources preserves rootless/nonportable/pending input units. A
    missing tree has unknown semantic coverage, never a zero-sized denominator.
    Probes are {id, query[, source]} dictionaries; unsupported queries stay in
    the receipt. This method never resumes reading or installs interpretations.
    """
    _policy(threshold,central_policy)
    if type(max_queries) is not int or not 0<=max_queries<=1024:raise Gap('invalid_comprehension_query_budget')
    # Native reads may replace lazy derived cache snapshots. Isolate those
    # writes without copying immutable terms or the read-only knowledge maps.
    world=copy(world)
    roots=getattr(world,'active_roots',{});catalog={}
    for source,row in getattr(world,'prose_sources',{}).items():catalog[source]={'source':source,'text':row.get('text','')}
    for source,record in roots.items():catalog[source]={'source':source,'text':record.get('source','')}
    if getattr(world,'active_reading',False):
        for gap in world.gaps:
            if str(gap['input']).startswith(('hypothetical:active:','reading:')):
                catalog.setdefault(gap['input'],{'source':gap['input'],'text':gap['text']})
    for value in sources:
        if not isinstance(value,dict) or not isinstance(value.get('source'),str):raise Gap('invalid_comprehension_source')
        catalog[value['source']]={**value}
    if isinstance(source_ids,str):source_ids=(source_ids,)
    if source_ids is not None:
        catalog={source:catalog.get(source,{'source':source,'text':None}) for source in dict.fromkeys(source_ids)}
    evidence=_Evidence(world);rows=[];candidates=[];attention=getattr(world,'active_attention',None)
    def discover(source,node,origin,address):
        if meaningful_native_query(world,node):candidates.append((source,node,origin,address))
        for query,role in _role_queries(node):
            candidates.append((source,query,'role_binding:'+origin+':'+role,address))
        for query in _taxonomy_queries(world,node):
            candidates.append((source,query,'derived_taxonomy:'+origin,address))
    from .situations import active_constituents,active_role_rows,native_at
    for source,descriptor in catalog.items():
        record=roots.get(source);root=record.get('root') if record else None
        current=root;address=()
        if root is not None and attention is not None:
            choice=attention.clause_choice(source)
            if choice is not None:current,address,_=choice
            current,_=attention.refined(source,address,current)
        measurement=_assess(evidence,current,(source,),threshold,central_policy,address)
        row={**descriptor,**measurement,'retained_root':root is not None,'root':encode(root),
             'view_root':encode(current),'view_address':list(address),'native_use':[],
             'meaningful_native_use':False,'role_sensitive_native_use':False,'useful_native_use':False,
             'qualified_known_native_use':False,'qualified_role_binding_use':False,
             'qualified_partial_comprehension':False}
        rows.append(row)
        if root is None:continue
        discover(source,current,'owned_root',address)
        for path,part,_,_,scope in active_constituents(world,source,record):
            if scope is not None:part=atom('described_part',content=part,context=scope[1])
            discover(source,part,'owned_constituent',path)
    projections=list(active_role_rows(world,world.step,ownership=True))
    if attention is not None:projections.extend(attention.projections(world,world.step,ownership=True))
    for node,_,rule,owner in projections:
        candidate=node.args[-1] if isinstance(node,Form) and node.op=='if' else node
        discover(owner['source'],candidate,rule,tuple(owner['address']))
    answers={};queries=0;exhausted=False;by_source={row['source']:row for row in rows}
    def answer(query):
        nonlocal queries,exhausted
        if query in answers:return answers[query]
        if queries>=max_queries:exhausted=True;return None
        queries+=1;value=world.ask(query);answers[query]=value;return value
    def known_use(value,query):
        return (value is not None and value['status']=='supported' and not value.get('dependency_conflicts')
                and meaningful_native_query(world,query))
    seen=set()
    def owned_measurement(source,address,query):
        record=roots[source];root=record['root'];path=tuple(address)
        # A guarded projection can name a core below its original wrapper.
        # Measure the owning interaction, including that exact local guard.
        contexts=[];content=query
        while isinstance(content,Atom) and content.predicate=='described_part':
            fields=dict(content.roles);contexts.append(fields['context']);content=fields['content']
        # Nominal-head projections own a role of a real source relation. The
        # guard alone has no central predicate; measure its exact parent only
        # when the unchanged roles and predicate match the projected relation.
        # Never borrow an anchor from an unrelated sibling or outer relation.
        if path and isinstance(path[-1],str) and isinstance(content,Atom):
            try:parent=native_at(root,path[:-1])
            except (KeyError,IndexError,TypeError):parent=None
            if isinstance(parent,Atom) and parent.predicate==content.predicate:
                actual=dict(parent.roles);projected=dict(content.roles);role=path[-1]
                if (role in actual and role in projected and set(actual)==set(projected)
                        and actual[role] in contexts and all(actual[key]==projected[key] for key in actual if key!=role)):
                    path=path[:-1]
        for size in range(len(path),-1,-1):
            prefix=path[:size]
            try:parent=native_at(root,prefix)
            except (KeyError,IndexError,TypeError):continue
            if attention is not None:parent,_=attention.refined(source,prefix,parent)
            if parent in contexts:path=prefix
        try:part=native_at(root,path)
        except (KeyError,IndexError,TypeError):return path,_assess(evidence,None,(source,),threshold,central_policy)
        if attention is not None:part,_=attention.refined(source,path,part)
        def contains(node,target):
            pending=[node];work=0
            while pending and work<512:
                current=pending.pop();work+=1
                if current==target:return True
                if isinstance(current,Atom):pending.extend(value for _,value in current.roles)
                elif isinstance(current,Form):pending.extend((*current.args,current.domain))
            return False
        guarded=part
        for context in contexts:
            if not contains(guarded,context):guarded=atom('described_part',content=guarded,context=context)
        result=_assess(evidence,guarded,(source,),threshold,central_policy,path if guarded==part else ())
        result['assessment_scope']='owned_source_subtree' if guarded==part else 'owned_source_with_external_guard'
        if guarded!=part:
            result['measurement_meaning']=encode(guarded);result['owning_source_address']=list(path)
        return path,result
    for source,query,origin,address in candidates:
        if source not in by_source or (source,query,address) in seen:continue
        seen.add((source,query,address));value=answer(query)
        dependencies={t['input'] for t in value.get('trace',{}).values()} if value is not None else set()
        supported=known_use(value,query) and source in dependencies
        role_use=_role_binding_use(value,query) and source in dependencies
        useful=supported or role_use
        owned_address,source_grounding=owned_measurement(source,address,query)
        grounding=source_grounding
        if origin.startswith('derived_taxonomy:'):
            # A derived relation has its own explicit grounded obligations.
            # Keep the original owned subtree measurement alongside it; no
            # inference closes or silently rewrites the original source.
            grounding=_assess(evidence,query,(source,),threshold,central_policy)
            grounding['assessment_scope']='source_dependent_derived_query'
        by_source[source]['native_use'].append({'query':encode(query),'status':value['status'] if value else 'not_evaluated',
            'origin':origin,'source_dependency_present':source in dependencies,'meaningful':bool(supported),
            'role_sensitive':bool(role_use),'useful':bool(useful),
            'use_kind':'known_relation' if supported else 'role_binding' if role_use else 'none',
            'selected_roles':[{'role':role,'variable':variable.name,'sort':variable.sort}
                              for role,variable in _selected_role_variables(query)],
            'bindings':value.get('bindings',[]) if value is not None else [],
            'source_address':list(owned_address),'grounding':grounding,
            'source_grounding':source_grounding,
            'qualified':bool(useful and grounding['qualified_grounding']),
            'qualified_known_relation':bool(supported and grounding['qualified_grounding']),
            'qualified_role_binding':bool(role_use and grounding['qualified_grounding']),
            'dependencies':sorted(dependencies),'operational_expectation_used':bool(value and value.get('operational_expectation_used'))})
        by_source[source]['meaningful_native_use']|=bool(supported)
        by_source[source]['role_sensitive_native_use']|=bool(role_use)
        by_source[source]['useful_native_use']|=bool(useful)
    probe_rows=[]
    for i,probe in enumerate(probes):
        if not isinstance(probe,dict):raise Gap('invalid_comprehension_probe')
        query=decode(probe.get('query'));identifier=probe.get('id',str(i))
        if not isinstance(query,(Atom,Form)):
            probe_rows.append({'id':identifier,'status':'unsupported','meaningful':False,'grounding':None});continue
        value=answer(query);dependencies={t['input'] for t in value.get('trace',{}).values()} if value else set()
        requested=probe.get('source')
        assertions=_assertion_sources(value)
        owned=(requested in roots and requested in assertions if requested is not None
               else bool(assertions.intersection(by_source)))
        # Preserve independent operand descriptions reached by interpretation
        # links. An invalid explicit owner cannot narrow the exclusion set.
        excluded=((requested,) if owned else dependencies) if requested is not None else assertions
        grounding=_assess(evidence,query,excluded,threshold,central_policy)
        meaningful=bool(known_use(value,query) and owned)
        role_use=bool(_role_binding_use(value,query) and owned)
        from .reasoning import free_vars,substitute
        variables=free_vars(query)
        bindings=[]
        if variables and (meaningful or role_use):
            for binding in value['bindings']:
                assigned={var:decode(binding[var.name]) for var in variables if var.name in binding}
                bound=substitute(query,assigned)
                if free_vars(bound):continue
                bound_excluded=excluded if requested is not None else _assertion_sources(value,binding)
                metric=_assess(evidence,bound,bound_excluded,threshold,central_policy)
                metric['assessment_scope']='declared_bound_role_query' if role_use else 'declared_bound_native_query'
                bindings.append({'binding':binding,'grounding':metric})
        bound_qualified=any(row['grounding']['qualified_grounding'] for row in bindings)
        known_qualified=meaningful and (bound_qualified if variables else grounding['qualified_grounding'])
        probe_rows.append({'id':identifier,'query':encode(query),'status':value['status'] if value else 'not_evaluated',
                           'meaningful':meaningful,'role_sensitive':role_use,'useful':meaningful or role_use,
                           'selected_roles':[{'role':role,'variable':variable.name,'sort':variable.sort}
                                             for role,variable in _selected_role_variables(query)],
                           'grounding':grounding,'binding_grounding':bindings,
                           'source':requested,'source_dependency_present':bool(owned),
                           'grounding_excluded_sources':sorted(excluded),
                           'grounding_scope':('explicit_source_owned_query' if owned else 'all_answer_sources_excluded')
                                             if requested is not None else 'asserting_sources_excluded',
                           'qualified_known_relation':bool(known_qualified),
                           'qualified_partial_comprehension':bool(known_qualified or role_use and bound_qualified),
                           'dependencies':sorted(dependencies)})
    for row in rows:
        row['qualified_partial_comprehension']=any(use['qualified'] for use in row['native_use'])
        row['qualified_known_native_use']=any(use['qualified_known_relation'] for use in row['native_use'])
        row['qualified_role_binding_use']=any(use['qualified_role_binding'] for use in row['native_use'])
    known=[row for row in rows if row['coverage_known']]
    return {'metric':'source_owned_semantic_obligations','metric_version':2,'sources':rows,'probes':probe_rows,
            'source_count':len(rows),'retained_sources':sum(row['retained_root'] for row in rows),
            'coverage_known_sources':len(known),'coverage_unknown_sources':len(rows)-len(known),
            'qualified_grounding_sources':sum(row['qualified_grounding'] for row in rows),
            'meaningful_native_use_sources':sum(row['meaningful_native_use'] for row in rows),
            'role_sensitive_native_use_sources':sum(row['role_sensitive_native_use'] for row in rows),
            'useful_native_use_sources':sum(row['useful_native_use'] for row in rows),
            'qualified_known_native_use_sources':sum(row['qualified_known_native_use'] for row in rows),
            'qualified_role_binding_sources':sum(row['qualified_role_binding_use'] for row in rows),
            'qualified_partial_sources':sum(row['qualified_partial_comprehension'] for row in rows),
            'grounded_obligations_in_known_sources':sum(row['grounded'] for row in known),
            'obligations_in_known_sources':sum(row['total'] for row in known),
            'whole_input_obligation_coverage_fraction':(sum(row['grounded'] for row in known)/sum(row['total'] for row in known)
                if len(known)==len(rows) and known and sum(row['total'] for row in known) else None),
            'whole_input_grounding_fraction':(sum(row['grounded'] for row in known)/sum(row['total'] for row in known)
                if len(known)==len(rows) and known and all(row['central_valid'] for row in known) and sum(row['total'] for row in known) else None),
            'work':{'queries':queries,'query_budget':max_queries,'exhausted':exhausted},
            'discovery':{'exhaustive':False,'candidate_rows':len(candidates),
                         'evaluated_queries':queries,'query_budget_exhausted':exhausted,
                         'families':['owned_roots','owned_constituents','owned_projections',
                                     'participant_bindings','taxonomy_ancestors'],
                         'absence_means':'not_demonstrated_by_this_bounded_candidate_set'},
            'certifies_truth':False,'authorizes_action':False,
            'interpretation':'Known-relation use and source-owned participant binding are separate useful tiers; either may qualify with half grounding and a central subject or predicate. Opaque root echoes receive no use credit. Discovery is nonexhaustive; missing semantic coverage prevents a whole-input percentage.'}
