"""Original Rabbit prose with independent explicit form evidence only.

This is a learning intervention, not an untaught corpus score. No take/buy
meaning, animal gender, name equivalence, or source paraphrase is supplied.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time

import cemm_grounded
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode


HERE=Path(__file__).parent
FORMS=[{'id':'explicit-form-evidence',
        'text':'Took is the past tense of take. Bought is the past tense of buy.'}]


def digest(value):
    return hashlib.sha256(json.dumps(encode(value),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def runtime():
    root=Path(cemm_grounded.__file__).parent
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.iterdir()) if p.suffix in {'.py','.json'}}


def phase(reader,case):
    started=time.perf_counter();result=reader.inspect()
    graph_before=digest([u['alternatives'] for u in result['units']])
    questions=[]
    for q in case['questions']:
        questions.append({**q,'strict':encode(reader.ask(q['text'])),
                          'conversational':encode(reader.converse(q['text']))})
    return {'questions':questions,'source':reader.text,
        'source_unchanged':reader.text==' '.join(case['paragraphs']),
        'source_graph_unchanged_by_questions':graph_before==digest([u['alternatives'] for u in reader.inspect()['units']]),
        'units':[{k:encode(u[k]) for k in ('index','text','alternatives','gaps','graph_diagnostics','source_activation') if k in u}
                 for u in result['units']],
        'learning_needs':reader.learning_needs(),
        'operation_dependencies':encode(result['consensus'].get('operation_dependencies',[])),
        'seconds':time.perf_counter()-started}


def run(output):
    raw=(HERE/'realistic91_manifest.json').read_bytes()
    case=next(c for c in json.loads(raw) if c['id']=='rabbit')
    result={'scope':__doc__,'source_manifest_sha256':hashlib.sha256(raw).hexdigest(),
            'case':case,'approved_documents':FORMS,'runtime_before':runtime(),'phases':{}}
    with tempfile.TemporaryDirectory() as directory:
        database=Path(directory)/'intervention.db'
        with Engine(database,diagnostics=False) as engine:
            initial=(len(engine.w.entities),len(engine.w.claims),len(engine.w.events))
            reader=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True,
                                     source_id='original-rabbit')
            for paragraph in case['paragraphs']:reader.append(paragraph)
            result['phases']['before_forms']=phase(reader,case)
            result['acquisition']=encode(reader.acquire(FORMS))
            result['phases']['after_forms']=phase(reader,case)
            result['surface_paradigms']=encode(engine.w.seed.get('surface_paradigms',{}))
            result['no_action_meanings_added']=all(surface not in engine.w.forms for surface in ('take','took','buy','bought'))
            result['durable_world_unchanged']=initial==(len(engine.w.entities),len(engine.w.claims),len(engine.w.events))
        with Engine(database,diagnostics=False) as engine:
            reader=ContinuousMeaning(engine,situated=True,incremental=True,relational_composition=True,
                                     source_id='original-rabbit')
            result['phases']['after_reopen']=phase(reader,case)
            for surface in ('took','bought'):
                if surface in engine.definitions:engine.withdraw_lesson(surface)
            result['phases']['after_form_withdrawal']=phase(reader,case)
            result['surface_dependencies_withdrawn']=not any(s in engine.w.seed.get('surface_paradigms',{}) for s in ('took','bought'))
    result['runtime_after']=runtime()
    result['runtime_unchanged_during_run']=result['runtime_before']==result['runtime_after']
    result['summary']={name:[{'question':q['text'],'status':q['conversational']['status'],
                            'reason':q['conversational'].get('reason'),
                            'matches_description':q['conversational'].get('matches_description'),
                            'identity_resolved':q['conversational'].get('identity_resolved')}
                           for q in values['questions']] for name,values in result['phases'].items()}
    Path(output).write_text(json.dumps(encode(result),ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result['summary'],indent=2),flush=True)
    print('runtime_unchanged_during_run',result['runtime_unchanged_during_run'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output');arguments=parser.parse_args()
    run(arguments.output)
