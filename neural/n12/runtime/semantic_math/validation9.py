"""Evidence independent of the current hypothesis. Never submit the proposed literal as an observation."""
from .truth import Evidence,Validity,Literal,atom,project
from .values import q
def validate(operator,role,identity,observed):
    if not operator or not role or not identity:return 'unknown',[]
    query=atom('op:event',**{'role:predicate':operator,'role:'+role:identity})
    now=q(0,'s');context='ctx:reading'
    rows=[];sites=[]
    for site,lit,positive in observed:
        if lit.atom.operator!='op:event':continue
        args=dict(lit.atom.args)
        if args.get('role:predicate')!=operator:continue
        if 'role:'+role in args and args['role:'+role]!=identity:continue
        rows.append(Evidence('obs:'+str(len(rows)),Literal(lit.atom,positive),context,Validity(now),now,'source:'+str(site),'placement:reading',mode='attributed'))
        sites.append(site)
    if not rows:return 'unknown',[]
    if len(rows)>128:return 'incomplete',[]
    z=project(rows,[],context,now,now,1)
    return (z.status(query) if z.complete else 'incomplete'),sorted(set(sites))
