"""Status/readout adjudication of the authored development probes, not a blind corpus.
Binding checks here require a returned binding; they do not independently verify its identity.
A probable answer is counted only with its stated supported/denied outcome.
Run from evaluation/ after narrative114.py on both runtimes.
"""
import json
from pathlib import Path
LABELS={
    'temporal':['supported','supported','open_or_probable','unknown'],
    'adverb':['supported','supported','supported','unknown'],
    'conjunction':['supported','denied','supported'],
    'named':['supported','binding','supported','unknown'],
    'inflect':['unknown','partial_description','supported'],
    'regular':['binding','unknown','supported'],
    'part':['supported','supported','unknown','supported'],
    'near':['supported','supported','binding'],
    'alias':['supported','supported','binding'],
    'generic':['supported','supported','supported','unknown'],
    'scope':['unknown','supported','supported'],
    'long':['supported']*5+['unknown'],
}
def review(path):
    tally={};rows=[]
    for line in Path(path).read_text().splitlines():
        if line.startswith(' '):continue
        name,_,raw=line.strip().split(' ',2)
        probes=json.loads(raw)
        assert len(probes)==len(LABELS[name])
        for row,expect in zip(probes,LABELS[name]):
            q,status,*other=row;effective=other[0] if status=='probable' else status
            ok=(effective==expect if expect in {'supported','denied'} else status=='unknown' if expect=='unknown' else status in {'unknown','probable'} if expect=='open_or_probable' else status=='partial_description' if expect=='partial_description' else effective=='supported' and bool(other[-1]))
            key='controls' if expect in {'unknown','open_or_probable'} else 'answerable'
            a=tally.setdefault(key,[0,0]);a[0]+=ok;a[1]+=1
            rows.append({'case':name,'question':q,'expected':expect,'status':status,'outcome':effective,'pass':ok})
    return {'tally':tally,'rows':rows}
if __name__=='__main__':
    d=Path(__file__).parent
    report={version:review(d/f'narrative114_{version}.log') for version in ('m113','m114')}
    (d/'narrative114_review.json').write_text(json.dumps(report,indent=2)+'\n')
    print({k:v['tally'] for k,v in report.items()})
