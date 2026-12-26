from run import *
from itertools import permutations
rows=[]
def test(group,story,qs):
    c=Sapiens().read(story,source='story')
    for q,expected in qs:
        r=check(c,q,expected)
        r['verified']=c.verify(q,c.decide(q))
        rows.append(dict(group=group,story=story,**r))
for a,b in [('Ada','Mia'),('Lila','Omar'),('Eva','Leo'),('Kofi','Zuri')]:
    for x,y in [(a,b),(b,a)]:
        test('role',f'{x} put a shell in a box. {y} put a coin in a cup.',[(f'What did {x} put in the box?','shell'),(f'What did {y} put in the box?',None),(f'What did {y} put in the cup?','coin'),(f'What did {x} put in the cup?',None)])
    for actual in ('box','cup'):
        test('belief',f'{a} thought the coin was in the cup. The coin was in the {actual}.',[(f'Where did {a} think the coin was?','cup'),(f'Did {a} think the coin was in the cup?',True),('Where is the coin really?',actual)])
    for spot in ['shelf','table']:
        test('ending',f'{a} put a ball in the box. {b} moved the ball to the {spot}.',[('Where is the ball now?',spot),('Who moved the ball?',b)])
for x,y,z in permutations(['red','blue','green']):
    test('time',f'In the morning the ball was {x}. At lunch Ada painted the ball {y}. In the evening Ada painted the ball {z}.',[('What color was the ball before lunch?',x),('What color was the ball just before the evening?',y),('What color is the ball now?',z)])
for g in dict.fromkeys(x['group'] for x in rows):
    sub=[x for x in rows if x['group']==g]
    print(g,Counter((x['expected'] is None,x['grade']) for x in sub),'wrong verified',sum(x['grade']=='wrong' and x['verified'] for x in sub))
    for x in sub:
        if x['grade']=='wrong':print(x['question'],x['decision']['value'])
save('contrasts.json',rows)
