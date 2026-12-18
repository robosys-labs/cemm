from collections import defaultdict
from dataclasses import dataclass
from .codes import C

@dataclass(frozen=True,slots=True,eq=False)
class Sequence:
    layout:tuple
    target:int
    widths:tuple
    support:tuple

def _valid(row):
    if type(row)!=tuple or not row or len(row)>96 or any(type(x)!=int or x<0 for x in row):
        raise ValueError(C.E155)

def align(row,values,limit=256):
    _valid(row)
    found=set()
    spans=[]
    for v in values:
        _valid(v)
        choices=[(i,i+len(v)) for i in range(len(row)) if row[i:i+len(v)]==v]
        if not choices:return found
        spans.append(choices)
    def visit(mapping):
        nonlocal limit
        limit-=1
        if limit<0:raise OverflowError(C.E156)
        if len(mapping)==len(spans):
            start=0
            out=[]
            for a,b,slot in sorted(mapping):
                out.extend(row[start:a])
                out.append(-1-slot)
                start=b
            out.extend(row[start:])
            found.add(tuple(out))
            return
        for a,b in spans[len(mapping)]:
            if all(b<=x or a>=y for x,y,_ in mapping):
                visit(mapping+[(a,b,len(mapping))])
    visit([])
    return found

def infer(self,examples,*,minimum=2):
    if type(minimum)!=int or minimum<1:raise ValueError(C.E160)
    groups=defaultdict(list)
    seen={}
    for source,row,target,values in examples:
        if type(source)!=int or type(target)!=int:raise TypeError(C.E154)
        values=tuple(values)
        choices=align(row,values)
        if source in seen:
            if seen[source]!=(row,target,values):raise ValueError(C.CONFLICT)
            continue
        seen[source]=(row,target,values)
        if len(choices)!=1:continue
        layout=choices.pop()
        if all(t<0 for t in layout):continue
        groups[layout,target].append((source,values))
    result=[]
    for (layout,target),items in groups.items():
        columns=list(zip(*(values for _,values in items)))
        if any(len(set(col))<minimum for col in columns):continue
        widths=tuple(1 if minimum>1 and all(len(s)==1 for s in col) else 0 for col in columns)
        result.append(Sequence(layout,target,widths,tuple(i for i,_ in items)))
    self._patterns.update(result)
    return tuple(result)

def apply(self,rules,row,*,budget=4096):
    _valid(row)
    best=-1
    choices=defaultdict(set)
    for rule in rules:
        if type(rule)!=Sequence or rule not in self._patterns:
            raise TypeError(C.E154)
        pattern=rule.layout
        score=len(pattern)-len(rule.widths)
        if score<best or len(pattern)>len(row):continue
        if pattern[0]>=0 and pattern[0]!=row[0]:continue
        if pattern[-1]>=0 and pattern[-1]!=row[-1]:continue
        if all(rule.widths) and len(pattern)!=len(row):continue
        values=[None]*len(rule.widths)
        def visit(i,j):
            nonlocal best,budget
            budget-=1
            if budget<0:raise OverflowError(C.E156)
            if i==len(pattern):
                if j==len(row):
                    if score>best:choices.clear()
                    best=score
                    choices[rule.target,tuple(values)].update(rule.support)
                return
            t=pattern[i]
            if t>=0:
                if j<len(row) and t==row[j]:visit(i+1,j+1)
                return
            end=len(row)-(len(pattern)-i-1)
            if rule.widths[-1-t]:end=min(end,j+1)
            for k in range(j+1,end+1):
                values[-1-t]=row[j:k]
                visit(i+1,k)
        visit(0,0)
    return tuple((t,args,tuple(sorted(proof))) for (t,args),proof in choices.items())
