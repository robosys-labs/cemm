"""Immutable alternative facts. Local occurrences, participants and display text are separate."""
from dataclasses import dataclass,asdict
from collections import defaultdict
@dataclass(frozen=True,slots=True)
class Argument:
 role:str
 entity:str
 surface:str
 site:int
 start:int
 end:int
 kind:str
 basis:str='observed'
@dataclass(frozen=True,slots=True)
class Event:
 site:int
 index:int
 operator:str
 mode:str
 arguments:tuple
 def values(self,role):
  return tuple(x for x in self.arguments if x.role==role and x.entity)
 def unique(self,role):
  operands=self.values(role)
  return operands[0] if len({v.entity for v in operands})==1 else None
 def sources(self):
  return sorted({self.site,*(x.site for x in self.arguments)})
 def record(self):return asdict(self)
 @classmethod
 def restore(cls,r):return cls(r['site'],r['index'],r['operator'],r['mode'],tuple(Argument(**t)for t in r['arguments']))
@dataclass(frozen=True,slots=True)
class Change:
 entity:str
 field:str
 value:Argument
 rule:str
 source:Event
 sign:bool=True
 def sources(self):return self.source.sources()

@dataclass(frozen=True,slots=True)
class Request:
 operators:tuple
 roles:tuple
 # Constants carry independent role requirements. Unplaced modifiers remain open.
 fixed:tuple
 open:tuple=()
 signed:str='clear'

class Situation:
 def __init__(self,events,changes=()):
  self.events=tuple(events);self.changes=tuple(changes)
  self.by_op=defaultdict(list)
  self.by_site={}
  for e in self.events:
   self.by_op[e.operator].append(e)
   self.by_site[e.site,e.index]=e
 def match(self,request):
  answers=[];partial=[];refuted=[]
  for op in request.operators:
   for e in self.by_op.get(op,()):
    missing=[(role,x)for role,x in request.fixed if not any(a.entity==x for a in e.values(role))]
    for field in request.roles:
     val=e.unique(field)
     if not val or missing or request.open:
      partial.append((e.site,e.index,missing,field if not val else None));continue
     if e.mode==request.signed:answers.append((e,val))
     elif e.mode=='denied':refuted.append((e,val))
  conflict={a.entity for e,a in answers}&{a.entity for e,a in refuted}
  state='conflict' if conflict else 'ambiguous' if len({a.entity for e,a in answers})>1 else 'matched' if answers else 'denied' if refuted else 'incomplete' if partial else 'absent'
  return state,answers,partial,refuted
 def state(self,entity,field,when='current'):
  ordered=sorted((x for x in self.changes if x.entity==entity and x.field==field and x.source.mode=='clear'),key=lambda x:(x.source.site,x.source.index))
  chain=[]
  for x in ordered:
   if not chain or (x.value.entity,x.sign)!=(chain[-1].value.entity,chain[-1].sign):chain.append(x)
  if not chain or (when=='previous'and len(chain)<2):return None,[]
  index={'current':-1,'previous':-2,'first':0}[when]
  selected=chain[index]
  needs=[selected,chain[-1]]if when=='previous'else [selected]
  return (selected.value if selected.sign else None),sorted({i for x in needs for i in x.sources()})
