from run import *
from evaluation.age5_general_comprehension import value_matches,verify_seal
verify_seal()
panel=json.loads((Path(sys.argv[1])/'evaluation/age5_general_comprehension_v1.json').read_text())
rows=[]
for mode in ['one_read','split_same_source','split_distinct','batch_default']:
    rec=[]
    for story in panel['stories']:
        c=Sapiens()
        for n in range(1 if mode=='one_read' else story.get('repetitions',1)):
            label=f"{story['id']}:reading:{n+1}"
            if mode=='one_read':c.read(story['story'],source=label)
            elif mode=='batch_default':c.read(story['story'])
            else:
                for i,(s,offset) in enumerate(c.language.segment(story['story'])):
                    c.read(s,source=label if mode=='split_same_source' else f'{label}.{i}')
        for x in story['questions']:
            d=c.decide(x['question'])
            passed=value_matches(d.value,x['answers']) and d.status in x['statuses']
            rec.append(dict(mode=mode,id=x['id'],story=story['story'],question=x['question'],expected=x['answers'],statuses=x['statuses'],passed=passed,decision=asdict(d)))
    print(mode,sum(r['passed'] for r in rec),[(r['id'],r['decision']['status'],r['decision']['value']) for r in rec if not r['passed']],flush=True)
    rows.extend(rec)
save('controls.json',rows)
