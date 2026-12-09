"""An opt-in lexical interface to native terms, not an additional truth engine.

Explicit bindings supply semantic pieces. Typed role assignment uses the shared
nucleus; scope operators have explicit operand boundaries. No English fallback.
"""
import re
from dataclasses import dataclass
from copy import deepcopy
from .model import Ref, Var, Number, Atom, Form, atom, encode, decode
from .world import Gap
from .grounding import constraints, role_assignments, construct_operand
from .decoding_trace import SourceToken

WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*", re.UNICODE)
TOKEN = re.compile(WORD.pattern+r'|[()]', re.UNICODE)
UNARY={'not','possible','capable','permitted','obligatory','necessary','future','past','perfect','ongoing','request','question','reported','quotation'}
JOINS={'and','or'}
BINARY={'if'}


@dataclass(frozen=True)
class _Group:
    tokens: tuple


def binding_dependencies(engine,piece):
    """Reviewed lexical bindings retain the native contract's prerequisites."""
    if piece['type']=='expression':
        from .grounding_contracts import expression_contract
        spec=expression_contract(engine.seed,piece['surface'])
        if spec is None or spec['id']!=piece['contract']:raise Gap('native_expression_contract_unavailable')
        dependency=engine.lessons.get(piece['surface'],{}).get('id')
        return sorted(set(spec.get('dependencies',()))|({dependency} if dependency else set()))
    if piece['type']=='action':
        return sorted({row['id'] for row in engine.lessons.values()
                       if row.get('frame')==piece['frame'] and 'schema' in row})
    if piece['type']=='kind':
        lesson=engine.nominal_lessons.get(piece['name'],{})
        return [lesson['id']] if 'head' in lesson else []
    return []


def active_bindings(engine,*,blocked=None):
    """Reconstruct eligible bindings; withdrawn prerequisites stay unavailable.

    The reviewed record remains in the journal. Reusing a label for a later
    contract cannot silently revive a binding made against an earlier lesson.
    """
    active={row['id'] for row in [*engine.lessons.values(),
             *engine.nominal_lessons.values(),*engine.property_lessons.values()]}
    bindings={}
    for surface,row in engine.native_words.items():
        missing=sorted(set(row.get('schema_dependencies',()))-active)
        reason='native_binding_prerequisite_withdrawn' if missing else None
        if reason is None:
            try:validate_piece(engine.seed,row['piece'])
            except Gap as exc:reason=str(exc)
        if reason is None:bindings[surface]=deepcopy(row)
        elif blocked is not None:
            blocked[surface]={'binding':row['id'],'reason':reason,
                              'missing_dependencies':missing}
    return bindings

