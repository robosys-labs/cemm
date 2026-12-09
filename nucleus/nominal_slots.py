"""Native value slots and their source-owned nominal supplements."""
from .model import Atom,Form,Ref,atom


def copular_apposition(g,subject,words,text,*,query=False):
    """Retain a primary nominal value before an explicit apposition.

    The comma is a scope boundary, not a license to flatten the supplement
    into the primary label. An unknown supplement remains owned and open.
    """
    if query or g.w.chronological or not getattr(g.w,'active_reading',False):return None
    level=0;cut=None
    for i,word in enumerate(words):
        if word=='(':level+=1
        elif word==')':level-=1
        elif word==',' and level==0:cut=i;break
    if cut is None or cut<1 or cut+2>=len(words):return None
    primary=words[:cut];supplement=words[cut+1:]
    if supplement[0].lower() not in {'a','an'}:return None
    if len(primary)==1 and primary[0].lower() in g.w.seed['properties']:return None
    # The copula plus an explicitly nominal apposition supply the boundary
    # even when this is the first occurrence of a one-word value label.
    if not (g.nominal_boundary(primary,open_label=True) or
            len(primary)==1 and g.nominal_boundary(['the',*primary],open_label=True)):
        return None
    from .relational import contract
    from .reading import open_attachment
    trial=g.w.fork();gg=type(g)(trial)
    if (contract(trial,subject) or {}).get('referential_slot'):
        node=gg.pred(subject,['is',*primary],text,False,True)
        value=dict(node.roles).get('value') if isinstance(node,Atom) else None
    else:
        node=gg.nominal_classification(subject,primary,text,False,allow_label=True)
        value=gg.np(primary,text,concept=True,as_kind=True,allow_new=False,allow_label=True)
    if value is None:return None
    attachment=open_attachment(value,supplement,'nominal_apposition_open')
    g.w.__dict__.update(trial.__dict__)
    return Form('and',(node,attachment))


def owned_slot_rows(world,at=None):
    """A declared referential slot can retain an unfamiliar named value.

    The relation's native contract defines the roles. The exact source
    supplies their binding; unknown taxonomy is an interpretation dependency,
    not a reason to drop the explicitly described value or choose an owner.
    """
    from .situations import (active_constituents,descriptive_addresses,
        active_occurrence_dependencies,scoped_owned_projection)
    from .relational import contract,report
    from .grounding import constraints
    from .reasoning import free_vars
    at=world.step if at is None else at
    if not getattr(world,'active_reading',False):return
    for source,record in getattr(world,'active_roots',{}).items():
        for address,part,deps,preferred,scope in active_constituents(world,source,record,at=at):
            for path,node in descriptive_addresses(part,address,links=True,event_scope=True):
                if not isinstance(node,Atom) or node.predicate!='description_value':continue
                fields=dict(node.roles);slot=fields.get('subject');spec=contract(world,slot) or {}
                if (set(fields)!={'subject','value','mode'} or not spec.get('referential_slot')
                        or free_vars(node) or not constraints(world,node) or report(world,node,at)[0] is False):continue
                checked=active_occurrence_dependencies(world,source,record,path,deps,at)
                if checked is None:continue
                dependencies,_=checked
                owner={'source':source,'address':list(path),'trace':record['trace'],
                       'reference_preferred':True,'slot_value':{'binding':'explicit_source_roles',
                       'intrinsic_grounding_complete':report(world,node,at)[0] is True}}
                if scope is not None:node=atom('described_part',content=node,context=scope[1])
                yield scoped_owned_projection(world,node,owner),dependencies,'active_owned_slot_value',owner
