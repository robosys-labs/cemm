"""Nonasserting lexical evidence and source-level comprehension diagnostics.

An anchor is a possible native meaning, not a chosen sense or a proposition.
No shadow world, parser, or truth store is constructed here.
"""
import re
from .language import Grounder, ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS, alternate_frames
from .model import Ref, encode


def lexical_index(world):
    """Build once per report from the same current seed and reviewed taxonomy."""
    seed=world.seed; index={}
    if getattr(world,'language_adapter','en')=='native':
        for surface,entry in world.native_words.items():index[surface]=[{'role':entry['piece']['type'],'value':entry['piece'],'dependency':entry['id']}]
        for r,e in world.entities.items():
            if not e.provisional:index.setdefault(e.label,[]).append({'role':'identity','value':encode(r)})
        return index
    def add(surface,role,value):
        row={'role':role,'value':encode(value)}
        values=index.setdefault(surface,[])
        if row not in values:values.append(row)
    graph=world.kind_edges()
    # Seed kinds are already included; only new kinds need an evidence path.
    kinds=set(seed['kinds'])|{r.name for r in graph if r.sort=='kind' and r.name not in seed['kinds'] and any(p.name in seed['kinds'] for p in world.type_paths(r,graph=graph))}
    for label in kinds:add(label,'kind',Ref(label,'kind'))
    for plural,singular in seed['plurals'].items():
        if singular in kinds:add(plural,'kind',Ref(singular,'kind'))
    for surface,frame in world.forms.items():
        for f in (frame,*alternate_frames(seed,surface,frame)):add(surface,'relation',f)
    for spec in seed.get('complement_operators',{}).values():
        for surface in spec['forms']:add(surface,'operator',{'relation':spec['relation'],'content':spec['content']})
<<<<<<< HEAD:nucleus/inspection.py
<<<<<<< HEAD:nucleus/inspection.py
    for table,role in [('properties','property'),('nominal_modifiers','modifier'),('nominal_resource_modifiers','modifier'),('classification_examples','classification'),('example_qualifiers','qualifier'),('qualitative_verbs','change'),('comparatives','comparison'),('phase_descriptors','phase'),('activity_forms','activity'),('numbers','number'),('quantity_surfaces','unit'),('quantity_scales','scale'),('group_descriptors','quantity_operator'),('intent_forms','intent'),('modal_forms','modality'),('predicate_phrases','surface_relation'),('relative_temporal_adverbs','qualifier')]:
=======
    for table,role in [('properties','property'),('nominal_modifiers','modifier'),('nominal_resource_modifiers','modifier'),('classification_examples','classification'),('example_qualifiers','qualifier'),('qualitative_verbs','change'),('comparatives','comparison'),('phase_descriptors','phase'),('activity_forms','activity'),('numbers','number'),('quantity_surfaces','unit'),('quantity_scales','scale'),('intent_forms','intent'),('modal_forms','modality'),('predicate_phrases','surface_relation'),('relative_temporal_adverbs','qualifier')]:
>>>>>>> 65b85a17 (Integrate Milestone 51 and ground open predicates, motion endpoints and qualified definitions):cemm_grounded/inspection.py
=======
    for table,role in [('properties','property'),('nominal_modifiers','modifier'),('nominal_resource_modifiers','modifier'),('classification_examples','classification'),('example_qualifiers','qualifier'),('qualitative_verbs','change'),('comparatives','comparison'),('phase_descriptors','phase'),('activity_forms','activity'),('numbers','number'),('quantity_surfaces','unit'),('quantity_scales','scale'),('group_descriptors','quantity_operator'),('intent_forms','intent'),('modal_forms','modality'),('predicate_phrases','surface_relation'),('relative_temporal_adverbs','qualifier')]:
