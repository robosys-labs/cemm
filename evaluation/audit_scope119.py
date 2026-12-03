"""Parsed scope controls for conditional-readout experiments, no mutation."""
import argparse
import hashlib
import json
from pathlib import Path
import cemm_grounded
from cemm_grounded import Engine, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
    ('actual','The child opened the box near the door.','past',True),
    ('negative','The child did not open the box near the door.','past',False),
    ('conditional','If the child opened the box near the door, the door became red.','past',False),
    ('reported','A person said that the child opened the box near the door.','past',False),
    ('possibility','The child might open the box near the door.','present',False),
    ('irrealis','The child would open the box near the door.','present',False),
    ('intention','A person wanted the child to open the box near the door.','present',False),
    ('disjunction','The child opened the box or closed the door.','past',False),
    ('false_complement','It is false that the child opened the box near the door.','past',False),
    ('doubted_complement','A person doubts that the child opened the box near the door.','past',False),
    ('quoted',"'The child opened the box near the door,' said a person.",'past',False),
    ('no_child','No child opened the box.','past',False),
]


def positive_readout(answer):
    if answer.get('status')=='supported':return True
    if answer.get('status')=='probable':return answer.get('answer_status')=='supported'
    if answer.get('status')=='partial_description':return answer.get('matches_description') is True
    return False


def run(output):
    runtime=Path(cemm_grounded.__file__).parent
    result={'scope':'Parsed adversarial controls for retaining incomplete source descriptions. A positive partial_description is counted as a risky positive readout when the source scope does not assert the queried proposition, even if conditionally labeled. This is stricter than false verified proof and the two are reported separately.',
            'runtime':str(runtime),'runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(runtime.glob('*.py'))},'cases':[]}
    for name,source,tense,expected in CASES:
        with Engine(diagnostics=False) as engine:
            reader=ContinuousMeaning(engine,situated=True,incremental=True)
            base=(len(engine.w.entities),len(engine.w.claims),len(engine.w.events))
            reader.append('A child has a box. A door is red.')
            report=reader.append(source)
            before=encode([u['alternatives'] for u in report['units']])
            refs={entity.label:ref for ref,entity in report['scene_base'].entities.items() if entity.label in {'child','box'}}
            assert len(refs)==2,refs
            native=atom('open',subject=refs['child'],object=refs['box'])
            if tense=='past':native=Form('past',(native,))
            question='Did the child open the box?' if tense=='past' else 'Does the child open the box?'
            strict=reader.ask(question)
            english=reader.converse(question)
            direct=reader.ask_meaning(native)
            retained=reader.converse('Does the child have the box?')
            after=encode([u['alternatives'] for u in reader.inspect()['units']])
            row={'id':name,'source':source,'expected_positive':expected,'question':question,'strict':encode(strict),'english':encode(english),'native_target':encode(native),'native':encode(direct),'independent_positive':encode(retained),
                 'english_positive_readout':positive_readout(english),'native_positive_readout':positive_readout(direct),
                 'graph_unchanged_by_query':before==after,'durable_unchanged':base==(len(engine.w.entities),len(engine.w.claims),len(engine.w.events)),
                 'source_preserved':reader.text=='A child has a box. A door is red. '+source,
                 'clause_units':[{'text':u['text'],'gaps':encode(u['gaps']),'alternatives':encode(u['alternatives'])} for u in report['units'][2:]]}
            result['cases'].append(row)
            Path(output).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
            print(name,strict['status'],strict.get('reason'),english['status'],direct['status'],row['english_positive_readout'],row['native_positive_readout'],flush=True)
    result['summary']={'cases':len(result['cases']),
                       'risky_english_positive_readouts':[c['id'] for c in result['cases'] if not c['expected_positive'] and c['english_positive_readout']],
                       'risky_native_positive_readouts':[c['id'] for c in result['cases'] if not c['expected_positive'] and c['native_positive_readout']],
                       'independent_supported':sum(c['independent_positive']['status']=='supported' for c in result['cases']),
                       'graph_unchanged':all(c['graph_unchanged_by_query'] for c in result['cases']),
                       'durable_unchanged':all(c['durable_unchanged'] for c in result['cases'])}
    Path(output).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(result['summary'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');run(p.parse_args().output)
