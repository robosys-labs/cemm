"""An opt-in lexical interface to native terms, not an additional truth engine.

Explicit bindings supply semantic pieces. Typed role assignment uses the shared
nucleus; scope operators have explicit operand boundaries. No English fallback.
"""
import re
from .model import Ref, Var, Atom, Form, atom, encode, decode
from .world import Gap
from .grounding import constraints, role_assignments, construct_operand
from .decoding_trace import SourceToken

WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*", re.UNICODE)
UNARY={'not','possible','capable','permitted','obligatory','necessary','future','past','perfect','ongoing'}
JOINS={'and','or'}

def validate_piece(seed, piece):
    from .transitions import state_value
    if not isinstance(piece,dict):raise Gap('native_piece_required')
    typ=piece.get('type')
    fields={'kind':{'type','name'},'property':{'type','dimension','value'},'action':{'type','frame','completed','role_order'},'operator':{'type','op'},'computation':{'type','operation'}}
    if typ not in fields or not set(piece)<=fields[typ]:raise Gap('native_piece_fields')
    if typ=='kind':
        if piece.get('name') not in seed['kinds']:raise Gap('native_kind_unknown')
    elif typ=='property':
        dim=piece.get('dimension')
        if dim not in seed['dimensions'] and dim not in {v[0] for v in seed['properties'].values()}:raise Gap('native_dimension_unknown')
        if 'value' not in piece:raise Gap('native_value_required')
        value=decode(piece['value']) if isinstance(piece['value'],dict) else piece['value']
        piece={**piece,'value':encode(state_value(seed,dim,value))}
    elif typ=='action':
        spec=seed['frames'].get(piece.get('frame'))
        if not spec or 'meaning' in spec['roles'].values() or piece['frame']=='property_change':raise Gap('native_frame_unknown_or_open')
        if type(piece.get('completed',False)) is not bool:raise Gap('native_completion_type')
        order=piece.get('role_order')
        if order is not None and (not isinstance(order,list) or len(order)!=len(spec['roles']) or set(order)!=set(spec['roles'])):raise Gap('native_role_order')
    elif typ=='computation':
        from .computation import BINARY_OPERATIONS
        if piece.get('operation') not in BINARY_OPERATIONS:raise Gap('native_computation_unknown')
    elif piece.get('op') not in UNARY|JOINS:raise Gap('native_operator_unknown')
    return piece

def scan(world,text):
    # Exact lexemes, including Unicode. Punctuation is not silently consumed.
    offset=len(text)-len(text.lstrip());body=text.strip()
    if body[-1:] in {'.','?','!'}:body=body[:-1]
    matches=list(WORD.finditer(body));last=0;rows=[];unknown=[]
    if not matches or len(matches)>80:raise Gap('native_token_budget')
    for m in matches:
        if body[last:m.start()].strip():raise Gap('native_punctuation_unowned')
        last=m.end();surface=m.group().casefold();entry=world.native_words.get(surface)
        # Introduced entity labels are not lexical category names.
        identities=[r for r,e in world.entities.items() if e.label==surface and not e.provisional]
        if entry and identities:raise Gap('native_lexical_identity_collision',{'surface':surface})
        if entry:pieces=[entry['piece']];dep=entry['id']
        elif identities:pieces=[{'type':'entity','ref':encode(r)} for r in identities];dep=None
        else:pieces=[];dep=None
        row={'surface':surface,'span':[offset+m.start(),offset+m.end()],'pieces':pieces,'dependency':dep}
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
    def piece(t):return next(iter(row(t)['pieces']),{})
    def op(t):return piece(t).get('op') if piece(t).get('type')=='operator' else None
    def close(parts,depth=0):
        if not parts or depth>12:raise Gap('native_scope_boundary')
        def operand(child,role):
            if not child:raise Gap('native_scope_boundary')
            if query:return close(child,depth+1)
            return construct_operand(world,child,lambda ts,_:close(ts,depth+1),None,role,
                                     recover=lambda exc:str(exc)=='native_unbound')
        if op(parts[0]) in UNARY:
            node,occ=operand(parts[1:],'native_operand');return Form(op(parts[0]),(Form('past',(node,)) if occ else node,)),False
        joins=[i for i,p in enumerate(parts) if op(p) in JOINS]
        if joins:
            if len({op(parts[i]) for i in joins})!=1:raise Gap('native_join_ambiguous')
            sub=[];start=0
            for i in joins+[len(parts)]:sub.append(operand(parts[start:i],'native_operand'));start=i+1
            if op(parts[joins[0]])=='or':
                return Form('or',tuple(Form('past',(n,)) if o else n for n,o in sub)),False
            from .reading import conjunction
            return conjunction(*sub)
        unknowns=[row(t) for t in parts if not row(t)['pieces']]
        if unknowns:raise Gap('native_unbound',{'anchors':[row(t) for t in parts],'unknowns':unknowns})
        parts=[piece(t) for t in parts]
        if any(p['type'] in {'operator','computation'} for p in parts):raise Gap('native_operator_unowned')
        refs=[Ref(p['name'],'kind') if p['type']=='kind' else decode(p['ref']) for p in parts if p['type'] in {'kind','entity'}]
        properties=[p for p in parts if p['type']=='property'];actions=[p for p in parts if p['type']=='action']
        if len(refs)==1 and len(properties)==1 and not actions:
            p=properties[0];value=decode(p['value']) if isinstance(p['value'],dict) else p['value']
            node=world.normalize(atom('state',subject=refs[0],dimension=p['dimension'],value=value))
            if not constraints(world,node):raise Gap('native_state_incompatible')
            return node,False
        if len(actions)==1 and not properties:
            p=actions[0];choices=role_assignments(world,p['frame'],refs,order=p.get('role_order'))
            if len(choices)!=1:
                raise Gap('native_roles_ambiguous' if choices else 'native_roles_incompatible',{'alternatives':[encode(n) for n in choices]})
            node=choices[0];spec=world.seed['frames'][p['frame']]
            # A unique compatible assignment is not enough if its types are
            # still ungrounded; do not promote a missing category to a fact.
            if any(world.compatibility(v,spec['roles'][r]) is not True for r,v in node.roles):raise Gap('native_roles_ungrounded',{'meaning':encode(node)})
            completed=p.get('completed',False) and not spec.get('stative')
            return (Form('past',(node,)),False) if query and completed else (node,completed)
        raise Gap('native_piece_composition_unresolved')
    node,occ=close(tokens)
    world.interpretation_refs.extend(r['dependency'] for r in rows if r['dependency'])
    return node,occ