>>>>>>> 0616a01f (Integrate Milestones 52–55 and preserve the sources of learned meanings):cemm_grounded/inspection.py
        data=seed.get(table,{})
        for surface in data:add(surface,role,data[surface] if isinstance(data,dict) else surface)
    for surface, role in seed.get('nominal_reference_markers', {}).items():
        add(surface, 'function', role)
    for surface, senses in seed.get('semantic_operators', {}).items():
        for sense in senses:
            add(surface, 'operator', sense)
    for surface, change in seed.get('collection_verbs', {}).items():
        add(surface, 'collection_change', change)
    for surface,power in seed.get('algebraic_forms',{}).get('powers',{}).items():add(surface,'numeric_operator',{'operation':'pow','exponent':power})
    for surface,relation in seed.get('algebraic_forms',{}).get('relations',{}).items():add(surface,'numeric_relation',relation)
    for surface in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not','my','your','his','her','its','our','their','where','what','when','how','why','please'}:
        add(surface,'function',surface)
    for spec in seed['frames'].values():
        for marker in spec.get('marked_roles',{}):add(marker,'function',marker)
        for marker in spec.get('argument_phrases',{}):add(marker,'function',marker)
        for adjunct in spec.get('adjuncts',{}).values():
            for marker in adjunct.get('markers',[]):add(marker,'function',marker)
    for entity in world.entities.values():
        if not entity.provisional and entity.kind in kinds and entity.display:add(entity.display.casefold(),'identity',entity.label)
    return index


def lexical_anchors(world,text,index=None):
    index=lexical_index(world) if index is None else index
    if getattr(world,'language_adapter','en')=='native':
        from .native_pieces import WORD
        words=[m.group().casefold() for m in WORD.finditer(text)]
        anchors=[{'start':i,'end':i+1,'surface':w,'candidates':index[w]} for i,w in enumerate(words) if w in index]
        unknown=[{'index':i,'surface':w} for i,w in enumerate(words) if w not in index]
        return {'token_count':len(words),'recognized_tokens':len(anchors),'unrecognized_tokens':len(unknown),'function_tokens':sum(all(x['role']=='operator' for x in a['candidates']) for a in anchors),'anchors':anchors,'unknown':unknown,'overlapping_anchors':anchors}
    g=Grounder(world);words=[w.casefold() for w in g.tokens(text) if any(c.isalnum() for c in w)]
    anchors=[];unknown=[];i=0;known=0;functions=0
    while i<len(words):
        found=None
        for length in range(min(4,len(words)-i),0,-1):
            label=' '.join(words[i:i+length]);choices=index.get(label)
            if choices:found=(length,choices);break
        if found is None:
            token=words[i];label=g.singular(token)
            choices=[v for v in index.get(label,[]) if v['role']=='kind']
            if choices:found=(1,choices)
            elif token.isdecimal():found=(1,[{'role':'number','value':token}])
        if found is None:unknown.append({'index':i,'surface':words[i]});i+=1;continue
        length,choices=found;known+=length
        if all(c['role']=='function' for c in choices):functions+=length
        anchors.append({'start':i,'end':i+length,'surface':' '.join(words[i:i+length]),'candidates':sorted(choices,key=lambda c:(c['role'],str(c['value'])))})
        i+=length
    # Longest match is only a reporting view. Expose alternative overlapping
    # spans without treating a lexical match as ownership or a proposition.
    overlaps=[]
    for i in range(len(words)):
        for n in range(1,min(4,len(words)-i)+1):
            label=' '.join(words[i:i+n]);senses=index.get(label)
            if senses:overlaps.append({'start':i,'end':i+n,'surface':label,'candidates':senses})
    return {'token_count':len(words),'recognized_tokens':known,'unrecognized_tokens':len(words)-known,
            'function_tokens':functions,'anchors':anchors,'unknown':unknown,'overlapping_anchors':overlaps}


# Orthographic source words, not expanded parser tokens. Hyphenation and
# contractions stay one word. Numbers with decimal/group separators remain
# one source unit; unsupported numeric syntax does not count as grounded.
SOURCE_WORD = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*|\d+(?:[.,]\d+)*", re.UNICODE)


