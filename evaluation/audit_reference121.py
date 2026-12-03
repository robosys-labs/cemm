"""Independent source-reference audit: bounded domains, scope and correction."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from cemm_grounded import Engine, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import Domain, constraints, resolve
from cemm_grounded.language import Grounder
from cemm_grounded.meaning_graph import complete_native_island
from cemm_grounded.model import Var, encode
from cemm_grounded.reasoning import free_vars, substitute
from audit_meaning121 import digest, state
from intervention_m121 import runtime


PREFIX='A child has a box. An adult has a cup. A person has a bag. '
MATRIX='He opens a door and he closes a window.'


def reader(engine,text='',**kwargs):
    value=ContinuousMeaning(engine,situated=True,incremental=True,
                            relational_composition=True,**kwargs)
    if text:value.append(text)
    return value


def world_state(world):
    return {'entities':digest([(encode(r),asdict(e)) for r,e in world.entities.items()]),
            'claims':digest(world.claims),'history':digest(world.history),
            'events':digest(world.events)}


def descriptive(engine):
    world=engine.w.fork();world.chronological=False
    world.situated_reading=True;world.continuous_partial=True
    return world


def factored(reader):
    report=reader.inspect()
    return {'source':reader.text,
        'domains':[d for d in report['consensus']['semantic_dependencies']['reference_domains']
                   if d.get('basis')=='native_factored_reference'],
        'roots':[a for u in report['units'] for a in u['alternatives']
                 if a.get('reference_domains')],
        'entities':[{'reference':encode(r),'label':e.label}
                    for r,e in report['scene_base'].entities.items()]}


def main(output):
    receipt={'scope':__doc__,'runtime_before':runtime(),'checks':{}}
    checks=receipt['checks']
    with Engine(diagnostics=False) as engine:
        world=descriptive(engine)
        refs=[world.introduce('child'+str(i),'child',text='a child') for i in range(9)]
        before=world_state(world)
        rows,diag=complete_native_island(world,MATRIX,(),{'he':tuple(refs)},partial=True)
        receipt['nine_candidates_per_mention']={'source':MATRIX,'diagnostics':diag,
            'choices':[{'meaning':encode(c.node),'scope_open':c.scope_open,
                        'free_variables':encode(tuple(free_vars(c.node))),
                        'domains':[{'variable':encode(d.variable),
                                    'candidates':[encode(r) for r,_,_ in d.candidates]}
                                   for d in c.reference_domains]} for c in rows],
            'query_pure':before==world_state(world)}
        checks['large_domain_not_discarded']=(len(rows)==1 and len(rows[0].reference_domains)==2
            and all(len(d.candidates)==9 for d in rows[0].reference_domains)
            and rows[0].scope_open
            and diag.get('native_reference_domains',{}).get('joint_assignments_searched')==0)
        checks['large_domain_pure']=before==world_state(world)

        world=descriptive(engine)
        refs={k:world.introduce(k,k,text='a '+k)
              for k in ('child','adult','door','window','room','box','time')}
        first=Var('@source:0:2','entity');second=Var('@source:9:11','entity')
        domains={v:Domain(v,label,'entity',tuple((r,1.,True) for r in refs.values()))
                 for v,label in ((first,'He'),(second,'it'))}
        world.holes=dict(domains);world._decode_open_domains=dict(domains)
        world._decode_open_mode=True;world._decode_factor_domains=True;world.joint_binding=True
        world.source_reference_bindings={(0,2):first,(9,11):second}
        g=Grounder(world);text='He opens it';before=world_state(world)
        node,occurrence=g.decode_words(g.tokens(text),text);node=resolve(world,node)
        retained={v.name:[world.entities[r].label for r,_,_ in d.candidates]
                  for v,d in world._decode_open_domains.items()}
        receipt['role_filtering']={'source':text,'meaning':encode(node),'occurrence':occurrence,
            'domains':retained,'query_pure':before==world_state(world)}
        checks['roles_filter_only_proven_mismatch']=(set(retained[first.name])=={'child','adult','window'}
            and set(retained[second.name])=={'door','window','room','box'}
            and free_vars(node)=={first,second})
        checks['role_filtering_pure']=before==world_state(world)

        x=Var('@first','entity');y=Var('@second','entity');same=refs['room']
        domains={v:Domain(v,v.name,'entity',((same,1.,True),)) for v in (x,y)}
        world.holes=dict(domains);world._decode_open_domains=dict(domains)
        joint=atom('in',subject=x,object=y);retained_joint=resolve(world,joint,limit=2)
        receipt['joint_distinctness']={'meaning':encode(retained_joint),
            'domains':{v.name:[encode(r) for r,_,_ in d.candidates]
                       for v,d in world._decode_open_domains.items()},
            'joint_assignment_valid':constraints(world,substitute(joint,{x:same,y:same})),
            'local_constraint_budget':2}
        checks['singleton_is_not_identity_proof']=(retained_joint==joint
            and free_vars(retained_joint)=={x,y}
            and not receipt['joint_distinctness']['joint_assignment_valid'])

    receipt['scope_controls']=[]
    for name,text in [('positive',MATRIX),
        ('negative','He does not open a door and he does not close a window.'),
        ('modal','He may open a door and he may close a window.')]:
        with Engine(diagnostics=False) as engine:
            source=reader(engine,PREFIX+text);before=state(source,engine)
            retained=factored(source);query='Does the child open a door?'
            strict=source.ask(query);conversational=source.converse(query)
            row={'case':name,**retained,'query':query,'strict':strict,
                 'conversational':conversational,'query_pure':before==state(source,engine)}
            receipt['scope_controls'].append(row)
            checks[name+'_root_retained_without_admission']=(bool(retained['roots'])
                and all(a['scope_open'] for a in retained['roots'])
                and all(d['identity_resolved'] is False and not d['asserted']
                        and d['joint_satisfiability']=='unverified' and d['native_uses']
                        for d in retained['domains'])
                and strict['status']=='unknown' and conversational['status']=='unknown')
            checks[name+'_query_pure']=row['query_pure']

    with tempfile.TemporaryDirectory() as folder:
        database=Path(folder)/'references.db'
        with Engine(database,diagnostics=False) as engine:
            source=reader(engine,PREFIX+MATRIX,source_id='reference-audit')
            initial=factored(source)
        with Engine(database,diagnostics=False) as engine:
            source=reader(engine,source_id='reference-audit');reopened=factored(source)
            source.replace('A child has a box. He closes a door and he opens a window.')
            corrected=factored(source)
            corrected['removed_relation']=source.converse('Does the child open a door?')
            corrected['replacement_relation']=source.converse('Does the child close a door?')
            source.withdraw();withdrawn=factored(source)
            withdrawn['answer']=source.converse('Does the child close a door?')
        receipt['replay_correction']={'initial':initial,'reopened':reopened,
            'corrected':corrected,'withdrawn':withdrawn}
        checks['reopen_preserves_domains']=initial==reopened
        checks['correction_retracts_old_dependencies']=(not corrected['domains']
            and not ({e['label'] for e in corrected['entities']}&{'adult','cup','person','bag'})
            and corrected['removed_relation']['status']=='unknown'
            and corrected['replacement_relation']['status']=='supported')
        checks['withdraw_retracts_references']=not withdrawn['entities'] and not withdrawn['domains'] and withdrawn['answer']['status']=='unknown'
    receipt['runtime_after']=runtime();receipt['runtime_unchanged']=receipt['runtime_before']==receipt['runtime_after']
    receipt['all_checks_passed']=all(checks.values())
    Path(output).write_text(json.dumps(encode(receipt),indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'runtime_unchanged':receipt['runtime_unchanged'],
                      'all_checks_passed':receipt['all_checks_passed'],'checks':checks},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output')
    args=parser.parse_args();main(args.output)
