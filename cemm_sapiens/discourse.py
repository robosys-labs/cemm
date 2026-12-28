"""Relations between clauses, separate from token recognition and question compilation."""
from dataclasses import replace
from .situation import key, unique

def compose(v):
    goals={}
    episodes={}
    rows={r.key:r for r in v.records}
    _lex=v.language.lexicon if v.language else None
    def _w(word,*tags):
        return bool(_lex and _lex.word(word).has(*tags))
    def _temporal_context(ctx):
        if not ctx or not _lex:return False
        first=ctx.split()[0] if ctx.split() else ''
        return _w(first,'generic_time_link') or (
            _w(first,'clause_link') and _w(first,'interrogative'))
    def _opener(text):
        first=text.split()[0].strip('.,') if text.split() else ''
        return _w(first.casefold(),'generic_time_link') or (
            _w(first.casefold(),'clause_link') and _w(first.casefold(),'interrogative'))
    def end(a):
        if a not in episodes:return
        cue,parent,events=episodes.pop(a)
        if not events:return
        _join=(_lex.joiner_form('conj','together',exclude=('alternative','disjunction'))
               if _lex else '')
        text=(' '+_join+' ' if _join else ' ').join(phrase for phrase,c in events)
        value=v._entity(text,'description',[])
        proof=tuple(e for phrase,c in events for e in c.proof)
        v._write('during:'+cue,a,value,replace(parent,context=''),proof,single=False)
    for c in v.claims:
        if c.sign<0 or (c.context and not _temporal_context(c.context)) or c.phase not in ('actual','completed') or v._key(c) in v.disputes:continue
        role=dict(c.roles)
        actor=role.get('actor')
        if not actor:continue
        r=rows[c.uid.split('.')[0]]
        raw=r.data.get('text','').strip('.!? ')
        if 'time' in role:
            end(actor)
            cue=key(v.display(role['time']))
            if _opener(raw):
                episodes[actor]=(cue,c,[])
        elif actor in episodes and raw:
            subject,space,tail=raw.partition(' ')
            if ((_w(subject.casefold(),'person_ref','plural_ref','object_ref',
                     'subject_ref')
                 and not _w(subject.casefold(),'first_person','second_person'))
                or key(subject)==key(v.display(actor))):
                if tail and (not episodes[actor][-1] or episodes[actor][-1][-1][1].time!=c.time):
                    episodes[actor][-1].append((tail,c))
            else:end(actor)
        if c.context:continue
        if v._has(c.op,'goal') and 'item' in role:
            goals[actor]=(c,role['item'])
        elif actor in goals and 'purpose' in role and 'cause' not in role:
            goal,item=goals[actor]
            if 0<c.time-goal.time<=3:
                # A goal explains an instrumental action only defeasibly.
                _purpose_tokens=key(v.display(role['purpose'])).split()
                if not _purpose_tokens:continue
                activity=v._lemma(_purpose_tokens[0])
                verb=_lex.past_form(goal.op) if _lex else goal.op
                _link=_lex.joiner_form('goal_link') if _lex else ''
                value=v._entity(verb+(' '+_link+' ' if _link else ' ')+str(v.display(item)),'explanation',[])
                v.hypotheses.add(value)
                v._write('motive:'+activity,actor,value,c,goal.proof,single=False)
    for a in tuple(episodes):end(a)
    # Consolidate a goal episode only after its outcome supplies evidence.
    # Goal, preparatory action, tool use and acquisition remain separate
    # atoms; their repeated actor/item bindings license motive and instrument
    # relations without a story template.
    model=(v.language.scene.lex.data.get('semantic_compositions',{}).get(
           'episode_model',{}) if v.language else {})
    achievement=v._lemma(model.get('achievement_operator','')) if model else ''
    instrument_relation=model.get('instrument_relation','') if model else ''
    motive_prefix=model.get('motive_prefix','') if model else ''
    if achievement and instrument_relation and motive_prefix:
        for goal in v.claims:
            gr=dict(goal.roles); actor=gr.get('actor'); wanted=gr.get('item')
            if (goal.sign<0 or goal.context or goal.phase not in ('actual','completed') or not actor or not wanted or
                    not v._has(goal.op,'goal','objective')):continue
            outcomes=[c for c in v.claims if c.time>goal.time and
                      dict(c.roles).get('actor')==actor and
                      dict(c.roles).get('item')==wanted and
                      v._has(c.op,'take','receive','acquire') and c.sign>0 and not c.context]
            if not outcomes:continue
            outcome=min(outcomes,key=lambda c:c.time)
            origin=gr.get('origin') or gr.get('location')
            preparations=[]
            for c in v.claims:
                cr=dict(c.roles)
                if not (goal.time<c.time<outcome.time and c.sign>0 and c.phase in ('actual','completed') and cr.get('actor')==actor and
                        cr.get('item') and cr.get('item')!=wanted and not c.context):continue
                tool=cr['item']
                used=next((u for u in v.claims if c.time<=u.time<=outcome.time and u.sign>0 and not u.context and
                           u.phase in ('actual','completed') and
                           dict(u.roles).get('actor')==actor and
                           tool in (dict(u.roles).get('location'),dict(u.roles).get('instrument'))),None)
                near=(not origin or origin in (cr.get('location'),cr.get('to')))
                if used and near:preparations.append((c,used,tool))
            if not preparations:continue
            preparation,usage,tool=min(preparations,key=lambda row:row[0].time)
            _link=_lex.joiner_form('goal_link') if _lex else ''
            explanation=v._entity((_link+' ' if _link else '')+achievement+' '+str(v.display(wanted)),
                                  'explanation',[])
            v._write('purpose_of',v._entity('frame:'+preparation.uid,'event',list(preparation.proof)),explanation,preparation,
                     unique((*goal.proof,*usage.proof,*outcome.proof)),single=False)
            v._write(instrument_relation,tool,wanted,usage,
                     unique((*goal.proof,*preparation.proof,*outcome.proof)),single=False)
            # Acquisition closes a previously unsatisfied possession state.
            v.k.add_state('owner',wanted,actor,time=goal.time,end=outcome.time,
                          polarity=-1,evidence=unique((*goal.proof,*outcome.proof)))
    # A purpose complement identifies the intended action without
    # asserting its successful completion.
    for i,child in enumerate(v.claims):
        if child.phase!='attempted' or child.sign<0 or not i:continue
        parent=v.claims[i-1]
        if (parent.uid.split('.')[0]!=child.uid.split('.')[0] or
                parent.context!=child.context or parent.sign<0 or
                parent.interpretation!=child.interpretation):continue
        cr=dict(child.roles)
        if cr.get('actor')!=dict(parent.roles).get('actor'):continue
        item=cr.get('item')
        label=child.op+(' '+str(v.display(item)) if item else '')
        value=v._entity(label,'explanation',[])
        v._write('purpose_of',v._entity('frame:'+parent.uid,'event',list(parent.proof)),value,parent,child.proof,single=False)
    # An explicit purpose role writes the same purpose_of state
    # when its purpose claim is witnessed in the same record with
    # the same actor.
    for claim in v.claims:
        roles=dict(claim.roles);purpose=roles.get('purpose')
        if not purpose or claim.sign<0:continue
        target=next((c for c in v.claims
                     if c.op==key(str(v.display(purpose)))
                     and c.uid.split('.')[0]==claim.uid.split('.')[0]
                     and (dict(c.roles).get('actor')==roles.get('actor')
                          or c.phase=='attempted')),None)
        if target is None:continue
        t_item=dict(target.roles).get('item')
        label=str(v.display(purpose))+(
            ' '+str(v.display(t_item)) if t_item else '')
        value=v._entity(label,'explanation',[])
        v._write('purpose_of',v._entity('frame:'+claim.uid,'event',list(claim.proof)),value,claim,unique((*claim.proof,*target.proof)),single=False)
    # A following purpose clause after an attempted matrix claim,
    # separated by one participial absolute claim ("tie ..., being
    # warned ..., might run away"), writes purpose_of on the matrix
    # frame from the purpose claim's own label.
    for i,child in enumerate(v.claims):
        if child.phase!='hypothetical' or child.sign<0 or i<2:continue
        middle=v.claims[i-1];parent=v.claims[i-2]
        if (parent.phase!='attempted' or parent.sign<0
                or middle.phase not in ('completed','actual')
                or parent.uid.split('.')[0]!=child.uid.split('.')[0]
                or middle.uid.split('.')[0]!=child.uid.split('.')[0]):
            continue
        cr=dict(child.roles)
        label=child.op+(' '+str(v.display(cr.get('particle') or cr.get('item')))
                        if (cr.get('particle') or cr.get('item')) else '')
        value=v._entity(label,'explanation',[])
        v._write('purpose_of',v._entity('frame:'+parent.uid,'event',list(parent.proof)),value,middle,unique((*parent.proof,*middle.proof,*child.proof)),single=False)
    # Join explicit causal subordinate clauses only when their source record and
    # predicate agree. A shared paragraph never licenses a causal edge.
    groups={}
    for c in v.claims:
        if c.sign>0 and c.phase in ('actual','completed') and v._key(c) not in v.disputes:
            groups.setdefault(c.uid.split('.')[0],[]).append(c)
    for group in groups.values():
        for effect in group:
            cause=dict(effect.roles).get('cause')
            if not cause:continue
            terms={v._lemma(w) for w in key(v.display(cause)).split()}
            candidates=[c for c in group if c!=effect and c.context==effect.context and c.op in terms]
            if len(candidates)==1:
                prior=candidates[0]
                v.k.add_cause(prior.uid,effect.uid,kind='result',evidence=unique((*prior.proof,*effect.proof)))
    # Only compose strict comparisons on the same scale.
    links={}
    for r in v.k.states:
        if not r.relation.startswith('compare:') or r.epistemic=='denied':continue
        links[(r.relation,r.subject,r.value)]=r
    for name,a,b in list(links):
        for name2,b2,d in list(links):
            if name!=name2 or b!=b2 or a==d or (name,a,d) in links:continue
            p,q=links[name,a,b],links[name2,b,d]
            v.k.add_state(name,a,d,time=max(p.start,q.start),evidence=unique((*p.evidence,*q.evidence)))
