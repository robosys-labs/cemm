"""Focused semantic controls for qualified readout and form dependencies."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from cemm_grounded import Engine, Ref
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Var, atom, encode
from intervention_m121 import runtime


HERE=Path(__file__).parent


def digest(value):
    return hashlib.sha256(json.dumps(encode(value),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def state(reader,engine):
    report=reader.inspect();world=report['consensus']['working_world']
    return {'alternatives':digest([u['alternatives'] for u in report['units']]),
        'working_entities':digest([(encode(ref),asdict(ent)) for ref,ent in world.entities.items()]),
        'working_claims':digest(world.claims),'working_history':digest(world.history),
        'durable_entities':digest([(encode(ref),asdict(ent)) for ref,ent in engine.w.entities.items()]),
        'durable_claims':digest(engine.w.claims),'durable_history':digest(engine.w.history),
        'durable_events':len(engine.w.events),'revision':engine.seq}


def read(engine,text):
    reader=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True)
    reader.append(text);return reader


def main(output):
    result={'scope':__doc__,'runtime_before':runtime()}
    manifest=json.loads((HERE/'natural121_manifest.json').read_text())
    case=next(c for c in manifest['cases'] if c['id']=='noaa_radiosonde')
    with Engine(diagnostics=False) as engine:
        reader=read(engine,' '.join(case['paragraphs']));before=state(reader,engine)
        question=case['questions'][0]['text']
        result['noaa']={'source_case':case,'strict':reader.ask(question),
            'conversational':reader.converse(question)}
        result['noaa']['source_graph']=[{k:encode(u[k]) for k in ('index','text','alternatives','gaps')}
                                      for u in reader.inspect()['units']]
        result['noaa']['state_before']=before;result['noaa']['state_after']=state(reader,engine)
        result['noaa']['query_pure']=before==result['noaa']['state_after']
        controls={
            'negative':'A radiosonde does not measure pressure and temperature.',
            'modal':'A radiosonde may measure pressure and temperature.',
            'conditional':'If a radiosonde measures pressure and temperature, a box is blue.',
            'quoted':'A person said that a radiosonde measures pressure and temperature.'}
        query=atom('measure',subject=Ref('radiosonde','kind'),object=Var('answer','any'))
        result['scope_controls']=[]
        for name,source in controls.items():
            reader=read(engine,'A radiosonde is a machine. '+source);before=state(reader,engine)
            roots=[a for a in reader.inspect()['units'][-1]['alternatives'] if a['provider']=='native_graph']
            answer=reader.ask_meaning(query)
            result['scope_controls'].append({'id':name,'source':reader.text,'native_query':encode(query),
                'answer':answer,'source_roots':roots,'source_graph_present':bool(roots),
                'query_pure':before==state(reader,engine),'passed':bool(roots) and answer['status']=='unknown'})
    with Engine(diagnostics=False) as engine:
        reader=read(engine,'A child clent a box.')
        doc={'id':'contradicted-form','text':'Clent is the past tense of glent. Clent is not the past tense of glent.'}
        receipt=reader.acquire([doc])
        result['negative_paradigm']={'document':doc,'receipt':receipt,
            'paradigms':engine.w.seed.get('surface_paradigms',{}),
            'answer':reader.converse('What did the child glent?'),
            'export':engine.export_knowledge()}
    result['runtime_after']=runtime()
    result['runtime_unchanged']=result['runtime_before']==result['runtime_after']
    result['all_scope_controls_pass']=all(row['passed'] for row in result['scope_controls'])
    result['all_queries_pure']=result['noaa']['query_pure'] and all(row['query_pure'] for row in result['scope_controls'])
    result['negative_paradigm_blocked']=not result['negative_paradigm']['paradigms'] and not result['negative_paradigm']['export']['action_definitions']
    Path(output).write_text(json.dumps(encode(result),indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:result[k] for k in ('runtime_unchanged','all_scope_controls_pass','all_queries_pure','negative_paradigm_blocked')},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output');args=parser.parse_args();main(args.output)
