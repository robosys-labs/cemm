"""Paired local latency probe; run serially with each package on PYTHONPATH.

This measures extra work as previously discarded interpretations are retained.
It is not a throughput benchmark or a comparison at equal answer quality.
"""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning


CASES={
    'known_partial':('A child opens a box and daxes the box. The box is blue.',
                     ['Is the box blue?','Does the child open the box?']),
    'opaque_alternatives':('A norvel is blue. A norvel is gray. It is warm.',
                           ['Is a norvel blue?','Is the gray norvel warm?','Is the blue norvel warm?']),
    'location_continuity':('A box is in a room. It is blue. A child opens the box.',
                            ['Where is the box?','Is the box blue?']),
}


def run():
    result={}
    for name,(text,questions) in CASES.items():
        rows=[]
        for _ in range(3):
            with Engine(diagnostics=False) as engine:
                reader=ContinuousMeaning(engine,situated=True,incremental=True)
                start=perf_counter();reader.append(text);read=perf_counter()-start
                start=perf_counter();answers=[reader.converse(q) for q in questions];ask=perf_counter()-start
                rows.append({'read_ms':read*1000,'questions_ms':ask*1000,
                    'answers':[{'status':a['status'],'answer_status':a.get('answer_status'),
                                'evidence_level':a.get('evidence_level')} for a in answers]})
        result[name]={'source':text,'questions':questions,'runs':rows,
                      'median_read_ms':median(r['read_ms'] for r in rows),
                      'median_questions_ms':median(r['questions_ms'] for r in rows)}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output');args=parser.parse_args()
    Path(args.output).write_text(json.dumps(run(),indent=2)+'\n')
