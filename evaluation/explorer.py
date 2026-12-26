"""Build the self-contained offline reader audit from sealed predictions."""
from pathlib import Path
import json,argparse,sys
from matched import ROOT,prepare,source,actual,lines,read,digest
def build():
    parser=argparse.ArgumentParser()
    parser.add_argument('--bundle',type=Path,default=ROOT.parent/'bundle')
    parser.add_argument('--alt',type=Path,default=ROOT.parent/'alternate/cemm-sapiens-1.1.0')
    parser.add_argument('--out',type=Path,default=ROOT/'CEMM_Sapiens_1.2_Traces.html')
    a=parser.parse_args()
    sys.path.insert(0,str(a.bundle.resolve()/'U5'))
    from scoring import metric
    sys.path.insert(0,str(ROOT))
    from cemm_sapiens.facade import segment
    truth=source(a)
    base=ROOT/'results/matched'
    def table(n):
        p=base/(n+'.jsonl')
        if n!='comparison':assert digest(p.read_bytes())==read(base/(n+'.seal.json'))['predictions']
        return {r['id']:r for r in lines(p)}
    comparison=table('comparison')
    evidence={k:table(k) for k in ('rc3','alt','candidate','proposals')}
    stories={}
    rows=[]
    for i,r in comparison.items():
        src=truth[i]
        stories[r['doc']]=[s for s,_ in segment(src['text'])]
        row=dict(id=i,question=src['q'],refs=src['refs'],doc=r['doc'],source=r['source_id'],panel=r['panel'])
        for k in ('rc3','u5','alt','candidate'):
            rec=r[k]
            row[k]=dict(a=rec['answer'],ok=rec['exact'],s=rec['status'],route=rec.get('route'),stage=rec.get('stage'))
        for k in ('predict','retrieve'):
            rec=evidence['proposals'][i][k]
            row[k]=dict(a=rec['value'],ok=int(metric(actual(rec['value']),src['refs'])[0]),s=rec['status'],
                        route=rec['route'],span=rec['spans'][:1])
        for k in ('rc3','candidate'):
            tr=evidence[k][i]
            attempt=tr.get('executed_attempt') or tr.get('best_attempt') or {}
            row[k].update(missing=tr['missing'],events=tr['events'],states=tr['states'],atom=attempt,
                trace=tr['program'][:3],evidence=tr['evidence'],proof=tr['proof'])
        alt=evidence['alt'][i]
        row['alt'].update({k:alt.get(k) for k in ['query_predicate','query_requested_role','query_constraints','missing','error'] if alt.get(k)})
        rows.append(row)
    data=json.dumps(dict(stories=stories,rows=rows),ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    template=Path(__file__).with_name('explorer.template.html').read_text()
    a.out.write_text(template.replace('__DATA__',data))
    print(len(rows),'question traces and',len(stories),'distinct passages.')
if __name__=='__main__':build()