def validate_piece(seed, piece):
    from .transitions import state_value
    if not isinstance(piece,dict):raise Gap('native_piece_required')
    typ=piece.get('type')
    fields={'kind':{'type','name'},'topic':{'type','name'},'value':{'type','value'},'property':{'type','dimension','value'},'action':{'type','frame','completed','role_order'},'expression':{'type','surface','contract','completed','role_order','implicit_self'},'operator':{'type','op'},'computation':{'type','operation'},'cognitive':{'type','operation'}}
    if typ not in fields or not set(piece)<=fields[typ]:raise Gap('native_piece_fields')
    if typ=='action':
        from .grounding_contracts import expression_contract
        if expression_contract(seed,piece.get('frame')) is not None:
            # A taught surface denotes its complete composition. Selecting
            # its parser carrier would silently discard the learned meaning.
            return validate_piece(seed,{'type':'expression','surface':piece['frame'],
                **{key:piece[key] for key in ('completed','role_order') if key in piece}})
    if typ=='kind':
        if piece.get('name') not in seed['kinds']:raise Gap('native_kind_unknown')
    elif typ=='topic':
        name=piece.get('name')
        if not isinstance(name,str) or not name.strip() or name!=name.strip() or len(name)>256:
            raise Gap('native_topic_address_required')
    elif typ=='value':
        value=decode(piece.get('value')) if isinstance(piece.get('value'),dict) else piece.get('value')
        if not isinstance(value,(Number,bool,str)) or isinstance(value,str) and (not value or len(value)>256):
            raise Gap('native_value_required')
        piece={**piece,'value':encode(value)}
    elif typ=='property':
        dim=piece.get('dimension')
        if dim not in seed['dimensions'] and dim not in {v[0] for v in seed['properties'].values()}:raise Gap('native_dimension_unknown')
        if 'value' not in piece:raise Gap('native_value_required')
        value=decode(piece['value']) if isinstance(piece['value'],dict) else piece['value']
        piece={**piece,'value':encode(state_value(seed,dim,value))}
    elif typ=='action':
        spec=seed['frames'].get(piece.get('frame'))
        if not spec or piece['frame']=='property_change':raise Gap('native_frame_unknown_or_open')
        if type(piece.get('completed',False)) is not bool:raise Gap('native_completion_type')
        order=piece.get('role_order')
        if order is not None and (not isinstance(order,list) or len(order)!=len(spec['roles']) or set(order)!=set(spec['roles'])):raise Gap('native_role_order')
    elif typ=='expression':
        from .grounding_contracts import expression_contract
        surface=piece.get('surface')
        if not isinstance(surface,str) or not surface:raise Gap('native_expression_surface_required')
        target=seed.get('predicate_phrases',{}).get(surface,surface)
        if target not in seed.get('predicate_expressions',{}):raise Gap('native_expression_surface_required')
        spec=expression_contract(seed,surface)
        if spec is None:raise Gap('native_expression_contract_unavailable')
        if piece.get('contract',spec['id'])!=spec['id']:raise Gap('native_expression_contract_changed')
        if type(piece.get('completed',False)) is not bool:raise Gap('native_completion_type')
        implicit=piece.get('implicit_self',False)
        if type(implicit) is not bool:raise Gap('native_implicit_self_type')
        if implicit and ('subject' not in spec['parameters'] or spec['parameters']['subject']['type']!='reference'):
            raise Gap('native_expression_self_role')
        parameters=set(spec['parameters'])-({'subject'} if implicit else set())
        order=piece.get('role_order')
        if order is not None and (not isinstance(order,list) or len(order)!=len(parameters) or set(order)!=parameters):raise Gap('native_role_order')
        piece={**piece,'contract':spec['id']}
    elif typ=='cognitive':
        from .cognition import OPERATIONS
        if piece.get('operation') not in OPERATIONS:raise Gap('native_cognitive_operation_unknown')
    elif typ=='computation':
        from .computation import BINARY_OPERATIONS
        if piece.get('operation') not in BINARY_OPERATIONS:raise Gap('native_computation_unknown')
    elif piece.get('op') not in UNARY|JOINS|BINARY:raise Gap('native_operator_unknown')
    return piece

def scan(world,text):
    # Reviewed native meanings also admit graded surface reconciliation. A
    # guessed spelling is a query-local candidate, never a durable new binding.
    offset=len(text)-len(text.lstrip());body=text.strip()
    if body[-1:] in {'.','?','!'}:body=body[:-1]
    matches=list(TOKEN.finditer(body));last=0;rows=[];unknown=[]
    if not matches or len(matches)>80:raise Gap('native_token_budget')
    for m in matches:
        if body[last:m.start()].strip():raise Gap('native_punctuation_unowned')
        last=m.end();surface=m.group().casefold();entry=world.native_words.get(surface)
        reconciliation=None
        if surface in getattr(world,'native_binding_gaps',{}):
            raise Gap('native_binding_unavailable',{'surface':surface,**world.native_binding_gaps[surface]})
        # Introduced entity labels are not lexical category names.
        identities=[r for r,e in world.entities.items() if e.label.casefold()==surface
                    and not e.provisional and world.reference_visible(r)]
        if entry is None and not identities and surface not in {'(',')'}:
            from .lexical_reconciliation import rank_labels,MIN_MARGIN
            labels={}
            for ref,entity in world.entities.items():
                if not entity.provisional and world.reference_visible(ref):
                    labels.setdefault(entity.label.casefold(),[]).append(ref)
            candidates=rank_labels(surface,set(world.native_words)|set(labels))
            if candidates and (len(candidates)==1 or candidates[0]['score']-candidates[1]['score']>=MIN_MARGIN):
                selected=candidates[0];entry=world.native_words.get(selected['target'])
                identities=labels.get(selected['target'],[])
                reconciliation={**selected,'candidates':candidates,'revisable':True}
                if identities:reconciliation['candidate_references']=[encode(ref) for ref in identities]
        if entry and identities:raise Gap('native_lexical_identity_collision',{'surface':surface})
        if surface in {'(',')'}:pieces=[{'type':'delimiter','value':surface}];dep=None
        elif entry:pieces=[entry['piece']];dep=entry['id']
        elif identities:pieces=[{'type':'entity','ref':encode(r)} for r in identities];dep=None
        else:pieces=[];dep=None
        row={'surface':surface,'span':[offset+m.start(),offset+m.end()],'pieces':pieces,'dependency':dep}
        if reconciliation is not None:
            row['lexical_resolution']=reconciliation
            from .lexical_reconciliation import record_selection
            record_selection(world,{**reconciliation,'category':'native_reference' if identities else 'native_binding'})
        rows.append(row)
        if not pieces:unknown.append(row)
    if body[last:].strip():raise Gap('native_punctuation_unowned')
    return rows,unknown