def source_coverage(world, text, index=None):
    """Conservative lexical availability, with exact raw source spans.

    A lexical candidate is not a certified contextual sense. Unknown words
    count in the nonfunction denominator; only known grammar is excluded.
    A maximum non-overlapping cover avoids double-counting compound matches.
    """
    index=lexical_index(world) if index is None else index
    native=getattr(world,'language_adapter','en')=='native'
    grammar={'operator'} if native else {'function'}
    g=Grounder(world);matches=list(SOURCE_WORD.finditer(text))
    words=[m.group().casefold() if native else m.group().casefold().replace('’',"'") for m in matches]
    def single(word):
        if word in index:return index[word]
        if native:return []
        if word.isdecimal() and g.number(word) is not None:return [{'role':'number','value':word}]
        if word.endswith("'s"):
            return single(word[:-2])
        # A contraction is available only when every expanded component is
        # available. Do not treat an unknown suffix or stem as known.
        parts=g.tokens(word)
        if len(parts)>1 and all(p in index for p in parts):
            senses=[c for p in parts for c in index[p]]
            return senses
        return [c for c in index.get(g.singular(word),[]) if c['role']=='kind']
    singles=[single(w) for w in words]
    max_span=max((len(k.split()) for k in index),default=1) if not native else 1
    n=len(words);best=[(0,0)]*(n+1);choices=[None]*n
    for i in range(n-1,-1,-1):
        # Maximize owned words; tie-break by fewer spans, then longer first.
        best[i]=best[i+1]
        for length in range(min(max_span,n-i),0,-1):
            j=i+length
            if length>1 and any(not text[matches[k-1].end():matches[k].start()].isspace() for k in range(i+1,j)):continue
            senses=singles[i] if length==1 else index.get(' '.join(words[i:j]),[])
            if not senses:continue
            score,count=best[j];candidate=(score+length,count-1)
            if candidate>best[i]:best[i]=candidate;choices[i]=(j,senses)
    owners={};i=0
    while i<n:
        selected=choices[i]
        if selected is None:i+=1;continue
        j,senses=selected
        for k in range(i,j):owners[k]=(i,j,senses)
        i=j
    rows=[]
    for i,m in enumerate(matches):
        own=owners.get(i);senses=own[2] if own else []
        # Count only exclusively grammatical single-word senses as function
        # words; a word like 'open' may be a property or relation, not grammar.
        function=bool(singles[i]) and all(c['role'] in grammar for c in singles[i])
        rows.append({'word':m.group(),'span':[m.start(),m.end()], 'available':own is not None,
                     'function':function,'owner':list(own[:2]) if own else None,
                     'candidate_roles':sorted({c['role'] for c in senses})})
    known=sum(r['available'] for r in rows);f=sum(r['function'] for r in rows)
    cknown=sum(r['available'] and not r['function'] for r in rows)
    pct=lambda a,b:round(100*a/b,2) if b else None
    return {'word_count':n,'available_words':known,'unknown_words':n-known,
            'available_pct':pct(known,n),'function_words':f,'nonfunction_words':n-f,
            'available_nonfunction_words':cknown,'nonfunction_available_pct':pct(cknown,n-f),
            'words':rows,'metric':'lexical_availability_not_contextual_certification'}


def report(engine, *, include_prefix=False, lexical=True, probes=(),threshold=0.5,central_policy='either',max_queries=128):
    """Source-relative status; proof validation remains Engine.verify()."""
    from .clarification import questions
    world=engine.w;index=lexical_index(world) if lexical else None;queue=questions(engine);claims={};gaps={};pending={}
    for trace,(node,occ) in world.claims.items():
        tr=world.traces[trace]
        if tr.rule=='source_meaning':claims.setdefault(tr.input_id,[]).append({'meaning':encode(node),'occurrence':occ,'trace':trace})
    from .concepts import recovered_sources,role_conflicts
    recovered={};settled=set();resolved_gaps={}
    for tr,node,leaves,deps in recovered_sources(world):
        settled.add(tr);key=world.traces[tr].input_id
        recovered.setdefault(key,[]).extend({'meaning':encode(part),'occurrence':False,'trace':tr,
                                             'dependencies':list(deps),'rule':'recovered_source_meaning'} for part in leaves)
    from .nominals import grounded_head
    from .relational import active_gaps, gap_resolved
    for gap in active_gaps(world):
        if gap['detail'].get('retained_trace') in settled or (not gap['detail'].get('retained_trace') and grounded_head(world,gap)) or gap_resolved(world,gap):
            resolved_gaps.setdefault(gap['input'],[]).append(gap)
        else:gaps.setdefault(gap['input'],[]).append(gap)
    for question in queue:
        for evidence in question['evidence']:pending.setdefault(evidence['input'],set()).add(question['id'])
    rows=[]
    prefix=engine._blank() if include_prefix else None
    for step,record in enumerate(engine.records[:engine.cursor],1):
        initial=source_coverage(prefix,record['text']) if prefix is not None and record['active'] and record.get('kind') not in {'native','introduce'} else None
        if prefix is not None:engine._process(prefix,record)
        if not record['active'] or record.get('kind') in {'native','introduce'}:continue
        key=record['id'];rs=recovered.get(key,[]);cs=claims.get(key,[]);gs=gaps.get(key,[]);qs=sorted(pending.get(key,()))
        # A fragment is retained meaning but not a supported assertion.
        has_structure=bool(cs or rs or any(g['detail'].get('meaning') for g in gs))
        status='grounded' if (cs or rs) and not gs and not qs else 'partial' if has_structure else 'unresolved'
        external=record.get('external_source')
        if external and record['projected'] and status=='grounded':status='partial'
        rows.append({**({'external_source':external,'projection_only':record['projected']} if external else {}),'input':key,'text':record['text'],'status':status,'claims':cs,'recovered_claims':rs,'resolved_gaps':resolved_gaps.get(key,[]),'gaps':gs,
                     'step':step,'clarification_ids':qs,
                     **({'lexical':lexical_anchors(world,record['text'],index),
                         'source_coverage':source_coverage(world,record['text'],index),
                         'decoding_trace':engine.decoding_trace(key)} if lexical else {}),
                     **({'prefix_coverage':initial} if initial is not None else {})})
    result={'revision':engine.seq,'pending':engine.cursor<len(engine.records),'sources':rows,'clarifications':queue}
    # Turn-blocker inspection does not request comprehension queries. Keep its
    # existing cheap path; the explicit grounding report includes this section.
    if lexical or probes:
        from .comprehension import report as semantic_report
        result['semantic']=semantic_report(world,probes=probes,threshold=threshold,central_policy=central_policy,max_queries=max_queries,
                                          sources=[{'source':row['input'],'text':row['text']} for row in rows])
    return result


