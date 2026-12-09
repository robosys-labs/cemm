"""Existential descriptions of explicitly introduced narrative participants.

An event and its own introduced noun share source and temporal scope. Their
existential abstraction uses that local evidence, without joining arbitrary
historical facts or promoting a past category to current taxonomy.
"""
from itertools import combinations

from .model import Atom,Form,Ref,Var,atom,encode


def owned_rows(world, at):
    from .situations import active_constituents,active_occurrence_dependencies
    from .transitions import role_types,role_shape
    from .reasoning import free_vars

    introduced={}
    for ref,entity in world.entities.items():
        trace=world.traces.get(entity.introduction)
        if (entity.provisional and entity.declared_kind and trace is not None and trace.step<=at):
            introduced.setdefault(trace.input_id,{})[ref]=entity

    def positive(node,path,depth=0):
        if depth>16:return
        if isinstance(node,Form):
            if node.op in {'and','contrast'}:
                for i,child in enumerate(node.args):yield from positive(child,(*path,i),depth+1)
            elif node.op=='past' and node.var is None:
                yield from positive(node.args[0],(*path,0),depth+1)
            return
        if not isinstance(node,Atom):return
        fields=dict(node.roles)
        if node.predicate=='qualified' and fields.get('occurrence') is False:
            yield from positive(fields.get('content'),(*path,'content'),depth+1)
        elif node.predicate in world.seed['frames'] and not free_vars(node):
            yield path,node

    for source,record in getattr(world,'active_roots',{}).items():
        local=introduced.get(source,{})
        if not local:continue
        seen=set()
        for address,part,deps,preferred,scope in active_constituents(world,source,record,at=at):
            for path,frame in positive(part,address):
                if path in seen:continue
                seen.add(path)
                spec=world.seed['frames'][frame.predicate];fields=dict(frame.roles)
                if not role_shape(spec,fields):continue
                types=role_types(spec)
                refs=tuple(dict.fromkeys(value for role,value in frame.roles
                           if isinstance(value,Ref) and value in local
                           and types.get(role) not in {None,'meaning','reference'}
                           and not types[role].startswith('sort:')))
                if not refs or len(refs)>4:continue
                checked=active_occurrence_dependencies(world,source,record,path,deps,at)
                if checked is None:continue
                dependencies,_=checked
                for size in range(1,len(refs)+1):
                    for subset in combinations(refs,size):
                        variables={ref:Var('@owned_role:'+str(i),'entity') for i,ref in enumerate(subset)}
                        node=atom(frame.predicate,**{role:variables.get(value,value) for role,value in frame.roles})
                        for ref in reversed(subset):
                            node=Form('exists',(node,),variables[ref],Ref(local[ref].declared_kind,'kind'))
                        if scope is not None:node=atom('described_part',content=node,context=scope[1])
                        yield node,tuple(dict.fromkeys((*dependencies,*(local[ref].introduction for ref in subset)))),\
                            'active_owned_episodic_existential',{
                                'source':source,'address':path,'trace':record['trace'],
                                'reference_preferred':True,
                                'existential_descriptions':[{'participant':encode(ref),
                                    'domain':encode(Ref(local[ref].declared_kind,'kind')),
                                    'introduction':local[ref].introduction} for ref in subset]}