def decode_text(world,text,query=False):
    if query:
        # The host query supplies inquiry force. Numeric notation and reviewed
        # native operators use the same pure goal; English question scaffolds
        # and English number words are not an implicit native-mode fallback.
        from .decoding_trace import source_tokens
        from .quantities import exact_number,UNITS
        tokens=source_tokens(text,{})
        if len(tokens)>80:raise Gap('native_token_budget')
        operations={s for s,row in world.native_words.items()
                    if row['piece']['type']=='computation'}
        symbols={'+','-','−','*','×','/','÷','^','(',')'}
        units={v[1] for v in UNITS.values()}-{''}
        try:
            numeric=bool(tokens) and all(str(t).casefold() in operations or str(t) in symbols|units
                                        or exact_number(str(t)) is not None for t in tokens)
        except ValueError as exc:raise Gap(str(exc)) from exc
        if numeric:
            from .language import Grounder
            value=Grounder(world).computation_goal(['calculate',*tokens],text)
            if value is not None:return value,False
    rows,unknown=scan(world,text)
    # An unbound lexical item is not evidence for a scope operator. The
    # explicit bound operators delimit their operands before lexical closure.
    if any(len(row['pieces'])>1 for row in rows):raise Gap('native_identity_ambiguous',{'anchors':rows})
    tokens=[SourceToken(r['surface'],*r['span'],text) for r in rows]
    by_span={tuple(r['span']):r for r in rows}
    def row(t):return by_span[(t.start,t.end)]
    def piece(t):return {'type':'group'} if isinstance(t,_Group) else next(iter(row(t)['pieces']),{})
    def op(t):return piece(t).get('op') if piece(t).get('type')=='operator' else None
    def group(parts):
        stack=[[]]
        for part in parts:
            if str(part)=='(':
                if len(stack)>12:raise Gap('native_scope_boundary')
                stack.append([])
            elif str(part)==')':
                if len(stack)==1 or not stack[-1]:raise Gap('native_scope_boundary')
                child=stack.pop();stack[-1].append(_Group(tuple(child)))
            else:stack[-1].append(part)
        if len(stack)!=1:raise Gap('native_scope_boundary')
        return stack[0]
    def flatten(parts):
        return [child for part in parts for child in
                (flatten(part.tokens) if isinstance(part,_Group) else [part])]
    def close(parts,depth=0):
        if not parts or depth>12:raise Gap('native_scope_boundary')
        def operand(child,role):
            if not child:raise Gap('native_scope_boundary')
            if query:return close(child,depth+1)
            return construct_operand(world,flatten(child),lambda ts,_:close(child,depth+1),None,role,
                                     recover=lambda exc:str(exc) in {'native_unbound','native_roles_ungrounded'})
        if len(parts)==1 and isinstance(parts[0],_Group):
            return close(parts[0].tokens,depth+1)
        if op(parts[0]) in UNARY:
            node,occ=operand(parts[1:],'native_operand')
            content=Form('past',(node,)) if occ else node
            return (atom('quotation',content=content) if op(parts[0])=='quotation'
                    else Form(op(parts[0]),(content,))),False
        if op(parts[0]) in BINARY:
            # A bound binary operator owns two explicit proposition groups.
            # Its content is represented; neither branch is executed here.
            if len(parts)!=3 or not all(isinstance(p,_Group) for p in parts[1:]):
                raise Gap('native_scope_boundary')
            children=[]
            for part in parts[1:]:
                node,occ=operand(part.tokens,'native_operand')
                children.append(Form('past',(node,)) if occ else node)
            return Form(op(parts[0]),tuple(children)),False
        cognitive=piece(parts[0]) if piece(parts[0]).get('type')=='cognitive' else None
        if cognitive and cognitive['operation'] in {'know_that','can_answer','sense_state'}:
            node,occ=operand(parts[1:],'native_cognitive_content')
            content=Form('past',(node,)) if occ else node
            return atom(cognitive['operation'],subject=world.self_ref,content=content),False
        joins=[i for i,p in enumerate(parts) if op(p) in JOINS]
        if joins:
            if len({op(parts[i]) for i in joins})!=1:raise Gap('native_join_ambiguous')
            sub=[];start=0
            for i in joins+[len(parts)]:sub.append(operand(parts[start:i],'native_operand'));start=i+1
            if op(parts[joins[0]])=='or':
                return Form('or',tuple(Form('past',(n,)) if o else n for n,o in sub)),False
            from .reading import conjunction
            return conjunction(*sub)
        if cognitive:
            # A bound operator supplies the target boundary. The unfamiliar
            # token names a topic without becoming a lexical category lesson
            # or an entity witness; other unbound native text still fails.
            if len(parts)!=2:raise Gap('native_cognitive_target_boundary')
            target=piece(parts[1])
            if not target:value=Ref(str(parts[1]),'topic')
            elif target['type'] in {'kind','topic'}:value=Ref(target['name'],target['type'])
            elif target['type']=='entity':value=decode(target['ref'])
            elif target['type']=='expression':value=Ref(target['contract'],'operation')
            elif target['type']=='action':value=Ref(target['frame'],'operation')
            elif target['type']=='cognitive':value=Ref(target['operation'],'operation')
            elif target['type']=='computation':value=Ref('compute:'+target['operation'],'operation')
            else:raise Gap('native_cognitive_target_type')
            operation=cognitive['operation']
            fields={'subject':world.self_ref,'object':value}
            if operation=='knowledge':fields['content']=Var('answer','meaning')
            return atom(operation,**fields),False
        expressions=[(i,piece(t)) for i,t in enumerate(parts) if piece(t).get('type')=='expression']
        if len(expressions)==1 and all(piece(t).get('type') in
                {None,'expression','kind','topic','entity','group','value'} for t in parts):
            from .grounding_contracts import expression_contract,instantiate_contract
            index,p=expressions[0];spec=expression_contract(world.seed,p['surface'])
            if spec is None or spec['id']!=p['contract']:raise Gap('native_expression_contract_unavailable')
            implicit=p.get('implicit_self',False)
            order=p.get('role_order')
            if order is None:order=[role for role in spec['parameters'] if role!='subject' or not implicit]
            operands=[part for i,part in enumerate(parts) if i!=index]
            if len(operands)!=len(order):raise Gap('native_expression_role_shape')
            # This invocation convention is an explicit reviewed binding,
            # just like a native cognitive shortcut. A lexical name never
            # substitutes for the actual runtime identity.
            bindings={'subject':world.self_ref} if implicit else {}
            for role,t in zip(order,operands):
                parameter=spec['parameters'][role];value=piece(t)
                if isinstance(t,_Group):
                    if parameter['type']!='meaning':raise Gap('native_expression_operand_type')
                    meaning,occurrence=operand(t.tokens,'native_expression_content')
                    bindings[role]=Form('past',(meaning,)) if occurrence else meaning
                elif parameter['type']=='meaning':raise Gap('native_expression_content_boundary')
                elif parameter['type']=='value':
                    if value.get('type')!='value':raise Gap('native_expression_value_required')
                    bindings[role]=decode(value['value'])
                elif not value:
                    if role=='subject' or not parameter.get('accepts_open') or parameter.get('requires_instance'):
                        raise Gap('native_roles_ungrounded',{'role':role,'surface':str(t)})
                    bindings[role]=Ref(str(t),'topic')
                elif value['type'] in {'kind','topic'}:
                    bindings[role]=Ref(value['name'],value['type'])
                elif value['type']=='entity':bindings[role]=decode(value['ref'])
                else:raise Gap('native_expression_operand_type')
            node=instantiate_contract(world,spec,bindings)
            dependencies=list(spec.get('dependencies',()))
            if p['surface'] in world.learned_forms:dependencies.append(world.learned_forms[p['surface']])
            world.interpretation_refs.extend(dep for dep in dependencies if dep not in world.interpretation_refs)
            completed=p.get('completed',False)
            return ((Form('past',(node,)),False) if completed and (query or spec.get('stative'))
                    else (node,completed))
        actions=[(i,piece(t)) for i,t in enumerate(parts) if piece(t).get('type')=='action']
        if len(actions)==1 and all(piece(t).get('type') in
                {None,'action','kind','topic','entity','group'} for t in parts):
            action_index,p=actions[0];spec=world.seed['frames'].get(p['frame'])
            if spec is None:raise Gap('native_frame_unknown_or_open')
            participants=[]
            for i,t in enumerate(parts):
                if i==action_index:continue
                value=piece(t)
                if isinstance(t,_Group):
                    meaning,occ=operand(t.tokens,'native_action_content')
                    participants.append(Form('past',(meaning,)) if occ else meaning)
                elif not value:participants.append(Ref(str(t),'topic'))
                elif value['type'] in {'kind','topic'}:participants.append(Ref(value['name'],value['type']))
                else:participants.append(decode(value['ref']))
            choices=role_assignments(world,p['frame'],participants,order=p.get('role_order'))
            def grounded(node):
                for role,value in node.roles:
                    known=world.compatibility(value,spec['roles'][role])
                    if isinstance(value,Ref) and value.sort=='topic':
                        if role not in spec.get('concept_roles',()) or known is False:return False
                    elif known is not True:return False
                return True
            usable=tuple(node for node in choices if grounded(node))
            if len(usable)!=1:
                reason=('native_roles_ambiguous' if usable else
                        'native_roles_ungrounded' if choices else 'native_roles_incompatible')
                raise Gap(reason,{'alternatives':[encode(n) for n in choices]})
            node=usable[0];completed=p.get('completed',False)
            # Aspect is retained even when the frame has no acquisition or
            # physical effect. An occurrence still uses admission's separate
            # registered-participant and effect checks.
            return ((Form('past',(node,)),False) if completed and (query or spec.get('stative'))
                    else (node,completed))
        unknowns=[row(t) for t in flatten(parts) if not row(t)['pieces']]
        if unknowns:raise Gap('native_unbound',{'anchors':[row(t) for t in flatten(parts)],'unknowns':unknowns})
        parts=[piece(t) for t in parts]
        if any(p['type'] in {'operator','computation','cognitive'} for p in parts):raise Gap('native_operator_unowned')
        refs=[Ref(p['name'],'kind') if p['type']=='kind' else decode(p['ref']) for p in parts if p['type'] in {'kind','entity'}]
        properties=[p for p in parts if p['type']=='property'];actions=[p for p in parts if p['type']=='action']
        if len(refs)==1 and len(properties)==1 and not actions and len(parts)==2:
            p=properties[0];value=decode(p['value']) if isinstance(p['value'],dict) else p['value']
            node=world.normalize(atom('state',subject=refs[0],dimension=p['dimension'],value=value))
            if not constraints(world,node):raise Gap('native_state_incompatible')
            return node,False
        raise Gap('native_piece_composition_unresolved')
    node,occ=close(group(tokens))
    if not query:
        from .transitions import reported_completion
        node,occ=reported_completion(world,node,occ)
    world.interpretation_refs.extend(r['dependency'] for r in rows if r['dependency'])
    return node,occ
