"""Journaled cognitive intentions and acquisition through ordinary reading.

Inspection belongs to cognition.py. Acquisition delegates to the existing
reader, so its evidence remains correctable and retractable. A learning goal
is an intention, never evidence that its target has become known.
"""
from copy import deepcopy

from .model import Atom, Form, Ref, atom, decode, encode
from .world import Gap
from .grounding import digest


def _ready(engine):
    if not engine._current():raise Gap('stale_session_reopen')
    if engine.cursor<len(engine.records):raise Gap('replay_pending')


def _facts(answer):
    return {digest(row['meaning']):row['meaning']
            for row in answer.get('cognition',{}).get('facts',())
            if row.get('status')=='supported' and row.get('premise_derivation_valid')}


def _usable(answer):
    receipt=answer.get('cognition',{})
    return bool(_facts(answer) or receipt.get('native_contract')
                and receipt.get('inspection_verified')
                and answer.get('native_status',answer.get('status'))=='supported')


def operate(engine, meaning, *, evidence=None, source_scope=None, speaker=None,
            addressee=None, document_id=None, unit_budget=128):
    """Execute one explicit native operation, preserving its effect boundary.

    Calling this API intentionally requests execution. A source sentence,
    quotation, condition or question never calls it implicitly. A request may
    open a durable learning goal; only supplied source evidence can fill it.
    """
    _ready(engine)
    initial_revision=engine.seq
    from .cognition import OPERATIONS, literal_problem
    if isinstance(meaning,Form) and meaning.op=='request':meaning=meaning.args[0]
    if not isinstance(meaning,Atom) or meaning.predicate not in OPERATIONS:
        raise Gap('native_cognitive_operation_required')
    problem=literal_problem(meaning)
    if problem:raise Gap(problem)
    roles=dict(meaning.roles)
    if roles.get('subject')!=engine.w.self_ref:raise Gap('cognitive_execution_requires_runtime_self')
    if type(unit_budget) is not int or not 1<=unit_budget<=engine.MAX_PROSE_UNITS:
        raise Gap('invalid_cognitive_budget')
    if source_scope is not None and source_scope not in engine.support_scopes:
        raise Gap('unknown_source_scope')
    spec=OPERATIONS[meaning.predicate]
    if spec.mode=='inspect':
        if evidence is not None:raise Gap('inspection_does_not_acquire')
        return engine.ask_meaning(meaning,source_scope=source_scope,unit_budget=unit_budget)
    target=roles['object']
    if not isinstance(target,Ref):raise Gap('learning_requires_addressable_target')
    if evidence is not None and (not isinstance(evidence,str) or not evidence.strip() or len(evidence)>65536):
        raise Gap('learning_evidence_requires_text')
    if document_id is not None and (not isinstance(document_id,str) or not document_id.strip()):
        raise Gap('invalid_document_id')
    scope=engine.support_scopes.get(source_scope,{})
    if scope and scope.get('mode') not in {'ordinary_reading','conversational_reading'}:
        raise Gap('learning_requires_reading_scope')
    if scope.get('mode')=='conversational_reading' and evidence is not None:
        if not isinstance(speaker,str) or not isinstance(addressee,str):raise Gap('learning_evidence_requires_attribution')
        enrolled=scope.get('participants',{})
        if enrolled and (speaker.casefold() not in {name.casefold() for name in enrolled}
                         or addressee.casefold() not in {name.casefold() for name in enrolled}):
            raise Gap('learning_participant_not_enrolled')
    inquiry=atom('know',subject=engine.w.self_ref,object=target)
    before=engine.ask_meaning(inquiry,source_scope=source_scope,unit_budget=unit_budget)
    key=digest([source_scope,encode(meaning)])[:32]
    goal=engine.cognitive_goals.get(key)
    if goal is None:
        resolved=before.get('cognition',{}).get('resolved_target',encode(target))
        for candidate in engine.cognitive_goals.values():
            if candidate.get('source_scope')!=source_scope:continue
            previous=decode(candidate['meaning'])
            if previous.predicate!=meaning.predicate:continue
            old_target=dict(previous.roles).get('object')
            if old_target==target:goal=candidate;break
            if not isinstance(old_target,Ref) or old_target.sort!='topic':continue
            # Only a current, unique native identity resolution can merge an
            # old open intention with a now-grounded request. Label similarity
            # or an ambiguous description cannot collapse separate goals.
            prior=engine.ask_meaning(decode(candidate['query']),source_scope=source_scope,
                                    unit_budget=unit_budget).get('cognition',{})
            if prior.get('resolved_target')==resolved:
                goal=candidate;break
    if goal is None and len(engine.cognitive_goals)>=128:raise Gap('cognitive_goal_budget')
    reading=None
    if evidence is not None:
        doc_id=document_id or 'learning:'+str(engine.seq+1)+':'+digest(evidence)[:12]
        if source_scope is None:
            reading=engine.read(evidence,speaker=speaker,addressee=addressee,max_units=unit_budget)
        elif scope.get('mode')=='conversational_reading':
            reading=engine.read_chat([{'id':doc_id,'text':evidence,'speaker':speaker,'addressee':addressee}],
                                    source_scope=source_scope,unit_budget=unit_budget)
        else:
            reading=engine.read_prose([{'id':doc_id,'text':evidence}],
                                     source_scope=source_scope,unit_budget=unit_budget)
    # The existing reader validates and commits supplied evidence first.
    # A rejected input must not leave an unrelated new intention behind.
    rejected=reading is not None and reading.get('applied') is False
    if goal is None and not rejected:
        goal={'id':key,'meaning':encode(meaning),'query':encode(inquiry),
              'source_scope':source_scope,'opened_revision':engine.seq+1}
        engine._append('cognitive_goal',goal)
    after=engine.ask_meaning(inquiry,source_scope=source_scope,unit_budget=unit_budget)
    old,new=_facts(before),_facts(after)
    added=[value for key,value in new.items() if key not in old]
    removed=[value for key,value in old.items() if key not in new]
    change=None
    if evidence is not None and not rejected:
        from .knowledge_changes import change_receipt
        change=change_receipt(engine,target,before,after,
            before_revision=initial_revision,after_revision=engine.seq,
            source_scope=source_scope,unit_budget=unit_budget)
        added,removed=change['added'],change['removed']
    state=('rejected' if rejected else 'needs_evidence' if evidence is None else 'acquired' if added else
           'partial' if change is not None and not change['comparison_complete'] else
           'unchanged' if _usable(after) else 'partial')
    receipt={'operation':meaning.predicate,'mode':'acquire','target':encode(target),
             'state':state,'goal_id':goal['id'] if goal else None,'before':before.get('cognition'),
             'after':after.get('cognition'),'added':added,
             'removed':removed,
             'committed':engine.seq!=initial_revision,'authorizes_action':False}
    if rejected:receipt['reason']=reading.get('reason','evidence_not_applied')
    if change is not None:receipt['change']=change
    return {'status':state,'query':encode(meaning),'cognition':receipt,
            'before':before,'after':after,'goal':deepcopy(goal),
            **({'reading':{key:value for key,value in reading.items() if key!='reader'}} if reading is not None else {}),
            'source_scope':source_scope,'revision':engine.seq,'committed':engine.seq!=initial_revision,
            'certifies_truth':False,'authorizes_action':False}


