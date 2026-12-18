"""Context is a property of an occurrence, distinct from literal polarity and binding."""
from dataclasses import dataclass,asdict
@dataclass(frozen=True,slots=True)
class World:
 mode:str='factual'
 speaker:str=''
 condition:tuple=()
 report:bool=False
 negative:bool=False
 def record(self):return asdict(self)
 @classmethod
 def load(cls,d):return cls(d['mode'],d['speaker'],tuple(d['condition']),d['report'],d['negative'])
 @property
 def factual(self):return not(self.report or self.condition or self.negative) and self.mode=='factual'
 @property
 def label(self):return 'reported'if self.report else 'denied'if self.negative else 'hypothetical'if self.condition else self.mode
 def admits(self,w):
  if self.report!=w.report or self.speaker and self.speaker!=w.speaker:return False
  if self.negative!=w.negative or self.mode!=w.mode:return False
  return self.condition==w.condition

def select(target,req,items):
 """Each item has a stable address, context and whole event. Preserve all ties."""
 candidates=[];excluded=[]
 if req.open:return 'incomplete',[],[]
 for key,w,e in items:
  if e.operator not in req.operators:continue
  if any(not any(x.entity==who for x in e.values(r))for r,who in req.fixed):continue
  for role in req.roles:
   arg=e.unique(role)
   if not arg:continue
   (candidates if target.admits(w)else excluded).append((key,w,e,arg))
 values={a.surface.casefold()for _,_,_,a in candidates}
 for _,other,_,a in excluded:
  if a.surface.casefold()in values and other.negative!=target.negative and (other.mode,other.speaker,other.report,other.condition)==(target.mode,target.speaker,target.report,target.condition):
   return 'conflict',[],candidates+excluded
 return ('ambiguous'if len(values)>1 else 'matched'if candidates else 'different context'if excluded else 'absent'),candidates,excluded

def can_read(scope,request,record,local,validation):
 # A cited source can describe a denial, condition or plan without asserting it.
 if validation in ('conflict','denied','incomplete')or not local:return False
 if request.admits(scope):return True
 if request.report or request.negative or request.condition or request.mode!='factual':return False
 # A qualifier in another clause is not a veto on this participant.
 return scope.factual or record=='reference'