def assess_turn(engine, from_step, budget):
    """Project the existing source/gap/question lifecycle, without new beliefs."""
    current=report(engine,lexical=False);rows=[r for r in current['sources'] if not r.get('external_source')];queue=current['clarifications']
    rows=[r for r in rows if r['step']>=from_step] if from_step is not None else rows[-1:]
    selected={r['input'] for r in rows}
    relevant=[q for q in queue if any(ev['input'] in selected for ev in q['evidence'])]
    by_input={r['input']:[q for q in relevant if r['input'] in {e['input'] for e in q['evidence']}] for r in rows}
    def classify(reason):
        if reason=='contradictory_evidence':return 'conflicting_evidence'
        if reason.startswith(('literal_kind_mismatch','role_grounding_conflict','incompatible_roles','incompatible_relational','effect_constraint:')):return 'incompatible_model'
        if reason=='unknown_effect_outcome' or reason.startswith('unresolved_effect_input:'):return 'missing_observation'
        if 'ambiguous' in reason or reason=='modal_sense_unresolved':return 'ambiguous_meaning'
        if reason.startswith(('missing_reference:','missing_possession','request_addressee_missing','plural_or_singular_reference_unresolved')):return 'missing_context'
        if reason.startswith(('unknown_', 'unanchored_', 'ungrounded_', 'native_unbound','open_relational_grounding','unresolved_nominal_modifier')):return 'open_knowledge'
        if 'budget' in reason:return 'resource_limit'
        return 'unresolved_structure'
    units=[]
    for r in rows:
        qs=by_input[r['input']];reasons={g['reason'] for g in r['gaps']}
        reasons.update(ev['reason'] for q in qs for ev in q['evidence'] if ev['input']==r['input'])
        # A known action may have had an unknown consequence which was later
        # observed. Its historical effect gap is no longer a live question.
        if not any(ev['reason']=='unknown_effect_outcome' for q in qs for ev in q['evidence']):reasons.discard('unknown_effect_outcome')
        blockers=sorted({classify(reason) for reason in reasons})
        if not blockers and not (r['claims'] or r['recovered_claims']):blockers=['unresolved_structure']
        units.append({'input':r['input'],'step':r['step'],'text':r['text'],'source_status':r['status'],
                      'blockers':blockers,'reasons':sorted(reasons),'question_ids':[q['id'] for q in qs]})
    blockers={b for u in units for b in u['blockers']}
    status=('no_input' if not units else 'incompatible' if 'incompatible_model' in blockers else
            'disputed' if 'conflicting_evidence' in blockers else
            'needs_clarification' if blockers-{'missing_observation'} else
            'needs_observation' if blockers else 'no_detected_gap')
    return {'revision':engine.seq,'status':status,'units':units,'questions':relevant[:budget],
            'additional_questions':max(0,len(relevant)-budget),'other_open_questions':len(queue)-len(relevant),
            'certifies_truth':False,'authorizes_action':False}
