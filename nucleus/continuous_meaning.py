"""M69 research interface: continuous, source-owned meaning, not admission.

Native decoding and native graph search are complementary evidence providers.
A failed unit owns a hole, never erases later units, and never authenticates
an event across that hole. Hypotheses and verified native proofs are distinct.
"""
from collections import Counter
from dataclasses import replace
from copy import deepcopy
from math import sqrt
from .model import Atom, Form, Ref, encode, decode
from .grounding import atoms
from .meaning_graph import propose_unit, solve, fork_graph, reference_hints, complete_native_island, consensus_projection, Choice
from .reading import split_units
from .language import Grounder
from .session import Engine
from .world import Gap
from .reasoning import WorkLimit, free_vars


def _grams(word):
    s='^'+word.casefold()+'$'
    return Counter(s[i:i+n] for n in (2,3,4) for i in range(len(s)-n+1))


def cosine(a,b):
    d=sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values()))
    return sum(x*b.get(k,0) for k,x in a.items())/d if d else 0.


class SurfaceIndex:
    """Subword vector retrieval, not distributional training or semantics."""
    def __init__(self,forms):
        self.rows=[(word,frame,_grams(word)) for word,frame in forms.items()]

    def retrieve(self,word,limit=8):
        v=_grams(word); scores={}
        for surface,frame,g in self.rows:
            s=cosine(v,g)
            if s>scores.get(frame,0.):scores[frame]=s
        return sorted(scores.items(),key=lambda x:(-x[1],x[0]))[:limit]


def native_vector(spec):
    """Sparse typed frame coordinates; explicit coordinates, not learned ops.
    Roles, guards and writes are separate. Never execute vector arithmetic.
    """
    v=Counter({('role',r,k):1 for r,k in spec['roles'].items()})
    for op in ('guards','effects'):
        for role,slot,value in spec.get(op,()):
            v[(op,role,slot,repr(value))]+=1
    return v


def _refs(node):
    if node is None:return []
    return list(dict.fromkeys(v for a in atoms(node) for _,v in a.roles
                             if isinstance(v,Ref) and v.sort in {'entity','kind','agent'}))


def _force(node):
    if isinstance(node,Form):
        if node.op in {'request','question'}:return node.op
        # Scope is retained verbatim; a classification inside a belief or
        # negation is not necessarily an asserted definition.
        return 'information'
    if isinstance(node,Atom):
        if node.predicate.startswith('unresolved'):return 'unresolved'
        if node.predicate=='inquiry':return 'question'
        if node.predicate=='isa':return 'classification'
        return 'information'
    return 'unresolved'


def _record(node,origin,**meta):
    return {'entities':[encode(x) for x in _refs(node)],'intention':_force(node),
            'content':encode(node),'provider':origin,**meta}


