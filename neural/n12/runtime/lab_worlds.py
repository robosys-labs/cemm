"""Environment adapters. No policies or CEMM rule descriptions are supplied to the learner."""
from cemm import Scene,Reading
import sqlite3,random
from itertools import combinations

class Registry:
    """Each offered attempt runs against a fresh in-memory database."""
    def __init__(self,unique,seed):
        self.unique=unique
        rng=random.Random(seed)
        self.columns=rng.sample(['handle','address','code','alias'],4)
        self.fields=rng.sample(['seen_'+c for c in self.columns],4)
        self.name='v'+str(rng.randrange(10**7))
        self.calls=[]
        self.rng=rng
    def case(self,x,new='probe'):
        who=new+str(x)
        flags=[('seen_'+c,who,bool(x>>i&1)) for i,c in enumerate(self.columns)]
        flags.sort(key=lambda r:self.fields.index(r[0]))
        return Scene(self.name,{'subject':who},[('accepted',who,False),*flags],[('accepted',who)])
    def observe(self,x,c):
        # User data is never accessed. The only side effect is inside :memory:.
        if c!=self.case(x):raise ValueError('observation outside experiment')
        self.calls.append(x)
        return Reading((self.execute(x),),'SQLite')
    def setup(self,db):
        cols=self.columns
        names=','.join(cols)
        constraints=''.join(', UNIQUE ('+','.join(cols[i] for i in group)+')' for group in self.unique)
        db.execute('CREATE TABLE entry ('+names+constraints+')')
    def execute(self,x):
        db=sqlite3.connect(':memory:')
        try:
            self.setup(db)
            db.execute('INSERT INTO entry VALUES (?,?,?,?)',('known',)*4)
            items=tuple('known' if x>>i&1 else 'fresh' for i in range(4))
            db.execute('INSERT OR IGNORE INTO entry VALUES (?,?,?,?)',items)
            return db.execute('SELECT count(*) FROM entry').fetchone()==(2,)
        finally:db.close()
    def pools(self):
        train=self.rng.sample([x for x in range(1,16) if x.bit_count()!=2],9)
        return {i:self.case(i) for i in train},{i:self.case(i,'fresh') for i in range(16) if i.bit_count()==2}

def registry_panel():
    for n,(i,j) in enumerate(combinations(range(4),2)):
        for label,keys in [('two_unique',[(i,),(j,)]),('compound',[(i,j)]),
                           ('mixed',[((j+1)%4 if (j+1)%4!=i else (j+2)%4,),(i,j)])]:
            yield label,n,Registry(keys,9400+n)

class Routes:
    """Each trial has new entities. Alias collisions conceal which path supplied the value."""
    def __init__(self,seed):
        rng=random.Random(seed)
        self.names=rng.sample(['r'+str(n) for n in range(200)],10)
        self.verb=self.names[-1]
        self.left=bool(rng.getrandbits(1))
        self.routes=[(i,j) for i in range(2) for j in range(3)]
        self.secret=rng.randrange(6)
        self.groups={}
        self.groups[0]=[0]*6
        for ix in range(1,7):
            size=rng.randrange(1,4)
            self.groups[ix]=[rng.randrange(size) for _ in range(6)]
        self.groups[7]=list(range(6))
        self.groups[8]=rng.sample(range(6),6)
        self.calls=[]
    def case(self,i):
        root='actor'+str(i)
        item='item'+str(i)
        prior='blank'+str(i)
        direct=self.names[:2]
        via=self.names[2:5]
        b=[('assigned',item,prior)]
        for a,edge in enumerate(direct):
            parent=f'unit{a}in{i}'
            b.append((edge,root,parent))
            for j,r in enumerate(via):
                b.append((r,parent,self.value(i,a*3+j)))
        return Scene(self.verb,dict(zip(('a','b'),[root,item] if self.left else [item,root])),b,[('assigned',item)])
    def value(self,i,route):
        return 'member'+str(self.groups[i][route])+'in'+str(i)
    def observe(self,i,c):
        if i not in range(7) or c!=self.case(i):raise ValueError('observation outside experiment')
        self.calls.append(i)
        return Reading((self.value(i,self.secret),),'directory')
    def pools(self):
        return {i:self.case(i) for i in range(1,7)},{i:self.case(i) for i in (7,8)}