def request_text(engine,text,*,source_scope,speaker=None,addressee=None,unit_budget=128):
    """Decode an explicit host-dispatched request on an isolated snapshot.

    Return None for reports, questions, negations and hypothetical requests.
    This is the conversational execution boundary, not a reading hook.
    """
    _ready(engine)
    from .language import Grounder
    from .prose_memory import query_view
    if not isinstance(text,str) or not text.strip():return None
    reader,work=query_view(engine,source_scope,unit_budget=unit_budget)
    world=reader._active_cache['world'].fork()
    if not world.chat_participants:return None
    for field,name in (('speaker',speaker),('addressee',addressee)):
        if not isinstance(name,str):return None
        ref=world.chat_participants.get(name.casefold())
        if ref is None:return None
        setattr(world,field,ref)
    from .cognitive_language import request
    meaning=request(Grounder(world),text)
    if meaning is None:return None
    result=operate(engine,meaning,source_scope=source_scope,speaker=speaker,
                   addressee=addressee,unit_budget=unit_budget)
    target=dict(meaning.args[0].roles)['object']
    entity=world.entities.get(target)
    label=(entity.display or entity.label) if entity else target.name
    if ':' not in label and all(word.replace('-','').isalpha() for word in label.split()):
        result['followup_question']='What do you know about '+label+'?'
    result['request']=encode(meaning)
    return result


def goals(engine,*,source_scope=None,unit_budget=128):
    """Recompute goal progress from current evidence, including withdrawals."""
    _ready(engine)
    result=[]
    for goal in engine.cognitive_goals.values():
        if goal.get('source_scope')!=source_scope:continue
        answer=engine.ask_meaning(decode(goal['query']),source_scope=source_scope,unit_budget=unit_budget)
        state=answer.get('cognition',{}).get('state','unresolved')
        result.append({**deepcopy(goal),'state':state,'answer':answer,
                       'has_usable_knowledge':_usable(answer)})
    return result