class ContinuousMeaning:
    """Bounded prefix replay; caller controls finalization and independent evidence.

    Source offsets are unit-relative plus document offset. No world is changed.
    Current implementation recomputes the bounded prefix on append, deliberately
    avoiding persistent journal or speculative sense acquisition changes.
    """
    def __init__(self,world,*,vector_hints=False,limit=512,contextual=False,incremental=False,native_completion=False,unified=False,progressive=False,operations=False,scoped_operations=False,fragments=False,convergence=False,operand_composition=False,recursive_scope=False,directional=False,spatial=False,analogical=False,source_composition=False,contextual_composition=False,relational_composition=False,native_unification=False,unified_context=False,joint_operands=False,conditional_computation=False,contextual_activation=False,compositional_activation=False,spreading_activation=False,operand_activation=False,recursive_relational_learning=False,cognition_loop=None,attention_queue=False,operand_attention=False,factorized_operands=False,role_attention=False,active_understanding=False,active_unit_budget=32,active_refinement_budget=32,continue_discourse=False,source_envelope=None,reply_context=None):
        # Incremental sessions are fixed to an immutable episode snapshot.
        # A caller changing the live world must start a new session.
        self.active_understanding=active_understanding
        if active_understanding and world.chronological:
            raise Gap('active_understanding_descriptive_only')
        if type(active_unit_budget) is not int or active_unit_budget<1:
            raise ValueError('active_unit_budget')
        if type(active_refinement_budget) is not int or active_refinement_budget<1:
            raise ValueError('active_refinement_budget')
        if type(continue_discourse) is not bool:raise ValueError('continue_discourse')
        if source_envelope is not None:
            if (not isinstance(source_envelope,dict) or not set(source_envelope)<={'speaker','addressee'}
                    or any(value is not None and (not isinstance(value,str) or not value.strip() or len(value)>256
                           or any(ord(c)<32 or ord(c)==127 for c in value))
                           for value in source_envelope.values())):
                raise ValueError('source_envelope')
            source_envelope={field:source_envelope.get(field) for field in ('speaker','addressee')}
        if reply_context is not None:
            # A validated question owns its reply independently of whether
            # the source arrived as prose or an attributed chat turn. This
            # does not enable document-wide discourse continuation.
            if not active_understanding:raise ValueError('reply_context')
            from .clarification import validate_reading_reply_context
            validate_reading_reply_context(reply_context)
        self.continue_discourse=continue_discourse
        self.source_envelope=deepcopy(source_envelope)
        self.reply_context=deepcopy(reply_context)
        self.active_refinement_budget=active_refinement_budget
        self.active_unit_budget=active_unit_budget
        self._active_cache=None
        self._active_source_prefix="hypothetical:active:"
        self.base=deepcopy(world) if active_understanding else world.fork() if incremental else world
        self.text='';self.vector_hints=vector_hints;self.limit=limit
        self.recursive_relational_learning=recursive_relational_learning
        factorized_operands=factorized_operands or role_attention
        operand_attention=operand_attention or factorized_operands
        attention_queue=attention_queue or operand_attention
        self.cognition_loop=(recursive_relational_learning or attention_queue) if cognition_loop is None else cognition_loop
        self.attention_queue=attention_queue and self.cognition_loop
        self.operand_attention=operand_attention and self.attention_queue
        self.factorized_operands=factorized_operands and self.operand_attention
        self.role_attention=role_attention and self.factorized_operands
        from .attention_queue import AttentionQueue
        self._attention=AttentionQueue() if self.attention_queue else None
        if self.cognition_loop:
            self.recursive_relational_learning=recursive_relational_learning=True
        operand_activation=operand_activation or recursive_relational_learning
        self.operand_activation=operand_activation;spreading_activation=spreading_activation or operand_activation
        self.spreading_activation=spreading_activation;compositional_activation=compositional_activation or spreading_activation
        self.compositional_activation=compositional_activation;contextual_activation=contextual_activation or compositional_activation
        self.contextual_activation=contextual_activation;conditional_computation=conditional_computation or contextual_activation
        self.conditional_computation=conditional_computation;joint_operands=joint_operands or conditional_computation
        self.joint_operands=joint_operands;unified_context=unified_context or joint_operands
        self.unified_context=unified_context;native_unification=native_unification or unified_context
        self.native_unification=native_unification;relational_composition=relational_composition or native_unification
        self.relational_composition=relational_composition;contextual_composition=contextual_composition or relational_composition
        self.contextual_composition=contextual_composition;source_composition=source_composition or contextual_composition
        self.source_composition=source_composition;analogical=analogical or source_composition
        self.analogical=analogical;spatial=spatial or analogical
        self.spatial=spatial;directional=directional or spatial
        self.directional=directional;recursive_scope=recursive_scope or directional
        self.recursive_scope=recursive_scope;operand_composition=operand_composition or recursive_scope
        self.operand_composition=operand_composition;convergence=convergence or operand_composition
        self.convergence=convergence;fragments=fragments or convergence
        self.fragments=fragments;scoped_operations=scoped_operations or fragments
        self.scoped_operations=scoped_operations;operations=operations or scoped_operations
        self.operations=operations;progressive=progressive or operations
        self.progressive=progressive;unified=unified or progressive
        self.unified=unified;self.contextual=contextual or unified;self.incremental=incremental;self.native_completion=native_completion or unified
        self._cache=None;self._frontier={};self._index=None
        self._relational_models=None
        if self.recursive_relational_learning and not world.chronological:
            from .acquisition import recursive_relational_models
            self._relational_models=recursive_relational_models(self.base,max_work=min(4096,self.limit),composed_examples=self.role_attention)
            if self.cognition_loop:
                # Previously authenticated examples remain source-relative;
                # later episode evidence can dispute their reuse as well.
                for m in self._relational_models['models']:
                    deps=(*m['examples'],*(t for d in m['domains'] for t in d['traces']))
                    m['learning_basis']=self._base_learning_basis(self.base.explain_trace(deps))
                    m['source_requirements']=()
        from .evidence_context import EvidenceContext
        self._evidence=EvidenceContext(self.base) if unified_context and incremental and not self.base.chronological else None

    def _base_learning_basis(self,trace):
        return tuple(dict.fromkeys((-1,self.base.claims[t][0]) for t in trace if t in self.base.claims and not self.base.claims[t][1]))

    def replace(self,text,*,observed_after=()):
        """Revise the episode source. Unchanged prefix remains reusable."""
        previous=self.text;self.text=text
        try:return self.inspect(observed_after=observed_after)
        except Exception:
            self.text=previous
            raise

    def _native_evidence_choice(self, native, records, group, rows, text, i):
        """Retain a complete native reader interpretation in the same frontier.

        Only descriptive kind-level roots are supported by this bridge. The
        native reader's divergent interpretation is a defeasible alternative,
        never an independent lexical certificate. Its actual prefix is owned.
        """
        from .language import unresolved
        from .grounding import constraints
        from .decoding_trace import unowned_quotation
        tokens=Grounder(self.base).tokens(text)
        if unowned_quotation(tokens):return group,None
        # Source composition may emit both a root and its native child claims.
        children={t for ts in native.compositions.values() for t in ts}
        roots=[a for a in records if a['provider']=='native_reader' and a['trace'] not in children]
        if len(roots)!=1:return group,None
        a=roots[0];n=decode(a['content'])
        if a['occurrence'] or unresolved(n) or free_vars(n) or any(r.sort!='kind' for r in _refs(n)) or not constraints(self.base,n):return group,None
        if any(x.predicate=='qualified' and dict(x.roles).get('occurrence') for x in atoms(n)):return group,None
        existing=next((c for c in group if c.node==n and not c.occurrence and not c.scope_open and c.lexical and not c.deferred),None)
        if existing is not None:return group,n
        # Keep exact native prefix dependencies rather than splice a native
        # parse into a contradictory graph interpretation. Missing independent
        # source units do not erase the remaining meaning.
        prior={f'hypothetical:continuous:{r["index"]}':(r['index'],decode(r['native_evidence_root'])) for r in rows if 'native_evidence_root' in r}
        trace=native.explain_trace((a['trace'],));sources={t['input'] for t in trace.values() if str(t['input']).startswith('hypothetical:continuous:') and t['input']!=f'hypothetical:continuous:{i}'}
        if not sources<=prior.keys():return group,None
        pronoun=any(str(t).casefold() in {'it','its','he','his','she','her','they','their','them'} for t in tokens)
        if pronoun and not sources:
            # Some legacy discourse references record focus without a trace.
            # Retain their actual native path, not a guessed graph antecedent.
            sources=set(prior)
            if not sources:return group,None
        basis=tuple(sorted((prior[x] for x in sources),key=lambda x:x[0]))
        c=Choice(n,False,-.5,lexical=False,source=text,selected=tuple((t.start,t.end) for t in tokens),sense='native_reader_evidence',source_unit=i,requirements=basis)
        if c not in group:group=(*group,c)
        return group,n

    def _prefix_models(self,groups,rows,evidence,*,budget=None,exclude_units=(),composed_examples=False):
        """Induce on retained graph paths, not on a union of interpretations.

        Materialize the existing source-owned, descriptive shared evidence
        snapshots. The current unit is not in these paths. Partial positive
        subtrees can teach; inferred lexical guesses cannot teach themselves.
        """
        from .acquisition import recursive_relational_models
        from .grounding import digest
        from .situations import grounded_subtrees
        from .language import unresolved
        result={'models':[],'work':0,'exhausted':False,'committed':False,'paths':0,'graph_attempts':0}
        contexts={}
        if not groups or evidence is None:return result,contexts
        path_graph=solve(self.base,groups,limit=self.limit,_frontier=self._frontier if self.incremental else None,native_unification=self.native_unification,recursive_context=True)
        result['graph_attempts']=path_graph['new_attempted']
        if path_graph['exhausted']:
            result['exhausted']=True;return result,contexts
        ids=[i for i,g in enumerate(groups) if g]
        paths=path_graph['ranked']+path_graph['pending_hypotheses']
        budget=min(4096,self.limit) if budget is None else min(4096,self.limit,budget);seen=set();models={}
        # Acquisition is bounded independently from native proof search. A
        # skipped path is explicitly incomplete, not a failed interpretation.
        for path in paths:
            entries=[];choices={}
            for i,c in zip(ids,path['choices']):
                if i in exclude_units:continue
                if c.occurrence or c.scope_open or c.retrospective or not (c.lexical or c.sense=='native_reader_evidence'):continue
                roots=tuple(dict.fromkeys(n for n,occ in grounded_subtrees(c.node) if not occ and not unresolved(n) and not free_vars(n)))
                if not roots:continue
                entries.append((i,rows[i]['text'],roots));choices[i]=c.node
            key=tuple(entries)
            # Same roots from different graph choices need distinct guards.
            sig=(key,tuple(choices.items()))
            if not entries or sig in seen:continue
            if result['paths']>=8 or budget<=0:result['exhausted']=True;break
            seen.add(sig);result['paths']+=1
            prefix,_,owners=evidence.view(entries)
            owned={f'hypothetical:shared-evidence:{i}':(i,roots) for i,_,roots in entries if i in owners}
            if not owned:continue
            acquired=recursive_relational_models(prefix,max_work=budget,provisional_inputs=owned,composed_examples=composed_examples)
            budget-=acquired['work'];result['work']+=acquired['work'];result['exhausted']|=acquired['exhausted']
            for m in acquired['models']:
                deps=tuple(dict.fromkeys((*m['examples'],*(t for d in m['domains'] for t in d['traces']))))
                trace=prefix.explain_trace(deps);sources={t['input'] for t in trace.values() if str(t['input']).startswith('hypothetical')}
                if not sources or not sources<=owned.keys():continue
                source_ids=sorted(owned[x][0] for x in sources)
                basis=(*self._base_learning_basis(trace),*((i,n) for i,_,roots in entries if i in source_ids for n in roots))
                requirements=tuple((i,choices[i]) for i in source_ids)
                mid=digest([m['id'],basis,requirements,tuple(choices.items())]);models[mid]={**m,'learning_basis':basis,'source_requirements':requirements,'id':mid,'status':'provisional_hypothesis'}
                contexts[mid]=(prefix,{source:((i,choices[i]),tuple((i,n) for n in roots)) for source,(i,roots) in owned.items()})
        result['models']=list(models.values())
        return result,contexts

    def append(self,text,*,observed_after=()):
        return self.replace(self.text+(' ' if self.text else '')+text,observed_after=observed_after)

    def feed(self,fragment):
        """Feed exact text increments. The changing final unit is replayed."""
        if not self.active_understanding:raise Gap('active_understanding_required')
        return self.replace(self.text+fragment)

    def grounding_report(self,*,probes=(),threshold=0.5,central_policy='either',max_queries=128):
        """Inspect the last active view without advancing its reading queue."""
        if not self.active_understanding or self._active_cache is None:raise Gap('active_understanding_required')
        from .comprehension import report
        sources={row['source']:dict(row) for row in getattr(self,'_reading_sources',())}
        for i,text in enumerate(split_units(self.text)):
            source=f'{self._active_source_prefix}{i}'
            sources[source]={'source':source,'text':text,'unit':i+1}
        return report(self._active_cache['world'],probes=probes,sources=tuple(sources.values()),
                      threshold=threshold,central_policy=central_policy,max_queries=max_queries)

    def _inspect_active(self):
        """Use the native reader as the preferred, revisable situation.

        No consensus/whole-episode search gates reading. The same native
        World, parser and simulation compute on a disposable episode. This
        view is never a learning/admission receipt or a verified answer.
        """
        from .decoding_trace import unowned_quotation
        units=split_units(self.text);locations=[];pos=0
        for text in units:
            offset=self.text.index(text,pos);pos=offset+len(text)
            locations.append((offset,pos))
        context=(self.continue_discourse,self.source_envelope,self.reply_context)
        cache=self._active_cache
        if cache and cache.get('source_context')!=context:cache=None
        start=0
        if cache:
            for i,(text,span) in enumerate(zip(units,locations)):
                if i>=len(cache['rows']) or text!=cache['rows'][i]['text'] or span!=cache['spans'][i]:break
                if self.text[:span[1]]!=cache['text'][:span[1]]:break
                start+=1
        checkpoints=list(cache['checkpoints'][:start]) if start else []
        rows=deepcopy(cache['rows'][:start]) if start else []
        replay_document=getattr(self,'_reading_replay_document',None)
        replay_units=list(cache.get('replay_units',())[:start]) if cache and start else []
        # An empty reading-memory view may still have queued native work.
        # Resume its last inspected frontier instead of restarting the same
        # first checks on every call. Replacing a nonempty target with empty
        # text still returns to the original source-memory snapshot.
        resume_empty=not units and cache is not None and cache['text']==self.text
        native=(cache['world'].fork() if resume_empty else
                checkpoints[-1].fork() if start else self.base.fork())
        native.diagnostics=False;native.active_reading=True
        native.continuous_partial=True;native.operand_activation=True
        if not start:
            native.__dict__.pop('reading_reply_context',None)
            native.__dict__.pop('reading_reply_unavailable',None)
            from .attention_queue import ActiveAttention
            # Reading memory is the same native frontier, including its open
            # operands and signed constraints. A new document resets discourse,
            # not those source-owned meanings or their pending attention work.
            if not hasattr(native,'prose_sources') or not hasattr(native,'active_attention'):
                native.active_attention=ActiveAttention()
                native.active_attention.initialize_models(native)
                native.active_roots={};native.active_decisions={}
            if not self.continue_discourse:
                native.__dict__.pop('active_open_context',None)
                native.active_episode_start=native.step
                # A new document inherits knowledge, not an unrelated subject.
                # Explicit continued turns keep their existing native context.
                native.focus=None;native.discourse_focus=None;native.discourse_participants=()
                native.discourse_input='';native.discourse_step=-1
                native.__dict__.pop('meaning_focus',None);native.__dict__.pop('generic_antecedents',None)
            elif not hasattr(native,'active_episode_start'):
                native.active_episode_start=native.step
        stop=min(len(units),start+self.active_unit_budget)
        checked=revised=scheduled=0;lexical_checks=lexical_rejections=lexical_opener_decodes=0
        def refine():
            nonlocal checked,revised,scheduled
            scheduled+=native.active_attention.notify(native)
            count,changed=native.active_attention.drain(native,self.active_refinement_budget-checked)
            checked+=count;revised+=changed
        for i in range(start,stop):
            text=units[i];uid=f'{self._active_source_prefix}{i}'
            replay_before=native.fork() if replay_document is not None else None
            if replay_before is not None:
                from .reading_replay_dependencies import capture_dependencies
                replay_observer=capture_dependencies(native,replay_document,baseline=replay_before)
            reply_context=self.reply_context if i==0 else None
            if reply_context is not None:
                from .clarification import apply_reading_reply_context
                apply_reading_reply_context(native,reply_context)
            from .reading_replay_dependencies import pause_dependencies
            with pause_dependencies(native):
                prior=set(native.claims);gaps=len(native.gaps);previous_entities=set(native.entities)
            speaker=native.entities.get(native.speaker);addressee=native.entities.get(native.addressee)
            envelope=(self.source_envelope if self.source_envelope is not None else
                      {'speaker':speaker.label if speaker else None,'addressee':addressee.label if addressee else None})
            def retain_envelope():
                # Definitions and opaque quotations intentionally bypass the
                # body decoder; their independent turn envelope still belongs
                # to this source step. Keep failed attribution transactional.
                trial=native.fork()
                try:
                    for field,name in envelope.items():
                        setattr(trial,field,trial.introduce(name,trial.attribution_kind(name),named=True,attributed=True,text=text) if name else None)
                except Gap as exc:
                    native.speaker=native.addressee=None
                    native.gaps.append({'step':native.step,'input':uid,'text':text,'reason':str(exc),'detail':exc.detail})
                    return False
                native.__dict__.update(trial.__dict__)
                return True
            from .composition import owned_quotation
            from .external_learning import retain_reading_definition,process_reading_lexicon,reading_definition_scope
            declaration=retain_reading_definition(native,text,uid)
            tokens=Grounder(native).tokens(text)
            if declaration:
                if self.source_envelope is not None:
                    valid=retain_envelope()
                    native.reading_definition_owners[uid]['source_envelope']=deepcopy(envelope)
                    native.reading_definition_owners[uid]['attribution_valid']=valid
                    for gap in native.gaps[gaps:]:
                        if gap.get('reason') in {'explicit_action_definition','explicit_property_definition'} and gap.get('input')==uid:
                            gap['detail']['source_envelope']=deepcopy(envelope)
                            gap['detail']['attribution_valid']=valid
            elif unowned_quotation(tokens) and not owned_quotation(tokens,native.seed):
                # Source ownership is stronger than an invented interpretation.
                # Quoted content is retained; a dedicated scoped reading is
                # still needed before it can participate in this view.
                native.step+=1;native.input_id=uid
                if self.source_envelope is not None:retain_envelope()
                native.gaps.append({'step':native.step,'input':uid,'text':text,'reason':'quoted_scope_open','detail':{}})
            else:
                record={'id':uid,'active':True,'text':text,**envelope}
                if reply_context is not None:record['reply_context']=reply_context
                try:
                    local_checks,local_rejected,opener_decodes=process_reading_lexicon(native,record)
                finally:
                    native.__dict__.pop('reading_reply_context',None)
                lexical_checks+=local_checks;lexical_rejections+=local_rejected
                lexical_opener_decodes+=opener_decodes
            native.__dict__.pop('reading_reply_context',None)
            unit_scope=reading_definition_scope(native,uid)
            with pause_dependencies(native):
                native.reading_unit_scopes={**getattr(native,'reading_unit_scopes',{}),uid:unit_scope}
            record=native.active_roots.get(uid,{})
            # An undecoded source has its own evidence identity. It is not
            # evidence of an effect on every active participant.
            observation_record=record or {'root':None,'occurrence':False,'source':text,
                'trace':native.trace(text,'active_unresolved_source')}
            if replay_before is not None:
                from .reading_replay_dependencies import finish_dependencies
                from .reading_replay_capsules import capture_unit
                guard=finish_dependencies(native,replay_observer)
                capsule=capture_unit(replay_before,native,uid)
                if capsule is not None:capsule['guard']=guard
                replay_units.append(capsule)
            if not declaration:native.active_attention.observe_source(native,uid,observation_record)
            refine()
            claims=[_record(n,'preferred_native',occurrence=o,trace=t) for t,(n,o) in native.claims.items()
                    if t not in prior and native.traces[t].input_id==uid]
            row={'index':i,'offset':locations[i][0],'text':text,
                 'root':encode(record.get('root')),'alternatives':claims,
                 'decisions':encode(native.active_decisions.get(uid,[])),
                 'gaps':deepcopy(native.gaps[gaps:]),
                 'entities_added':[encode(r) for r in native.entities if r not in previous_entities],
                 'focus':encode(native.focus),'discourse_focus':encode(native.discourse_focus),
                 'status':'open' if len(native.gaps)>gaps or not record else 'preferred_hypothesis'}
            if self.source_envelope is not None:row['source_envelope']=deepcopy(envelope)
            if i==0 and self.reply_context is not None:row['reply_context']=deepcopy(self.reply_context)
            if declaration:row['definition']=encode(native.reading_definition_owners[uid])
            rows.append(row);checkpoints.append(native.fork())
        if start==stop:
            refine()
            if checkpoints:checkpoints[-1]=native.fork()
        # Earlier source rows are views of the current preferred choices, not
        # immutable snapshots of a stale decision. Source roots never change.
        for i,row in enumerate(rows):
            uid=f'{self._active_source_prefix}{i}'
            row['decisions']=encode(native.active_attention.decision_view(uid,native.active_decisions.get(uid,[]),native))
            root=native.active_roots.get(uid,{}).get('root')
            if root is not None:
                refined,deps=native.active_attention.refined(uid,(),root)
                if refined!=root:row.update(refined_root=encode(refined),refinement_dependencies=list(deps))
                else:
                    row.pop('refined_root',None);row.pop('refinement_dependencies',None)
            for d in row['decisions']:
                if d.get('kind') in {'operand','native_clause','native_nominal','native_action','native_consequence','native_action_model','native_conditional_model','native_observation','native_relation','native_inflection'} and (uid,tuple(d['address'])) in native.active_attention.pending:
                    d['status']='pending_refinement';d['selected']=None
                    if d.get('kind') in {'native_action','native_consequence'}:d['expectations']=[]
                    if d.get('kind')=='native_action_model':d['model']=None
                    if d.get('kind')=='native_observation':d['forecast']=None
        pending_refinements=len(native.active_attention.pending)
        recursive_exhausted=any(result.get('recursive_exhausted') and key not in native.active_attention.pending
                                and native.active_attention._source_current(native,*key)
                                for key,result in native.active_attention.results.items())
        bounded_owned_paths=sum(source in native.active_roots for source,_,_ in native.active_attention.incomplete_owned_paths)
        from .acquisition import refresh_active_relational_learning
        acquired=refresh_active_relational_learning(native,max_work=min(4096,self.limit))
        self._active_cache={'text':self.text,'spans':locations[:stop],'rows':deepcopy(rows),'checkpoints':checkpoints,'world':native,
                            'source_context':deepcopy(context),'replay_units':replay_units}
        return {'units':rows,'native_world':deepcopy(native),'source_complete':False,
                'support_verified':False,'committed':False,'view':'active_understanding',
                'work':{'units_generated':stop-start,'units_reused':start,'pending_units':len(units)-stop,
                        'exhausted':stop<len(units) or bool(pending_refinements) or recursive_exhausted or bool(bounded_owned_paths),
                        'recursive_exhausted':recursive_exhausted,'bounded_owned_paths':bounded_owned_paths,
                        'refinement_checks':checked,'refinement_revisions':revised,'refinement_scheduled':scheduled,
                        'acquisition_work':acquired['work'],'acquisition_exhausted':acquired['exhausted'],
                        'lexical_scope_checks':lexical_checks,'lexical_scope_rejections':lexical_rejections,
                        'lexical_opener_decodes':lexical_opener_decodes,
                        'pending_refinements':pending_refinements}}

    def query_active(self,node):
        """Compute under the current preferred native situation, not proof admission."""
        if not self.active_understanding or self._active_cache is None:raise Gap('active_understanding_required')
        native=self._active_cache['world'];answer=native.ask(node)
        if answer.get('status')=='unknown':
            from .situations import owned_open_role_answer
            selected=owned_open_role_answer(native,node)
            if selected is not None:answer=selected
        if answer.get('status')=='unknown' and 'cognition' not in answer:
            from .situations import owned_existential_role_answer
            selected=owned_existential_role_answer(native,node)
            if selected is not None:answer=selected
        result=self._preferred_answer(decode(answer.get('query',encode(node))),answer)
        if 'query_interpretation' in answer:result['query_interpretation']=answer['query_interpretation']
        return result

    def _preferred_answer(self,node,answer):
        """One answer boundary for native and text queries of this active view."""
        from .language import unresolved
        checkpoints=self._active_cache['checkpoints']
        native=self._active_cache['world']
        # Proof verification in the native engine is relative to its premises.
        # Here those premises are all revisable, not authenticated source facts.
        interpreted=decode(answer.get('query')) if answer.get('query') is not None else node
        result={'status':'preferred_'+('dependent_dispute' if answer['status']=='supported' and answer.get('dependency_conflicts') else answer['status']),'native_status':answer['status'],
                'query':encode(interpreted),'query_open':answer.get('query_open',interpreted is None or unresolved(interpreted)),
                'support_verified':False,'proof_verified':False,
                'complete':False,'native_complete':answer.get('native_complete',False),
                'premise_derivation_valid':answer.get('premise_derivation_valid',False),
                'projection':answer.get('projection',{}),'trace':answer.get('trace',{}),'bindings':answer.get('bindings',[]),
                'binding_results':answer.get('binding_results',[]),
                'coverage':answer.get('coverage',{}),
                'operational_expectation_used':answer.get('operational_expectation_used',False),
                'dependency_conflicts':answer.get('dependency_conflicts',[]),
                'dependency_check_complete':answer.get('dependency_check_complete'),
                'decisions':encode({source:native.active_attention.decision_view(source,ds,native) for source,ds in getattr(native,'active_decisions',{}).items()}) if hasattr(native,'active_attention') else {},
                'source_units':len(checkpoints),
                'reading_evidence':{key:native.prose_sources[key] for key in dict.fromkeys(t['input'] for t in answer.get('trace',{}).values()) if key in getattr(native,'prose_sources',{})}}
        if 'cognition' in answer:
            result['cognition']=deepcopy(answer['cognition'])
        for key in ('observation_stages','query_learning','inspection_verified','reference_issues','epistemic_report',
                    'reference_resolution','reference_ambiguous','lexical_interpretation','interpretation_dependent',
                    'query_interpretation','query_gap','detail'):
            if key in answer:result[key]=deepcopy(answer[key])
        if 'computation' in answer:
            result['computation']=answer['computation']
            for item in result['computation'].get('inputs',()):
                item['reading_evidence']={key:native.prose_sources[key] for key in dict.fromkeys(t['input'] for t in item['trace'].values()) if key in getattr(native,'prose_sources',{})}
        if 'partial_search_complete' in answer:result['partial_search_complete']=answer['partial_search_complete']
        if 'partial_consequences' in answer:
            result['partial_consequences']=[{**p,'reading_evidence':{
                key:native.prose_sources[key] for key in dict.fromkeys(t['input'] for t in p.get('trace',{}).values())
                if key in getattr(native,'prose_sources',{})},
                'lexical_dependencies':self._reading_lexical_dependencies(native,p)} for p in answer['partial_consequences']]
        lexical=self._reading_lexical_dependencies(native,answer)
        if lexical:
            result['lexical_dependencies']=lexical
            for dependency in lexical:
                source=dependency.get('source')
                if source in getattr(native,'prose_sources',{}):result['reading_evidence'][source]=native.prose_sources[source]
        if answer['status']!='supported' and 'cognition' not in answer:
            from .acquisition import query_active_relational_learning
            interpretations=query_active_relational_learning(native,interpreted)
            if interpretations is not None:result['learned_interpretations']=interpretations
            alternatives=self._interpretation_answers(interpreted,native)
            if alternatives is not None:result['reading_interpretations']=alternatives
        from .goal_dependencies import goal_dependencies
        result['goal_dependencies']=goal_dependencies(native,interpreted,result)
        return result

    @staticmethod
    def _reading_lexical_dependencies(native,answer):
        definitions={**getattr(native,'reading_reviewed_knowledge',{}),**getattr(native,'reading_reviewed_properties',{}),**getattr(native,'reading_definitions',{})}
        used={item for trace in answer.get('trace',{}).values() for item in trace.get('interpretation',())
              if isinstance(item,str) and item in definitions}
        used.update(item for item in answer.get('query_learning',()) if item in definitions)
        # A licensed suffix may be activated after its source was retained.
        # Its current projection owns lexical evidence just as a decoded
        # source trace does; expose the same reviewed lesson chain.
        used.update(item for row in answer.get('projection',{}).values()
                    for item in row.get('ownership',{}).get('lexical_refs',()) if item in definitions)
        pending=list(used)
        while pending:
            record=definitions[pending.pop()]
            dependencies=(*record.get('schema_dependencies',()),
                          *record.get('expression',{}).get('dependencies',()),
                          *((record['depends_on'],) if record.get('depends_on') else ()))
            for dependency in dependencies:
                if dependency in definitions and dependency not in used:
                    used.add(dependency);pending.append(dependency)
        return [{'id':key,**deepcopy(definitions[key])} for key in sorted(used)]

    def _interpretation_answers(self,node,native):
        """Dovetail parser assignments and their acquired native computations.

        Each sweep visits every parser assignment with one acquired rehearsal.
        Completed refinement Worlds are released between batches. A bounded
        cache retains compact learning cursors; an evicted cursor replays its
        deterministic candidate position under the existing discovery budget.
        """
        if not isinstance(node,(Atom,Form)) or getattr(native,'_interpretation_assumptions',()):return None
        cache=self._active_cache
        basis=native.active_attention.interpretation_basis(native)
        restarted=cache.get('reading_interpretation_basis') not in (None,basis)
        if restarted:
            for name in ('reading_interpretation_queries','reading_interpretation_progress',
                         'reading_interpretation_views','reading_interpretation_learning'):
                cache.pop(name,None)
        cache['reading_interpretation_basis']=basis
        queries=cache.setdefault('reading_interpretation_queries',{})
        if node in queries:return {**deepcopy(queries[node]),'reused':True}
        progress=cache.setdefault('reading_interpretation_progress',{})
        parked=cache.setdefault('reading_interpretation_learning',{})
        if node not in progress:
            if len(progress)>=32:
                expired=next(iter(progress));progress.pop(expired)
                for key in tuple(parked):
                    if key[0]==expired:parked.pop(key)
            progress[node]={'cursor':None,'batch':None,'sweep':0,'checked':0,'support':[],'opposition':[],
                            'all_supported':True,'native_complete':True,'bindings':None,
                            'bindings_truncated':False,'receipts_truncated':False,'native_frontier_complete':False,
                            'learning_fault':False,'learning_blockers':(),'round_pending':False,'round_learning_pending':0,
                            'round_discovery_pending':0}
        state=progress[node]
        views=state['batch']
        if views is None:
            live=[value for value in progress.values() if value['batch'] is not None]
            if len(live)>=4:
                displaced=live[0]
                if cache.get('reading_interpretation_views') is displaced['batch']:
                    cache.pop('reading_interpretation_views',None)
                displaced['cursor']=displaced['batch_start_cursor']
                displaced['batch']=None;displaced['refinement_restarted']=True
            state['batch_start_cursor']=state['cursor']
            views=native.active_attention.interpretation_views(native,cursor=state['cursor'],query=node,
                        refinement_budget=self.active_refinement_budget)
            state['cursor']=views['cursor'];state['batch']=views
        else:
            for branch in views['views']:
                if branch['work']['completed']:continue
                world=branch['world'];attention=world.active_attention
                checked,revised=attention.drain(world,self.active_refinement_budget)
                branch['work']={'refinement_checks':checked,'refinement_revisions':revised,
                                'pending_refinements':len(attention.pending),'completed':not bool(attention.pending)}
            views['enumeration_checks']=0
        if not views['frontier']:
            progress.pop(node,None)
            return None
        cache['reading_interpretation_views']=views
        from .acquisition import query_active_relational_learning,restore_active_relational_learning

        def identity(assumptions):
            return tuple((a['source'],tuple(a['address']),tuple(a['branch_address'])) for a in assumptions)

        def merge(previous,rows):
            # One receipt per exact parser assignment. Learned proofs are
            # monotone on this immutable basis, even when their cache expires.
            result=list(previous);positions={identity(row['assumptions']):i for i,row in enumerate(result)}
            truncated=False
            for row in rows:
                key=identity(row['assumptions']);index=positions.get(key)
                if index is None:
                    if len(result)>=64:truncated=True;continue
                    positions[key]=len(result);result.append(row);continue
                old=result[index].get('learned_interpretations')
                if old:
                    learned={**old,**row.get('learned_interpretations',{})}
                    learned['receipts_truncated']=bool(old.get('receipts_truncated') or learned.get('receipts_truncated'))
                    for field in ('conditional_support','conditional_opposition','failed_branches'):
                        receipts=list(old.get(field,()))
                        for receipt in row.get('learned_interpretations',{}).get(field,()):
                            if receipt not in receipts:receipts.append(receipt)
                        learned[field]=receipts[:64]
                        learned['receipts_truncated']=learned.get('receipts_truncated',False) or len(receipts)>64
                    for field in ('conditional_support','conditional_opposition'):
                        learned[field+'_count']=len(learned[field])
                    learned['status']=('disputed_hypothesis' if learned['conditional_opposition'] else
                                       'conditional_support' if learned['conditional_support'] else 'unresolved')
                    row={**row,'learned_interpretations':learned}
                result[index]=row
            return result,truncated

        support=[];opposition=[];native_complete=True;all_supported=True;turn_complete=True
        learning_pending=0;discovery_pending=0;learning_fault=state['learning_fault'];replay_work=0;cache_reused=0
        blockers=set(state['learning_blockers'])
        bindings=state['bindings'];bindings_truncated=state['bindings_truncated']
        learning_budget=4096
        for branch in views['views']:
            world=branch['world'];key=(node,identity(branch['assumptions']))
            if branch['work']['completed'] and not branch.get('learning_restored'):
                checkpoint=parked.pop(key,None)
                if checkpoint is not None:
                    if not restore_active_relational_learning(world,checkpoint):
                        # A reconstructed fork must not borrow receipts or
                        # candidate ordinals from a different semantic state.
                        progress.pop(node,None)
                        for saved in tuple(parked):
                            if saved[0]==node:parked.pop(saved)
                        cache['reading_interpretation_views']={**views,'views':[]}
                        return {'status':'unresolved','conditional_support':[],'conditional_opposition':[],
                                'conditional_support_count':0,'conditional_opposition_count':0,
                                'complete':False,'frontier_complete':False,'reused':False,
                                'snapshot_restarted':True,'reconstruction_changed':True,
                                'pending_interpretations':1,'support_verified':False,'certifies_truth':False,'committed':False}
                    cache_reused+=1
                branch['learning_restored']=True
            answer=world.ask(node)
            # A conditional source view can support the same declared facet
            # as an ordinary question in the main view. Keep the literal goal
            # and original assumptions outside the selected role receipt.
            if answer['status']=='unknown':
                from .situations import facet_role_answer
                selected=facet_role_answer(world,node,active=True)
                if selected is not None:answer=selected
            native_complete&=answer.get('native_complete',answer.get('complete',False))
            native_supported=answer['status']=='supported' and not answer.get('dependency_conflicts')
            all_supported&=native_supported
            row={'assumptions':encode(branch['assumptions']),'answer':encode(answer),
                 'work':branch['work'],'support_verified':False,'certifies_truth':False}
            lexical=self._reading_lexical_dependencies(world,answer)
            if lexical:row['lexical_dependencies']=lexical
            learned=None
            branch['learning_active']=False
            if not native_supported:
                learned=query_active_relational_learning(world,node,max_work=learning_budget,
                            _resume_at=state['sweep'] if branch['work']['completed'] else None)
                if learned is not None:
                    branch['learning_active']=True
                    row['learned_interpretations']=learned
                    pending=bool(learned.get('pending_candidate_batches') or learned.get('pending_candidate_discovery'))
                    learning_pending+=learned.get('pending_candidate_batches',0)
                    discovery_pending+=bool(learned.get('pending_candidate_discovery',False))
                    turn_complete&=not learned.get('resume_pending',False)
                    learning_fault|=bool(learned.get('proof_search_incomplete') or learned.get('failed_branches')
                                        or not pending and not learned.get('joint_search_complete',True))
                    for field,label in (('pending_model_discovery','model_discovery'),('proof_search_incomplete','proof_context'),
                                        ('joint_size_limit_reached','joint_size_limit'),('failed_branches','failed_rehearsal')):
                        if learned.get(field):blockers.add(label)
                    if not learned.get('operand_search_complete',True):blockers.add('operand_discovery')
                    replay_work+=learned.get('candidate_replay_work',0)
            learned_support=bool(learned and learned.get('conditional_support'))
            learned_opposition=bool(learned and learned.get('conditional_opposition'))
            if native_supported or learned_support:
                row['support_kind']='native' if native_supported else 'learned_under_parser_assumptions'
                support.append(row)
            if answer['status'] in {'denied','conflict'} or answer.get('dependency_conflicts') or learned_opposition:
                opposition.append(row)
            if state['sweep']==0 and free_vars(node):
                actual={}
                if native_supported:
                    for binding in answer.get('binding_results',()):
                        if binding['status']!='supported' or binding.get('dependency_conflicts'):continue
                        value=binding['binding'];binding_key=tuple(sorted((name,decode(term)) for name,term in value.items()))
                        actual[binding_key]=value
                if bindings is None:
                    bindings_truncated|=len(actual)>64
                    bindings=dict(list(actual.items())[:64])
                else:bindings={key:value for key,value in bindings.items() if key in actual}
        completed=all(row['work']['completed'] for row in views['views'])
        checked=state['checked']+(len(views['views']) if state['sweep']==0 else 0)
        native_complete=(native_complete and state['native_complete']) if state['sweep']==0 else state['native_complete']
        all_supported=(all_supported and state['all_supported']) if state['sweep']==0 else state['all_supported']
        support,support_truncated=merge(state['support'],support)
        opposition,opposition_truncated=merge(state['opposition'],opposition)
        receipts_truncated=state['receipts_truncated'] or support_truncated or opposition_truncated
        frontier_complete=state['native_frontier_complete'] or bool(state['sweep']==0 and not views['pending_interpretations']
                              and completed and all(point['exhaustive'] for point in views['frontier']))
        round_pending=state['round_pending'] or bool(learning_pending or discovery_pending)
        round_done=not views['pending_interpretations'] and completed and turn_complete
        learning_complete=round_done and not round_pending and not learning_fault
        result={'status':'competing_interpretations' if support and opposition else
                        'conditional_support' if support else 'conditional_opposition' if opposition else 'unresolved',
                'conditional_support':support,'conditional_opposition':opposition,
                'conditional_support_count':len(support),'conditional_opposition_count':len(opposition),
                'branch_receipts_truncated':receipts_truncated,'branch_counts_are_lower_bounds':receipts_truncated,
                'frontier_common_support':bool(frontier_complete and checked and all_supported and not free_vars(node)),
                'frontier_common_bindings':list((bindings or {}).values()) if frontier_complete else [],
                'binding_aggregation_complete':bool(frontier_complete and free_vars(node) and not bindings_truncated),
                'binding_aggregation_truncated':bindings_truncated,
                'branches_checked':checked,'branches_checked_this_call':len(views['views']),
                'branches_revisited_this_call':len(views['views']) if state['sweep'] else 0,
                'complete':frontier_complete and native_complete and learning_complete,
                'frontier_complete':frontier_complete,'refinement_complete':completed,
                'enumeration_complete':views['enumeration_complete'],'native_answer_complete':native_complete,
                'learning_search_complete':learning_complete,'learning_max_work_per_branch':learning_budget,
                'learning_search_blocked':learning_fault,'learning_blockers':sorted(blockers),
                'pending_learned_batches':state['round_learning_pending']+learning_pending,
                'pending_candidate_discovery':state['round_discovery_pending']+discovery_pending,
                'pending_interpretations':views['pending_interpretations'] if state['sweep']==0 else 0,
                'pending_traversal_states':views['pending_interpretations'] if state['sweep']==0 else 0,
                'pending_learning_traversal_states':views['pending_interpretations'] if state['sweep'] else 0,
                'learning_sweep':state['sweep'],'learning_sweep_complete':round_done,'pending_learning_sweep':round_pending,
                'candidate_replay_work':replay_work,'learning_caches_reused':cache_reused,
                'enumeration_checks':views['enumeration_checks'],'frontier':encode(views['frontier']),'reused':False,
                'snapshot_restarted':restarted,'refinement_restarted':state.pop('refinement_restarted',False),
                'support_verified':False,'certifies_truth':False,'committed':False}
        if completed and turn_complete:
            for branch in views['views']:
                checkpoint=branch['world'].__dict__.pop('_active_relational_cache',None)
                if checkpoint is None or not branch.get('learning_active'):continue
                key=(node,identity(branch['assumptions']))
                parked.pop(key,None)
                if len(parked)>=32:parked.pop(next(iter(parked)))
                parked[key]=checkpoint
            state.update(cursor=views['cursor'],batch=None,checked=checked,support=support,opposition=opposition,
                         all_supported=all_supported,native_complete=native_complete,bindings=bindings,
                         bindings_truncated=bindings_truncated,receipts_truncated=receipts_truncated,
                         native_frontier_complete=frontier_complete,learning_fault=learning_fault,learning_blockers=tuple(sorted(blockers)),
                         round_pending=round_pending,round_learning_pending=result['pending_learned_batches'],
                         round_discovery_pending=result['pending_candidate_discovery'])
            cache['reading_interpretation_views']={**views,'views':[]}
            if round_done:
                if round_pending:
                    state.update(cursor=None,sweep=state['sweep']+1,round_pending=False,
                                 round_learning_pending=0,round_discovery_pending=0)
                else:
                    if len(queries)>=32:queries.pop(next(iter(queries)))
                    queries[node]=deepcopy(result);progress.pop(node,None)
                    for key in tuple(parked):
                        if key[0]==node:parked.pop(key)
        result['parked_learning_caches']=len(parked)
        if node in queries:queries[node]['parked_learning_caches']=len(parked)
        return deepcopy(result) if node in progress else result

    def query_forecast_text(self,text,*,world=None):
        """Route a bounded event-relative value request to the existing forecast.

        A plain 'after' question can also ask about a reported outcome. This
        adapter supplies only the explicitly hypothetical branch receipt; it
        never treats a prediction as an observed answer. Ambiguous occurrences
        are not resolved by recency. Both clauses use the native constructors.
        """
        from .acquisition import descriptive_observation_parts
        from .decoding_trace import unowned_quotation
        from .grounding import atoms
        if not self.active_understanding or not self._active_cache:return None
        if getattr(self,'_reading_pending_sources',()):return None
        native=self._active_cache['world'] if world is None else world
        if getattr(native,'language_adapter','en')!='en':return None
        trial=native.fork();g=Grounder(trial);words=g.tokens(text)
        low=[str(w).lower() for w in words]
        if (len(words)>80 or low.count('after')!=1 or unowned_quotation(words)
                or not (low[:2]==['what','is'] or low[:1]==['calculate'])):return None
        cut=low.index('after')
        if cut<3 or len(words)-cut<3 or any(w in {'if','unless','while','before','then','because',',',';'} for w in low):return None
        try:
            goal=g.computation_goal(words[:cut],text)
            if not isinstance(goal,Atom) or goal.predicate!='computation_value':return None
            expression=dict(goal.roles)['expression']
            if not isinstance(expression,Atom) or free_vars(expression):return None
            inputs=[dict(p.roles)['subject'] for p in atoms(expression) if p.predicate=='property_of']
            if not inputs or any(not isinstance(r,Ref) or r not in native.entities for r in inputs):return None
            action,occurrence=g.decode_words(words[cut+1:],text,False)
        except Gap:return None
        if occurrence or not isinstance(action,Atom) or trial.entities.keys()!=native.entities.keys():return None
        states,actions,denials,others,opaque,contrasts=descriptive_observation_parts(native,action)
        if len(actions)!=1 or states or denials or others or opaque or contrasts:return None
        _,body,surface,roles=actions[0]
        if any(r not in roles.values() for r in inputs):return None
        # The question may not silently select between two same-name people
        # or objects even if the decoder has a preferred discourse referent.
        if any(sum(e.label==native.entities[r].label for e in native.entities.values())!=1
               for r in roles.values()):return None
        known=body.predicate!='unresolved_action';attention=native.active_attention
        events=[]
        for key in attention.observation_by_surface.get((known,surface),()):
            ep=attention.observation_episodes.get(key);record=native.active_roots.get(key[0])
            if (ep and record and ep['roles']==roles and ep['trace']==record.get('trace')
                    and ep['trace'] in native.traces and attention._source_current(native,*key)):
                events.append(key)
        request={'kind':'event_relative_value','question':text,'expression':encode(expression),
                 'event_description':encode(action),'event_span':[words[cut+1].start,words[-1].end],
                 'actual_occurrence':False,'support_verified':False,'committed':False,'complete':False}
        if len(events)!=1:
            return {**request,'status':'ambiguous_event' if events else 'event_not_retained',
                    'candidate_events':encode(events[:16]),'branches':[],'search_complete':len(events)<=16}
        result=self.query_forecast(*events[0],expression)
        return {**result,**request,'status':'conditional_forecast' if result['branches'] else 'forecast_unavailable'}

    def query_forecast(self,source,address,query=None,*,limit=16,max_work=512):
        """Compute against each current, event-addressed predicted branch.

        Source-owned observation models, frozen inputs and branch lineage are
        the premises. Never mix them with current source state or another
        branch. A proof is valid only relative to its explicit assumptions.
        `query` may be a native logical meaning or pure owned-property expression.
        """
        if not self.active_understanding or not self._active_cache:
            raise Gap('active_understanding_required')
        if type(source) is int:source=f'{self._active_source_prefix}{source}'
        if (not isinstance(source,str) or not isinstance(address,(tuple,list))
                or any(type(part) not in (str,int) for part in address)
                or query is not None and not isinstance(query,(Atom,Form))):
            raise Gap('forecast_event_address')
        # Standalone readers retain their last event-addressed checkpoint.
        # A collection reader has an already reconstructed native world but
        # no local text checkpoints; use that same current reading view.
        if getattr(self,'_reading_pending_sources',()):
            raise Gap('forecast_pending_source_reconstruction')
        checkpoints=self._active_cache['checkpoints']
        native=checkpoints[-1] if checkpoints else self._active_cache['world']
        from .acquisition import observation_branches
        from .model import Root,atom
        from .reasoning import Reasoner
        out=observation_branches(native,native.active_attention,(source,tuple(address)),limit=limit,max_work=max_work)
        # The branch enumeration allowance and the native proof/computation
        # allowance are separate. Charge every branch query from one remaining
        # allowance; leave unevaluated branches visible rather than dropping them.
        remaining=max_work
        rule_roots=[];rule_sources={}
        if query is not None and out['branches'] and not (isinstance(query,Atom) and (query.predicate.startswith('compute:') or query.predicate=='property_of')):
            # Explicit current descriptive rules can enrich the hypothetical
            # outcome of a historical event. Do not import current-state facts,
            # attributed/modal bodies, or a predicted value as a source root.
            from .reasoning import free_vars
            for uid,record in native.active_roots.items():
                if remaining<=0:out['search_complete']=False;break
                remaining-=1
                root=record['root']
                is_rule=isinstance(root,Form) and (root.op=='if' or root.op=='not' and isinstance(root.args[0],Form) and root.args[0].op=='if')
                if (record['occurrence'] or not is_rule or free_vars(root)
                        or any(d.get('kind')=='reference' for d in native.active_decisions.get(uid,()))):continue
                trace=record['trace'];rid='assumption:description:'+trace
                rule_roots.append(Root(rid,native.source,record['source'],native.normalize(root),authority='assumption'))
                rule_sources[rid]={'source':uid,'trace':trace,'scope':'current_descriptive_rule'}
        for branch in out['branches']:
            if query is None:continue
            if remaining<=0:
                branch['answer']={'status':'pending_query','complete':False}
                out['search_complete']=False;continue
            if isinstance(query,Atom) and (query.predicate.startswith('compute:') or query.predicate=='property_of'):
                state={atom('property_of',subject=r,property=Ref(s,'kind')):v for r,s,v in branch['states']}
                # Native property_of uses the owner and the property kind.
                try:
                    from .computation import _evaluate
                    budget=[remaining];value=_evaluate(query,state,None,budget)
                    branch['answer']={'status':'computed','value':value,'complete':False}
                except (ValueError,TypeError,ArithmeticError) as exc:
                    branch['answer']={'status':'unresolved_computation','reason':str(exc),'complete':False}
                remaining=max(0,budget[0])
                if budget[0]<0:out['search_complete']=False
                continue
            roots=[Root(f"assumption:{branch['id']}:{i}",native.source,'event-local predicted state',
                        native.normalize(atom('state',subject=r,dimension=s,value=v)),authority='assumption')
                   for i,(r,s,v) in enumerate(branch['states'])]
            from .cognition import epistemic_predicates
            reasoner=Reasoner([*roots,*rule_roots],hypothetical=True,max_work=remaining,
                runtime_self=native.self_ref,runtime_epistemic=epistemic_predicates(native))
            remaining=max(0,remaining-reasoner.build_work)
            if remaining==0:
                branch['answer']={'status':'pending_query','complete':False}
                out['search_complete']=False;continue
            reasoner.max_work=remaining
            answer=reasoner.query(native.normalize(query))
            remaining=max(0,remaining-reasoner.work)
            branch['answer']={'status':answer.status,'premise_derivation_valid':bool(answer.proof) and all(reasoner.verify(p) for p in answer.proof),
                              'search_complete':answer.complete,'complete':False,'proof_verified':False,
                              'bindings':answer.bindings,'evidence':answer.evidence,'proof':answer.proof,
                              'descriptive_rule_sources':{e['id']:rule_sources[e['id']] for e in answer.evidence if e['id'] in rule_sources}}
            if not answer.complete:out['search_complete']=False
        out['query_work']=max_work-remaining
        return encode(out)

    def inspect(self,*,observed_after=()):
        if self.active_understanding:
            if observed_after:raise Gap('active_observation_integration_unimplemented')
            return self._inspect_active()
        evidence=self._evidence
        if self.unified_context and not self.base.chronological and evidence is None:
            from .evidence_context import EvidenceContext
            evidence=EvidenceContext(self.base)
        units=split_units(self.text)
        if len(units)>32:raise Gap('continuous_unit_budget')
        start=0;groups=[];rows=[];pos=0;checkpoints=[]
        if self.incremental and self._cache:
            old_units=self._cache['units']
            for a,b in zip(units,old_units):
                if a!=b:break
                start+=1
            if start!=len(old_units) and not self.cognition_loop:start=0
            # Reuse only exact source offsets, not normalized whitespace.
            if start:
                end=self._cache['offsets'][start]
                if self.text[:end]!=self._cache['text'][:end]:start=0
        if start:
            groups=list(self._cache['groups'][:start]);rows=deepcopy(self._cache['rows'][:start]);pos=rows[-1]['offset']+len(rows[-1]['text'])
            checkpoints=list(self._cache.get('checkpoints',())[:start])
            native=(checkpoints[-1] if checkpoints else self._cache['native']).fork()
        else:
            native=self.base.fork();native.diagnostics=False
            self._frontier.clear()
        if self._attention is not None:
            self._attention.invalidate(start)
            self._attention.reset_work(self.limit)
        index=self._index if self.incremental else None
        if self.vector_hints and index is None:
            index=SurfaceIndex({w:f for w,f in self.base.forms.items() if w in self.base.seed['completed_forms']})
            if self.incremental:self._index=index
        for i in range(start,len(units)):
            text=units[i]
            offset=self.text.index(text,pos);pos=offset+len(text)
            old=set(native.claims);old_gaps=len(native.gaps)
            # Reuse the production reader, including ownership and scope gates,
            # on a disposable document context. Preserve speaker attribution.
            speaker=native.entities.get(native.speaker);addressee=native.entities.get(native.addressee)
            record={'id':f'hypothetical:continuous:{i}', 'active':True,'text':text,
                    'speaker':speaker.label if speaker else None,'addressee':addressee.label if addressee else None}
            # An anonymous riddle voice is not evidence of personhood.
            # The production text envelope attributes people by name; leave
            # other speaker types open in this provider rather than coerce.
            if any(r is not None and native.compatibility(r,native.attribution_kind(native.entities[r].label)) is not True for r in (native.speaker,native.addressee)):
                native.step+=1;native.input_id=record['id']
                native.gaps.append({'step':native.step,'input':record['id'],'text':text,'reason':'speaker_type_open','detail':{}})
            else:Engine._process(native,record)
            gaps=native.gaps[old_gaps:];records=[]
            for tr,(node,occ) in native.claims.items():
                if tr not in old and native.traces[tr].input_id==record['id']:
                    # Entity-introduction axioms are not independent decoded clauses.
                    if native.traces[tr].rule=='entity_introduction':continue
                    records.append(_record(node,'native_reader',occurrence=occ,trace=tr))
            for gap in gaps:
                val=gap.get('detail',{}).get('meaning')
                if val:
                    try:records.append(_record(decode(val),'native_open',reason=gap['reason']))
                    except (ValueError,TypeError,KeyError):pass
            # Only unknown completed-form neighbors are eligible for extra
            # proposals. Never rewrite source tokens or lexical support.
            hints=[];surface_hints={}
            if index:
                for token in Grounder(self.base).tokens(text):
                    surface=str(token).casefold()
                    if surface in self.base.forms or surface in surface_hints or not surface.isalpha() or len(surface)<4:continue
                    candidates=[(f,s) for f,s in index.retrieve(surface,5) if s>=.35]
                    if candidates:
                        surface_hints[surface]=tuple(f for f,_ in candidates)
                        hints.append({'surface':surface,'neighbors':candidates})
            refs=reference_hints(self.base,groups) if self.contextual else None
            try:group,exhausted,diag=propose_unit(self.base,text,surface_hints=surface_hints,references=refs,ordered_lexical=self.unified,category_wrappers=self.progressive,reference_scope=self.convergence)
            except (Gap,WorkLimit):group,exhausted,diag=(),True,{'generation':'budget_or_gap'}
            if self.native_completion and not exhausted:
                group,completion=complete_native_island(self.base,text,group,refs,partial=self.unified,contextual_activation=self.contextual_activation,spreading_activation=self.spreading_activation,operand_activation=self.operand_activation)
                diag.update(completion);exhausted=bool(completion.get("native_completion_exhausted"))
            owned_matrix=None
            if self.native_unification and not exhausted:
                from .source_review import rebind_owned_matrix
                group,owned_matrix=rebind_owned_matrix(self.base,text,group,limit=min(8,self.limit))
            source_review=None
            if self.source_composition and not exhausted:
                from .source_review import review
                group,source_review=review(self.base,text,group,groups,limit=min(self.limit,32),native_unification=self.native_unification,evidence_context=evidence)
            operand_evidence=None
            if self.operand_composition and not exhausted:
                from .operand_frontier import compose_operands,refine_existing
                if group:group,operand_evidence=refine_existing(self.base,text,group,limit=min(8,self.limit))
                else:group,operand_evidence=compose_operands(self.base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(operand_evidence["exhausted"])
            scope_evidence=None
            if self.recursive_scope and not exhausted:
                from .scope_frontier import compose_scope
                group,scope_evidence=compose_scope(self.base,text,group,limit=min(8,self.limit))
                exhausted=bool(scope_evidence["exhausted"])
            directional_evidence=None
            analogy_evidence=None
            if self.analogical and not exhausted:
                from .analogy_frontier import compose_analogy
                group,analogy_evidence=compose_analogy(self.base,text,group,refs,limit=min(8,self.limit))
                if analogy_evidence["status"]!="not_applicable":directional_evidence=analogy_evidence
                exhausted=bool(analogy_evidence["exhausted"])
            if self.spatial and not exhausted and not (directional_evidence and directional_evidence["status"]!="not_applicable"):
                from .spatial_frontier import compose_spatial
                group,directional_evidence=compose_spatial(self.base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(directional_evidence['exhausted'])
            if self.directional and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .directional_frontier import compose_direction
                group,directional_evidence=compose_direction(self.base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(directional_evidence['exhausted'])
            open_operation=None;scoped_operation=None
            if self.operations and not self.base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .operation_frontier import open_candidate
                open_operation=open_candidate(self.base,text,gaps,group)
                if open_operation is not None:
                    tokens=Grounder(self.base).tokens(text)
                    # A lexical hole with owned roles is a graph alternative,
                    # not a native lexical sense or a complete event.
                    group=(*group,Choice(open_operation,False,-3.,lexical=False,source=text,
                                         selected=tuple((t.start,t.end) for t in tokens),sense='open_operation'))
            if self.scoped_operations and open_operation is None and not self.base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .operation_roles import scoped_sources
                scoped_operation=scoped_sources(self.base,text,gaps,group,limit=min(8,self.limit))
                if scoped_operation['candidates'] and not scoped_operation['exhausted'] and not scoped_operation.get('incomplete'):
                    tokens=Grounder(self.base).tokens(text)
                    group=(*group,*(Choice(decode(c['meaning']),False,-3.,lexical=False,scope_open=True,source=text,
                                           selected=tuple((t.start,t.end) for t in tokens),sense='scoped_operation') for c in scoped_operation['candidates']))
                elif not scoped_operation['checks']:scoped_operation=None
            fragment_evidence=None
            if self.fragments and not self.base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and (not group or gaps or any(c.deferred or c.scope_open or not c.lexical for c in group)):
                from .fragment_frontier import recover
                try:group,fragment_evidence=recover(self.base,text,group,refs,limit=min(16,self.limit))
                except (Gap,WorkLimit):fragment_evidence={'candidates':[],'anchors':[],'checks':0,'exhausted':True,'promoted':False}
                if self.source_composition:
                    from .source_review import rank_projection
                    group,rank_receipt=rank_projection(self.base,text,group,fragment_evidence)
                    if rank_receipt:fragment_evidence["rank_projection"]=rank_receipt
                if self.convergence:
                    from .semantic_convergence import compose_scoped_fragment
                    group=compose_scoped_fragment(self.base,text,group,fragment_evidence,limit=min(4,self.limit),native_unification=self.native_unification)
            if self.source_composition and not exhausted and group and not (directional_evidence and directional_evidence['status']!='not_applicable') and not (fragment_evidence and fragment_evidence.get('rank_projection')):
                from .source_review import rank_projection
                group,rank_receipt=rank_projection(self.base,text,group,fragment_evidence or {'candidates':[]})
                if rank_receipt:
                    if fragment_evidence is None:fragment_evidence={'candidates':[],'anchors':[],'checks':0,'exhausted':False,'promoted':False}
                    fragment_evidence['rank_projection']=rank_receipt
            context_composition=None;prevalence=[]
            if self.contextual_composition and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .contextual_composition import compose_context,prevalence_projection
                group,context_composition=compose_context(self.base,text,group,groups,fragment_evidence or {},limit=min(16,self.limit),native_unification=self.native_unification)
                group,prevalence=prevalence_projection(self.base,text,group,limit=min(16,self.limit))
            relation_review=None
            if self.relational_composition and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .relational_frontier import supplement_relation
                group,relation_review=supplement_relation(self.base,text,group,limit=min(8,self.limit))
            joint_operand_evidence=None
            if self.joint_operands and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .operand_frontier import refine_nested
                group,joint_operand_evidence=refine_nested(self.base,text,group,limit=min(8,self.limit))
                exhausted=bool(joint_operand_evidence['exhausted'])
            nominal_activation=None
            if self.compositional_activation and not exhausted and not group and not (directional_evidence and directional_evidence['status']!='not_applicable'):
                from .source_review import activate_nominal_matrix
                group,nominal_activation=activate_nominal_matrix(self.base,text,group,limit=min(8,self.limit))
            native_root=None;provisional=None
            if self.cognition_loop and not native.chronological and not exhausted and not gaps:
                group,native_root=self._native_evidence_choice(native,records,group,rows,text,i)
            learned_relations=None
            if self._relational_models and not exhausted:
                from .operand_frontier import compose_learned_relations
                models=self._relational_models['models'];contexts={}
                # Only unresolved source actions need this induction. Use the
                # exact prefix before the current unit, not the target itself.
                if self.cognition_loop and i and (gaps or any(a.predicate=='unresolved_action' for c in group for a in atoms(c.node))):
                    provisional,contexts=self._prefix_models(groups,rows,evidence)
                    models=[*models,*provisional['models']]
                group,learned_relations=compose_learned_relations(self.base,text,group,models,limit=min(8,self.limit),contexts=contexts,source_recovery=self.cognition_loop and bool(gaps or not group),recursive_fragments=self.attention_queue,addressed=self.operand_attention,operand_budget=max(0,self._attention.budget) if self.operand_attention else self.limit,factorized=self.factorized_operands)
                if self.operand_attention:self._attention.charge_operands(i,learned_relations)
                # Exhaustion of the learned supplement is diagnostic; never
                # erase the inherited meaning frontier.
            if self.cognition_loop:group=tuple(replace(c,source_unit=i) for c in group)
            for c in group:records.append(_record(c.node,'native_graph',occurrence=c.occurrence,
                                lexical=c.lexical,score=c.score,selected=c.selected,deferred=c.deferred,bindings=[(pronoun,encode(ref)) for pronoun,ref in c.bindings],**({'operand_hypotheses':[h.receipt() for h in c.operand_hypotheses]} if c.operand_hypotheses else {})))
            groups.append(group)
            rows.append({'index':i,'offset':offset,'text':text,'alternatives':records,
                         'gaps':gaps,'graph_exhausted':exhausted,'graph_diagnostics':diag,
                         'vector_hints':hints,'status':'open' if gaps or not records or exhausted else 'interpreted_hypothesis',
                         **({'native_evidence_root':encode(native_root)} if native_root is not None else {}),
                         **({'provisional_acquisition':encode(provisional)} if provisional is not None else {}),
                         **({'learned_relations':learned_relations} if learned_relations and (learned_relations['candidates'] or self.operand_attention and learned_relations.get('operand_exhausted')) else {}),
                         **({'nominal_activation':nominal_activation} if nominal_activation and nominal_activation['checks'] else {}),
                         **({'joint_operands':joint_operand_evidence} if joint_operand_evidence and joint_operand_evidence['status']!='not_applicable' else {}),
                         **({'owned_matrix':owned_matrix} if owned_matrix and owned_matrix['checks'] else {}),
                         **({'source_review':source_review} if source_review and source_review['attempts'] else {}),
                         **({'relation_review':relation_review} if relation_review and relation_review['checks'] else {}),
                         **({'context_composition':context_composition} if context_composition and context_composition['checks'] else {}),
                         **({'prevalence_projection':prevalence} if prevalence else {}),
                         **({'scope_evidence':scope_evidence} if scope_evidence is not None else {}),
                         **({'directional_evidence':directional_evidence} if directional_evidence and directional_evidence['status']!='not_applicable' else {}),
                         **({'operand_evidence':operand_evidence} if operand_evidence is not None else {}),
                         **({'open_operation':encode(open_operation)} if open_operation is not None else {}),
                         **({'scoped_operation':scoped_operation} if scoped_operation is not None else {}),
                         **({'fragment_evidence':fragment_evidence} if fragment_evidence is not None else {})})
            if self.cognition_loop and self.incremental:checkpoints.append(native.fork())
            if self._attention is not None:self._attention.observe(self,groups,rows,evidence)
        # Solve the complete graph when possible, retain incomplete hypotheses
        # separately. A missing source unit may invalidate temporal continuity.
        if self.incremental:
            self._cache={'units':list(units),'groups':tuple(groups),'rows':deepcopy(rows),'pos':pos,'native':checkpoints[-1] if checkpoints else native.fork(),'checkpoints':checkpoints,'text':self.text,'offsets':[0]+[r['offset']+len(r['text']) for r in rows]}
        role_review=None
        if self.role_attention and not self.base.chronological:
            from .operand_frontier import reconsider_native_roles
            groups,role_review=reconsider_native_roles(self,groups,rows,evidence,budget=max(0,self._attention.budget))
            self._attention.budget-=role_review['work']
            for item in role_review['grounding']:
                rows[item['unit']].setdefault('native_role_grounding',[]).append(item)
            for item in role_review['hypotheses']:
                i=item['unit'];rows[i].setdefault('role_reconsiderations',[]).append(item)
            for i,g in enumerate(groups):
                for c in g:
                    if c.role_reconsideration:
                        rows[i]['alternatives'].append(_record(c.node,'native_graph',occurrence=False,lexical=False,score=c.score,selected=c.selected,deferred=c.deferred,retrospective=c.retrospective,role_reconsideration=c.role_reconsideration.receipt()))
        if self._attention is not None:
            groups=self._attention.project(groups,rows)
            for i,cs in self._attention.choices.items():
                for c in cs:
                    rows[i]["alternatives"].append(_record(c.node,"native_graph",occurrence=False,lexical=c.lexical,score=c.score,selected=c.selected,deferred=c.deferred,retrospective=True,conditional_head=encode(c.conditional_head),**({'operand_hypotheses':[h.receipt() for h in c.operand_hypotheses]} if c.operand_hypotheses else {})))
        analogy=None
        if self.analogical and not self.base.chronological:
            from .analogy_frontier import converge_analogies
            groups,analogy=converge_analogies(self.base,groups,rows,limit=min(self.limit,128))
            for i,g in enumerate(groups):
                for c in g:
                    if c.sense=="acquired_axis_projection":
                        rows[i]["alternatives"].append(_record(c.node,"native_analogy",occurrence=False,lexical=c.lexical,score=c.score,selected=c.selected,deferred=c.deferred,bindings=[(p,encode(r)) for p,r in c.bindings]))
        identity_review=None
        if self.relational_composition and not self.base.chronological and not any(r['graph_exhausted'] for r in rows):
            from .relational_frontier import refine_identities
            groups,identity_review=refine_identities(self.base,groups,rows,limit=min(self.limit,128))
            for receipt in identity_review['hypotheses']:
                i=receipt['unit'];rows[i].setdefault('identity_hypotheses',[]).append(receipt)
                rows[i]['alternatives'].append(_record(decode(receipt['meaning']),'native_inflection',occurrence=False,lexical=False,deferred=(receipt['source_span'],)))
        graph=solve(self.base,groups,observed_after=observed_after,limit=self.limit,_frontier=self._frontier if self.incremental else None,native_unification=self.native_unification,recursive_context=evidence is not None)
        if any(not g for g in groups) or any(r['graph_exhausted'] for r in rows):
            graph.update(winner=None,status='open_source_continuity')
        worlds=[];segments=[];generated_start=start
        def retain(result,ids,whole=False):
            winner=result['winner']
            if winner:
                # No chronological effects from a partial island. Independent
                # declarative hypotheses remain available for inspection.
                if not whole and any(c.occurrence for c in winner['choices']):
                    return
                try:worlds.append(fork_graph(self.base,winner))
                except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:
                    result={**result,'winner':None,'audit_error':str(exc)}
            segments.append({'units':ids,'result':result})
        if graph['winner']:
            retain(graph,list(range(len(units))),True)
            if segments and segments[-1]['result'].get('audit_error'):graph=segments[-1]['result']
        elif any(not g for g in groups):
            # Isolate independent assertions on either side of a hole. Never
            # pass final observations to a detached segment as local evidence.
            start=0
            for i in range(len(groups)+1):
                if i==len(groups) or not groups[i]:
                    if start<i:
                        local=solve(self.base,groups[start:i],limit=self.limit,native_unification=self.native_unification,recursive_context=evidence is not None)
                        retain(local,list(range(start,i)))
                    start=i+1
        result={'units':rows,'graph':deepcopy(graph) if self.incremental else graph,'segments':segments,'hypothetical_worlds':worlds,
                'native_world':native,'native_chronology_unverified':bool(native.chronological and native.gaps),'source_complete':bool(units) and all(r['status']!='open' for r in rows) and graph['winner'] is not None and not any(c.deferred or c.scope_open or not c.lexical for c in graph['winner']['choices']),
                'support_verified':False,'committed':False,'work':{'units_generated':len(units)-generated_start,'units_reused':generated_start,'new_graph_attempts':graph.get('new_attempted',graph['attempted'])}}
        if self._attention is not None:result['work']['native_attention']={**self._attention.work,'retained_choices':sum(map(len,self._attention.choices.values())), 'incomplete_units':sorted(self._attention.incomplete_at)}
        if self._relational_models is not None:result['recursive_relational_acquisition']=encode(self._relational_models)
        if self.cognition_loop:
            acquisitions=[r['provisional_acquisition'] for r in rows[generated_start:] if 'provisional_acquisition' in r]
            result['work'].update(online_graph_attempts=sum(a['graph_attempts'] for a in acquisitions),provisional_acquisition_work=sum(a['work'] for a in acquisitions),provisional_acquisition_paths=sum(a['paths'] for a in acquisitions),provisional_acquisition_exhausted=any(a['exhausted'] for a in acquisitions))
        if self.unified:
            result['consensus']=consensus_projection(self.base,groups,graph,exhausted_units=[r['index'] for r in rows if r['graph_exhausted']],limit=self.limit,progressive=self.progressive,convergence=self.convergence,source_rows=rows,recursive_scope=self.recursive_scope,native_unification=self.native_unification,evidence_context=evidence,joint_operands=self.joint_operands)
        if role_review is not None:
            result['consensus']['native_role_grounding']=role_review
            result['work']['role_attention']={k:v for k,v in role_review.items() if k not in {'grounding','hypotheses'}}
            for unit in result['consensus']['units']:
                checks=rows[unit['unit']].get('native_role_grounding',())
                if checks:
                    states={r['status'] for r in checks}
                    unit['native_grounding_status']=('incompatible' if states=={'incompatible'} else 'compatible' if states=={'compatible'} else 'underdetermined')
            if any(c.role_reconsideration for p in graph['ranked']+graph['pending_hypotheses'] for c in p['choices']):
                result['source_complete']=False
        if identity_review is not None:
            result['consensus']['identity_frontier']=identity_review
        if analogy is not None:
            result['consensus']['analogical_frontier']=encode(analogy)
        if self.fragments and not self.base.chronological:
            result['consensus']['fragment_dependencies']=[{'unit':r['index'],**r['fragment_evidence']} for r in rows if 'fragment_evidence' in r]
        if self.operations and not self.base.chronological:
            from .operation_frontier import project_operations
            consensus=result['consensus']
            consensus.update(project_operations(rows,consensus,limit=min(self.limit,128),scoped=self.scoped_operations))
            if self.scoped_operations:
                from .operation_roles import project_scopes
                consensus.update(project_scopes(rows,consensus,limit=min(self.limit,128)))
                for dependency in consensus['scoped_operation_dependencies']:
                    consensus['units'][dependency['unit']]['scope_status']=dependency['status']
            for dependency in consensus['operation_dependencies']:
                # Keep the unknown action's source identity in the same unit
                # view without upgrading it to a closed assertion.
                consensus['units'][dependency['unit']]['operation_status']=dependency['status']
        if self.conditional_computation and not self.base.chronological:
            from .evidence_context import ConditionalContext
            rules=[]
            if self.cognition_loop and self._relational_models:
                rules=[m for m in self._relational_models['models'] if m['rule'] is not None]
                if any(isinstance(c.node,Form) and c.node.op=='if' for g in groups for c in g):
                    acquired,_=self._prefix_models(groups,rows,evidence)
                    result['provisional_rule_acquisition']=encode(acquired)
                    result['work']['provisional_rule_work']=acquired['work']
                    rules.extend(m for m in acquired['models'] if m['rule'] is not None)
            v=result['consensus'];context=ConditionalContext(self.base,v['working_world'],groups,graph,rows,v,limit=self.limit,contextual_activation=self.contextual_activation,spreading_activation=self.spreading_activation,operand_activation=self.operand_activation,learned_rules=rules,addressed_operands=self.operand_attention)
            if (self.operand_attention and self._attention.incomplete_at) or (role_review and role_review['exhausted']):context.exhausted=True
            v['conditional_context']=context
            v['conditional_frontier']=context.describe()
        if evidence is not None:result['work']['shared_evidence']=evidence.stats()
        return result
