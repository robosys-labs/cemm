"""An ephemeral proof names only decision IDs and spans in the current view."""
from dataclasses import dataclass

@dataclass(frozen=True,slots=True)
class Proof:
    l:int
    r:int
    role:str
    sites:tuple[int,...]
    rule:str
    relation:str=''
    anchors:tuple[str,...]=()
    dependencies:tuple=()

def compile_request(view,w,q,scope,frontier=None):
    """Produce one set of licensed alternatives. No scoring or text publication here."""
    from frames import bindings,open_roles,role_goal
    from prose import nominal_holes
    from language import tokenize
    from composition import compose_checks,named_roles
    from causality import causal_checks
    from alignment import directed,time_attachments
    causes,mandatory=causal_checks(view,w,q,scope,frontier)
    if mandatory:return causes,'causal',True,False,'require an explicit directed link to the requested event'
    if frontier is not None:
        from frontier import group_pointer
        collective=group_pointer(view,w,q,frontier)
        if collective is not None:
            return collective,'join',True,False,'collective reference with matching predicate and tense'
    joins,required,plural=compose_checks(view,w,q,scope,frontier)
    if required:return joins,'join',True,plural,'require every premise of the same referent path'
    goal,_=role_goal(view,tokenize(q),scope)
    if goal:
        slots,veto=bindings(view,w,q,scope,frontier)
        op,slot,args=goal
        anchors=tuple(k+'='+' '.join(x) for k,x in args.items())
        hits=[Proof(i,j,role,(w[i].site,),'inverse',op,anchors) for i,j,role in slots if role==slot]
        return joins+hits,'join' if joins else 'inverse',True,False,'require matching actor, operation and bound roles'
    if joins:return joins,'join',True,False,'require a live identity path'
    direct,blocked=directed(view,w,q,scope,frontier)
    if not direct and frontier is not None:
        direct=time_attachments(view,w,q,frontier)
    # The live session checks signed designations before substituting a name.
    if direct and frontier is None and tokenize(q)[0]=='who':direct=named_roles(view,w,scope,direct)
    if direct or blocked:
        route='join' if any(len(z.sites)>1 for z in direct) else 'role'
        return direct,route,True,False,'match actor, predicate and qualifiers on one occurrence'
    slots,veto=open_roles(w,q)
    if not slots and not veto:slots,veto=nominal_holes(w,q)
    return [Proof(i,j,role,(w[i].site,),'local role',role) for i,j,role in slots], 'inverse',bool(veto or slots),False,'check participant, polarity and clause'
