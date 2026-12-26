from run import *
out=[]
def probe(label,story,questions,mode='batch',action=None):
    c=Sapiens()
    if mode=='split':
        for i,s in enumerate(story.split('. ')):c.read(s.rstrip('.')+'.',source='s'+str(i+1))
    else:c.read(story,source='story')
    if action:action(c)
    v=c.current
    print(label,mode,story)
    print(' effects',list(c.language.learned_effects),'causes',[(x.cause,x.effect,x.kind,x.confidence) for x in v.k.causes.values()])
    row=dict(label=label,mode=mode,story=story,questions=[],**snapshot(c),effects=c.language.learned_effects,causes=[asdict(x) for x in v.k.causes.values()],quantities=[asdict(x) for x in v.k.quantities])
    for q in questions:
        d=c.decide(q)
        verified=c.verify(q,d)
        print(' ',q,'=>',d.status,d.value, d.missing,verified)
        row['questions'].append(dict(q=q,d=asdict(d),verified=verified))
    out.append(row)
for name in ('Ben','Eva'):
    probe('actor',cases[1]['story'],[f'What did {name} put in the cup?',f'What did {name} put in the box?',f'Did {name} put the coin in the cup?',f'Where did {name} put the coin?'])
for loc in ('box','cup'):
    probe('context',f'Ben thought the coin was in the cup. The coin was in the {loc}.',['Where did Ben think the coin was?','Did Ben think the coin was in the cup?','Did Ben think the coin was in the box?','Where is the coin really?'])
probe('time',cases[7]['story'],['What color was the ball '+x+'?' for x in ['before lunch','before the evening','after lunch','after the evening','before breakfast','after breakfast','just before the evening']]+['What color is the ball now?'])
for s in ['When the bird sang, Ada opened the door.','When Leo ate the apple, Ada opened the door.','Ada opened the door because Leo knocked.','When Leo carried a drum, Ada opened the door.','Ada opened the door. Leo carried a drum.']:
    probe('cause',s,['Why did Ada open the door?'])
for i,unit,name,to in [(10,'apples','Ada','Ben'),(11,'shells','Mia','Leo')]:
    probe('quantity',cases[i]['story'],[f'How many {unit} {aux} {name} {pred}?' for aux,pred in [('did','have at first'),('does','have now'),('does','have left'),('does','have'),('did','give to '+to)]]+[f'How many {unit} did {to} receive?',f'How many {unit} does {to} have?'])
for m in ('batch','split'):
    probe('learning',cases[-1]['story'],[q for q,e in cases[-1]['items']],mode=m)
for idx in (1,2,3,4):
    probe('withdraw '+str(idx),cases[-1]['story'],[cases[-1]['items'][0][0]],action=lambda c:c.withdraw(idx))
probe('correct',cases[-1]['story'],[cases[-1]['items'][0][0]],action=lambda c:c.correct(2,'After that Ada still had the cup.',source='correction'))
for x in ('did not stand','stood'):
    probe('tool','Ayo wanted the kite from a high shelf. He carried a stool beside the shelf. He '+x+' on the stool. He took the kite.',['What helped Ayo reach the kite?','Why did Ayo carry the stool to the shelf?'])
probe('goal','Ayo wanted the kite from a high shelf. He carried a stool beside the shelf. He stood on the stool and took the kite.',['Why did Ayo carry the drum to the garden?','Why did Ayo carry the stool to the shelf?','What helped Ayo reach the kite?'])
save('diagnostics.json',out)
