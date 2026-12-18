"""Generate contrastive teaching episodes with novel role fillers. Fit only."""
from random import Random
def curriculum(train,n=768):
    from prose import split
    rng=Random(404)
    contexts=list(dict.fromkeys(r['text'] for r in train if r['split']=='mc_dev'))
    assert len(contexts)==14
    def word(upper=False):
        s=''.join(rng.choice('bdflmnprt')+rng.choice('aeiou') for i in range(rng.choice([2,2,3])))
        return s.title() if upper else s
    for i in range(n):
        a,b,town=word(True),word(True),word(True)
        prop,kind,pet,item,other,extra=[word() for _ in range(6)]
        num=rng.choice('one two three four five six seven eight nine ten'.split())
        verb,past=rng.choice([('bring','brought'),('eat','ate'),('take','took'),('get','got'),
                              ('carry','carried'),('make','made'),('catch','caught'),('buy','bought'),
                              ('find','found'),('see','saw'),('throw','threw'),('win','won'),('wear','wore')])
        if rng.random()<.4:
            verb=word()
            past=verb+'ed'
        action=word()
        pair=rng.choice([
            (f'{a} {past} a {item} in the {other}.',f'What did {a} {verb}?',item),
            (f'{a} {past} a {prop} {item} for {b}.',f'What did {a} {verb} for {b}?',prop+' '+item),
            (f'{a} really liked to {action} the {kind}.',f'What did {a} like to do?','to '+action+' the '+kind),
            (f'{a} and {b} {past} the {kind} in the {other}.',f'What did {a} and {b} {verb} in the {other}?',kind),
            (f'{a} {past} the {kind} in the {other}.',f'Who {past} the {kind}?',a),
            (f'Then {b} {past} a {kind} for {a}.',f'Who {past} a {kind} for {a}?',b),
            (f'The {kind} {past} a {item} for {a}.',f'Who {past} a {item} for {a}?',kind),
            (f'{a} {past} a {item} with {b}.',f'Who did {a} {verb} a {item} with?',b),
            (f'{a} lived in a {prop} {kind}.',f'Where did {a} live?',prop+' '+kind),
            (f'{b} lived in {town}.',f'Where does {b} live?',town),
            (f'{b} went to the {kind} with {a}.',f'Where did {b} go?',kind),
            (f'The {pet} was named {b}.',f'What was the name of the {pet}?',b),
            (f'{a} had a {pet} named {b}.',f"What was {a}’s {pet} called?",b),
            (f'{a} had a {prop} {kind}.',f'What color was the {kind}?',prop),
            (f'The {kind} was {prop}.',f'What color is the {kind}?',prop),
            (f'{a} had a {prop} {kind}.',f'What kind of {kind} did {a} have?',prop),
            (f'{a} {past} {num} {item}s on the {kind}.',f'How many {item}s did {a} {verb}?',num),
            (f'{a} was {num} years old.',f'How old was {a}?',num),
            (f'{a} was a {kind}.',f'What was {a}?',kind),
            (f'{a} was feeling very {prop}.',f'How did {a} feel?',prop),
            (f'They called the {pet} {a}.',f'What was the name of the {pet}?',a),
            (f'{a} had a {kind} because he liked the {pet}.',f'Why did {a} have a {kind}?','he liked the '+pet),
        ])
        sentence,q,label=pair
        fillers=[raw.strip() for _,raw in split(rng.choice(contexts))]
        start=rng.randrange(len(fillers))
        passage=fillers[start:start+7]+fillers[:3]
        passage.extend([f'{a} and {b} went to the {extra}.',f'The {other} was {extra}.',
                        f'{b} {past} the {other}.',f'{a} saw a {pet}.',sentence])
        rng.shuffle(passage)
        yield dict(text=' '.join(passage),q=q,refs=[label],split='simulated')
