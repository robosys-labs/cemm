"""External child-prose probe fixed before inspecting its results.

Source: Beatrix Potter, The Tale of Peter Rabbit, Project Gutenberg #14304.
The prose is preserved verbatim apart from joining illustration line breaks.
No answer choices are exposed to the reader.
"""
from __future__ import annotations
from dataclasses import asdict
import json

from cemm_sapiens import Sapiens

SOURCE='https://www.gutenberg.org/files/14304/14304-h/14304-h.htm'
PASSAGE="""Then old Mrs. Rabbit took a basket and her umbrella and went through the wood to the baker's. She bought a loaf of brown bread and five currant buns. Flopsy, Mopsy and Cotton-tail who were good little bunnies went down the lane together to gather blackberries. But Peter who was very naughty, ran straight away to Mr. McGregor's garden and squeezed under the gate! First he ate some lettuces and some French beans. And then he ate some radishes. And then, feeling rather sick, he went to look for some parsley. But round the end of a cucumber frame, whom should he meet but Mr. McGregor!"""
QUESTIONS=(
    ('Where did Mrs. Rabbit go?',"baker's"),
    ('What did Mrs. Rabbit take?','basket'),
    ('What did Mrs. Rabbit buy?','loaf of brown bread'),
    ('Who went down the lane?','Flopsy, Mopsy and Cotton-tail'),
    ('Where did Peter run?',"Mr. McGregor's garden"),
    ('Where did Peter squeeze?','under the gate'),
    ('What did Peter eat first?','lettuces and French beans'),
    ('What did Peter eat next?','radishes'),
    ('What did Peter look for?','parsley'),
    ('Who did Peter meet?','Mr. McGregor'),
)

def normalized(value):
    words=str(value or '').casefold().replace("'s",'').replace('.','').replace(',','').split()
    return ' '.join(x for x in words if x not in ('a','an','the'))

def run():
    child=Sapiens()
    child.read(PASSAGE,source='gutenberg-14304')
    rows=[]
    for question,expected in QUESTIONS:
        decision=child.decide(question)
        got=normalized(decision.value)
        want=normalized(expected)
        exact=got==want
        alternatives=' and '.join(normalized(x) for x in decision.alternatives)
        contains=bool(got and (got in want or want in got) or alternatives and
                      (alternatives in want or want in alternatives))
        rows.append(dict(question=question,expected=expected,decision=asdict(decision),
                         exact=exact,acceptable=exact or contains))
    return dict(source=SOURCE,passage=PASSAGE,language_fingerprint=child.language.fingerprint,
                claims=[dict(op=c.op,roles={k:child.current.display(v) for k,v in c.roles},
                             phase=c.phase,sign=c.sign) for c in child.current.claims],
                blocked=child.current.blocked,results=rows,
                summary=dict(exact=sum(x['exact'] for x in rows),
                             acceptable=sum(x['acceptable'] for x in rows),total=len(rows)))

if __name__=='__main__':print(json.dumps(run(),indent=2,ensure_ascii=False))
