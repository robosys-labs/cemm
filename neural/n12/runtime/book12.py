"""Disk-backed chapter ingestion and evidence-linked reading."""
import argparse,json,re
from bilateral import Reader
from pathlib import Path
def chapters(f):
 section=[]
 for line in f:
  if re.match(r'^\s*(?:chapter|part)\s+(?:\d+|[ivxlcdm]+|[a-z]+)\s*[.:\]]?\s*$',line,re.I):
   if ''.join(section).strip():yield ''.join(section)
   section=[]
  else:section.append(line)
 if ''.join(section).strip():yield ''.join(section)
def main():
 p=argparse.ArgumentParser()
 p.add_argument('database');p.add_argument('--book',default='local')
 p.add_argument('--ingest',type=Path)
 p.add_argument('--question');p.add_argument('--entity');p.add_argument('--axis')
 p.add_argument('--at',type=int);p.add_argument('--asof',type=int)
 p.add_argument('--frames',action='store_true')
 p.add_argument('--rules',action='store_true')
 p.add_argument('--operator');p.add_argument('--mode');p.add_argument('--senses',action='store_true')
 p.add_argument('--limit',type=int,default=8)
 a=p.parse_args()
 with Reader().library(a.database)as lib:
  if a.ingest:
   with a.ingest.open(encoding='utf-8-sig')as f:
    for _ in lib.ingest_book(a.book,chapters(f)):pass
  cut=dict(scope=a.book,at=a.at,asof=a.asof)
  if a.question:data=lib.ask(a.question,**cut)
  elif a.rules:data=lib.rules(operator=a.operator,axis=a.axis,**cut)
  elif a.senses:
   if not a.entity or not a.operator:p.error('Entity and operator required')
   data=lib.modal_senses(a.entity.casefold(),a.operator,**cut)
  elif a.frames:
   from itertools import islice
   data=[dict(x,event=x['event'].record(),world=x['world'].record())for x in islice(lib.contexts(a.entity.casefold()if a.entity else None,a.operator,a.mode,**cut),a.limit)]
  elif a.entity:
   e=a.entity.casefold()
   if a.axis:data=dict(state=lib.state(e,a.axis,**cut),changes=list(lib.transitions(e,a.axis,**cut)))
   else:data=dict(facts=list(lib.timeline(e,**cut)),roles=lib.predict_roles(e,**cut),summary=lib.summary(a.limit,subject=a.entity,**cut))
  else:data=dict(revision=lib.clock,names=lib.characters(**cut),summary=lib.summary(a.limit,**cut))
  print(json.dumps(data,indent=2))
if __name__=='__main__':main()
