from run import *
stories=json.loads((Path(sys.argv[1])/'evaluation/age5_general_comprehension_v1.json').read_text())['stories']
tests=[]
def try_story(label,story,qs):
    c=Sapiens().read(story,source='story')
    print(label)
    for q in qs:
        d=c.decide(q)
        print(q,d.status,d.value,d.alternatives)
        tests.append(dict(label=label,story=story,question=q,decision=asdict(d),verified=c.verify(q,d)))
for s in stories:
    if s['id']=='A-literal':
        try_story(s['id'],s['story'],['What did Omar put in the big bag?','What did Lila put in the big bag?','What did Lila put in the small bag?'])
    if s['id']=='A-belief':
        try_story(s['id'],s['story'],['Where did Nia think the marble was?','Did Nia think the marble was in the basket?','Did Nia think the marble was in the box?','Where will Nia look for the marble first?'])
        try_story('implicit belief',s['story'].split(' Nia thought')[0],['Where will Nia look for the marble first?','Where is the marble really?'])
try_story('retell','Ada found a key. She opened the door with the key. Then she gave the key to Musa.',['Who found the key?','What did Ada open?','Who received the key?','What happened first?','What happened after Ada found the key?','Can you tell me the story in your own words?'])
try_story('social','Mia lost her ball. She was sad. Leo found the ball under a chair and gave it back to Mia. Mia smiled.',['Who lost the ball?','Who found the ball?','Where did Leo find the ball?','How did Mia feel when she lost the ball?','Why did Mia smile?','What happened after Leo found the ball?'])
save('extension.json',tests)
print('panel key',Counter(str(x['answers']) for s in stories for x in s['questions'] if x['answers'][0] in (True,False) and isinstance(x['answers'][0],bool)))
