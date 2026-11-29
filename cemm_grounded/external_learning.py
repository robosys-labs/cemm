"""Bounded, goal-directed acquisition from caller-approved prose documents.

Retrieval proposes units, never meanings. Only native, positive conceptual
classifications are admitted. No source can answer a situated observation.
"""
import hashlib
import re
from .model import Atom, Form, Ref, decode, encode
from .world import Gap
from .relational import kind_evidence
from .reading import split_units


def category_claims(world, text, subject):
    from .language import Grounder
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('category_definition_requires_one_unit')
    view=world.fork();view.chronological=False;view.speaker=view.addressee=None
    view.decoding_observer=None
    node,occ=Grounder(view).decode(text)
    if occ or view.entities!=world.entities or view.claims!=world.claims or view.history!=world.history:
        raise Gap('external_nonconceptual_source')
    def visit(n,positive=True):
        if isinstance(n,Atom):
            r=dict(n.roles)
            if n.predicate=='qualified' and set(r)=={'content','occurrence'} and r['occurrence'] is False:
                yield from visit(r['content'],positive)
            elif n.predicate=='isa' and set(r)=={'subject','kind'} and r['subject']==subject and isinstance(r['kind'],Ref) and r['kind'].sort=='kind':
                yield positive,n
        elif isinstance(n,Form):
            if positive and n.op in {'and','contrast'}:
                for child in n.args:yield from visit(child)
            elif n.op=='not' and len(n.args)==1 and isinstance(n.args[0],Atom) and n.args[0].predicate=='isa':
                yield from visit(n.args[0],False)
    return [(positive,claim,claim!=node) for positive,claim in visit(node)]


def grounded(world,parent):
    return parent.name in world.seed['kinds'] or any(r.name in world.seed['kinds'] for r in world.type_paths(parent))


def validate(world,subject,parent,requirements):
    if not grounded(world,parent):raise Gap('category_prerequisite_unknown')
    if subject==parent or subject.name in world.ancestors(parent.name):raise Gap('classification_cycle')
    if kind_evidence(world,subject,parent.name,world.step)[0] is False:raise Gap('category_contract_conflict')
    if any(kind_evidence(world,parent,r['expected'],world.step)[0] is not True for r in requirements):
        raise Gap('category_requirement_not_proven')


def acquire(engine,documents,*,max_rounds=8,max_candidates=64):
    if not engine._current():raise Gap('stale_session_reopen')
    if engine.cursor<len(engine.records):raise Gap('replay_pending')
    if type(max_rounds) is not int or not 0<=max_rounds<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:
        raise Gap('invalid_acquisition_budget')
    if not isinstance(documents,list) or len(documents)>64:raise Gap('document_budget')
    units=[];seen=set();size=0
    for doc in documents:
        if not isinstance(doc,dict) or set(doc)!={'id','text'} or not isinstance(doc['id'],str) or not 0<len(doc['id'])<=2048 or doc['id'] in seen or not isinstance(doc['text'],str):
            raise Gap('invalid_document')
        seen.add(doc['id']);size+=len(doc['text'])
        if size>262144:raise Gap('document_size_budget')
        sha=hashlib.sha256(doc['text'].encode()).hexdigest()
        for i,unit in enumerate(split_units(doc['text']),1):
            if len(unit)>4096:raise Gap('input_size')
            units.append((unit,{'document':doc['id'],'sha256':sha,'unit':i}))
            if len(units)>2048:raise Gap('document_unit_budget')
    attempts=[];committed=[];remaining=max_candidates;blocked=set()
    def plan(subject,requirements,world,rows,stack,question):
        nonlocal remaining
        if subject in stack:raise Gap('classification_cycle')
        if len(stack)>=8:raise Gap('dependency_depth_budget')
        # This is only retrieval. Exact semantic subject ownership and scope
        # are checked by the native decoder, never by substring matching.
        pattern=re.compile(r'(?<!\w)'+re.escape(subject.name)+r'(?!\w)',re.I)
        candidates=[];negative=[]
        for text,source in units:
            if not pattern.search(text):continue
            if remaining<=0:raise Gap('candidate_budget')
            remaining-=1
            try:claims=category_claims(world,text,subject)
            except Gap as exc:
                attempts.append({'subject':subject.name,'source':source,'result':str(exc)});continue
            attempts.append({'subject':subject.name,'source':source,'result':'candidate' if claims else 'no_asserted_classification'})
            for positive,node,projected in claims:
                parent=dict(node.roles)['kind']
                if positive:candidates.append((parent,text,source,projected))
                else:negative.append(parent)
        if not candidates:raise Gap('no_grounded_source_candidate')
        parents={c[0] for c in candidates}
        # Conservative: competing categories need context, not a first-hit win.
        if len(parents)!=1 or negative:raise Gap('competing_source_meanings')
        parent,text,source,projected=min(candidates,key=lambda c:(c[3],c[2]['document'],c[2]['unit']))
        if not grounded(world,parent):plan(parent,[],world,rows,stack|{subject},question)
        validate(world,subject,parent,requirements)
        index=len(engine.records)+len(rows)+1
        if index>engine.MAX_UNITS:raise Gap('step_budget')
        row={'id':f'u{index}r1','revision':1,'active':True,'kind':'external_category','text':text,'speaker':None,'addressee':None,
             'subject':encode(subject),'parent':parent.name,'external_source':source,'projected':projected,'learning_question':question,'requirements':requirements}
        engine._process(world,row)
        if kind_evidence(world,subject,parent.name,world.step)[0] is not True:raise Gap('external_admission_unverified')
        rows.append(row)
    for _ in range(max_rounds):
        queue=engine.clarifications(limit=engine.MAX_UNITS)
        targets=[q for q in queue if q['kind']=='category' and q['id'] not in blocked]
        if not targets or not remaining:break
        target=min(targets,key=lambda q:(-len(q['targets']),-len(q['requirements']),q['id']))
        rows=[];trial=engine.w.fork()
        try:plan(decode(target['subject']),target['requirements'],trial,rows,set(),target['question'])
        except Gap as exc:
            attempts.append({'target':target['id'],'question':target['question'],'result':str(exc)});blocked.add(target['id']);continue
        # Atomic append of a verified dependency chain; no speculative evidence
        # is published, and reconstruction uses the same native source decoder.
        engine._append('append',rows);engine.resume()
        committed.extend({'step':len(engine.records)-len(rows)+i+1,'subject':r['subject'],'parent':r['parent'],
                          'source':r['external_source'],'projected':r['projected'],'text':r['text']} for i,r in enumerate(rows))
        blocked.clear()
    queue=engine.clarifications(limit=engine.MAX_UNITS)
    return {'committed':committed,'attempts':attempts,'remaining_candidates':remaining,'open_questions':queue,
            'status':'open' if queue else 'no_detected_gap','certifies_truth':False,'authorizes_action':False}
