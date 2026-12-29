"""Versioned CEMM public facade. Journal writes are explicit. All text QA uses Decision."""
from __future__ import annotations
from dataclasses import asdict,replace
from copy import deepcopy
from pathlib import Path
import json,re
from ._training import Sapiens as LegacyTraining
from .inference import Answer,ChoiceAnswer
from .journal import Journal,digest
from .situation import Situation,key,unique
from .decision import answer,select,Decision
from .knowledge import align,tokens
from .nucleus import BeliefKernel, Evidence
from .acquired import AcquiredLanguageMemory

_SPLIT=re.compile(r'(?<=[.!?])(?:["”])?\s+|\n+')
def segment(text):
    # Abbreviation stems are curriculum data (``abbreviations``), so
    # any language's declared abbreviations suppress the split.
    from .construction import Lexicon
    _abbrev={str(x).casefold().rstrip('.')
             for x in Lexicon.default().data.get('abbreviations',())}
    start=0
    for sep in _SPLIT.finditer(text):
        raw=text[start:sep.start()]
        _tail=raw.split()
        if _tail and _tail[-1].casefold().rstrip('.') in _abbrev:continue
        if raw.strip():yield raw.strip(),start+len(raw)-len(raw.lstrip())
        start=sep.end()
    if text[start:].strip():yield text[start:].strip(),start+len(text[start:])-len(text[start:].lstrip())


class Sapiens(LegacyTraining):
    def __init__(self,*,beam=32,learning=True,tracker=None,language=None,
                 frontier=False,frontier_config=None,unified=False):
        self.journal=Journal()
        self.document='d1'
        self._doc_no=1
        self._recall=None
        self._branch=''
        self._unified=bool(unified)
        self._unified_view=None
        self._unified_serial=0
        self._frontier=bool(frontier)
        self._frontier_config=frontier_config
        self._views={}
        self._initializing=True
        self.language=language or AcquiredLanguageMemory.default()
        super().__init__(beam=beam,learning=learning,tracker=tracker)
        self._initializing=False
        self._activate()

    def apply_school_grammar(self):
        """Seed starter-English school grammar lessons (opt-in, data only)."""
        self._apply_school_grammar()
        return self

    def _apply_school_grammar(self):
        """Load basic school-grammar template lessons (data only) once per language."""
        if getattr(self.language,'_school_grammar_applied',False):
            return
        try:
            from .templates import tuplify
            _path=Path(__file__).resolve().parent.parent/'curricula'/'school_grammar.json'
            if not _path.is_file():
                return
            _data=json.loads(_path.read_text(encoding='utf8'))
            for _ex in _data.get('examples',()):
                self.language.teach_template(
                    str(_ex['text']), tuplify(_ex['template']), dict(_ex.get('anchors',{}) or {}),
                    'curriculum:school-grammar', goal=str(_ex.get('goal','T')))
            from .templates import induce_question_grammar as _induce
            _induce(self.language.template_language, self.language.lexicon)
            self.language._school_grammar_applied=True
        except Exception:
            pass
    @property
    def revision(self):return self.journal.revision
    def view(self,*,as_of=None,branch=None,source=None,document=None,at=None,frontier=None):
        active_key=(document or self.document,self.revision if as_of is None else as_of,
             self._branch if branch is None else branch,source,at)
        resolved_frontier=self._frontier if frontier is None else bool(frontier)
        key=active_key+(resolved_frontier,)
        if key not in self._views:
            if len(self._views)>=12:self._views.pop(next(iter(self._views)))
            self._views[key]=Situation(self.journal.active(*active_key),self.beam,
                                        self.language,frontier=resolved_frontier)
        return self._views[key]
    def _frontier_view(self,cut):
        cut=dict(cut or {})
        cut.pop('frontier',None)
        if self._recall and not cut:
            return self.view(document=self._recall,frontier=True)
        return self.view(frontier=True,**cut)
    def _activate(self):
        self._views.clear()
        self.current=self.view()
        self.nucleus=self.current.k
        # One-way compatibility projection for observers of the old training graph.
        from .world import World
        from .inference import Branch
        w=World()
        for c in self.current.claims:
            if c.phase!='actual' or c.sign<0 or c.context:continue
            w.now=c.time
            w.record(('ι',c.uid,'op',c.op),True,tuple(e.source for e in c.proof))
        self.branches=[Branch(w,0.)]
        self.text=' '.join(r.data['text'] for r in self.current.records if r.kind=='text')
    def _commit(self,batch):
        old=self.journal
        # _commit only changes observations, not the immutable curriculum.
        snapshot=self.language.export()
        old_language=deepcopy(snapshot,{id(snapshot['base']):snapshot['base'],
                                      id(snapshot['lessons']):snapshot['lessons']})
        candidate=Journal(old.records,log=getattr(old,'_log',None))
        log_mark=old._log.mark() if getattr(old,'_log',None) is not None else None
        written=candidate.commit(batch)
        if not written:return self
        self.journal=candidate
        try:
            removed={f'r{n}' for rec in written if rec.kind=='withdraw' for n in rec.data}
            if removed:self.language.invalidate_records(removed)
            self._activate()
            if self.learning:
                changed=False
                docs={r.document for r in written}
                docs.update(r.document for r in old.records if r.key in removed)
                for document in sorted(docs):
                    if document=='*':continue
                    view=self.current if document==self.document else self.view(document=document)
                    rows=[r for r in written if r.kind=='text' and r.document==document]
                    if removed:
                        # Restoring a withdrawn record reopens its observation.
                        prior={r.key for r in old.active(document,branch=self._branch)}
                        rows=[r for r in view.records if r.kind=='text' and r.key not in prior]
                    fresh={r.key for r in written if r.document==document and
                           r.kind in ('text','structured','perception')}
                    if removed:fresh.update(r.key for r in view.records if r.key not in prior)
                    if not fresh and not removed:continue
                    admission=self.language.learning_evidence(view)
                    changed=self.language.reconcile_effects(view,admission=admission) or changed
                    changed=self.language.reconcile_groundings(view,fresh,admission) or changed
                    by_source={}
                    for r in rows:by_source.setdefault(r.source,[]).append(r.key)
                    for source,keys in by_source.items():
                        changed=self.language.observe_episode(view,keys,source,admission=admission) or changed
                    for _rec in rows:
                        if _rec.kind=='text':
                            changed=self.language.learn_text(_rec.key,_rec.data.get('text','')) or changed
                if changed:self._activate()
            self._recall=None
        except Exception:
            self.journal=old
            if log_mark is not None and getattr(old,'_log',None) is not None:
                old._log.rollback(log_mark)
            self.language=AcquiredLanguageMemory.load(old_language)
            self._activate()
            raise
        return self
    def new_episode(self,name=None):
        if self._initializing:return super().new_episode()
        self._recall=None if name else self.document
        self._doc_no+=1
        self.document=name or f'd{self._doc_no}'
        self._activate()
        return self
    def teach_template(self,text,template,anchors,source,weight=1.,goal='T'):
        """Teach one tag-free native template construction from a correspondence."""
        self.language.teach_template(text,template,anchors,str(source),weight,goal=goal)
        return self

    def _unified_situation(self):
        if self._unified_view is None:
            self._unified_view=Situation((),self.beam,self.language,frontier=True)
            self._unified_view._unified=True
        return self._unified_view

    def _unified_ingest(self,story):
        from .templates import materialize, merge_templates, templates_from_claims, templates_from_states, templates_from_causes
        view=self._unified_situation()
        _trans_keys=set()
        _bridge_pending=[]
        try:
            _src=getattr(view,'_source_texts',None)
            if _src is None:
                _src=[]; view._source_texts=_src
            _src.append(story)
        except Exception:
            pass
        records=[r for r in self.current.records if r.kind=='text']
        sentences=[str(r.data.get('text','')) for r in records] or [s for s,_o in self.language.segment(story)]
        # Pass 1: collect every candidate template (chart winners/alternatives or
        # starter-bridge trees) before materializing, so transition-covered
        # fluents can be excluded consistently regardless of their source path.
        _pending=[]
        for index,sentence in enumerate(sentences):
            rid=records[index].key if index < len(records) else f'u{index+1}'
            _scored=self.language.parse_template_scored(sentence,goal='T',limit=8)
            trees=[_m for _m,_s,_src in _scored]
            if trees:
                from .templates import has_pronoun_leaf as _has_pron
                if _has_pron(trees[0], self.language):
                    trees=()
            if trees:
                merged=trees[0]
                _alternatives=[]
                for _oi,other in enumerate(trees[1:],1):
                    combined=merge_templates(merged,other)
                    if combined is not None:
                        merged=combined
                    else:
                        _alternatives.append(_oi)
                import math as _math
                _scores=[float(_s) for _m,_s,_src in _scored]
                _top=max(_scores) if _scores else 0.
                _den=sum(_math.exp(_s-_top) for _s in _scores) or 1.
                _weights=[_math.exp(_s-_top)/_den for _s in _scores]
                _conf=_weights[0] if _weights else 1.0
                _pending.append((rid,merged,min(1.0,max(0.01,_conf))))
                _made=0
                for _oi in _alternatives:
                    if _made>=2 or _weights[_oi] < 0.15:
                        continue
                    _pending.append((rid,trees[_oi],min(1.0,max(0.01,_weights[_oi]))))
                    _made+=1
                continue
            rec_claims=[c for c in self.current.claims if str(c.uid).split('.')[0]==rid]
            try:
                local=templates_from_claims(self.current, claims=rec_claims)
            except Exception:
                local=()
            _pending.extend((rid,tree,1.0) for tree in local)
        for _rid,_tree,_conf in _pending:
            if _tree[0]=='t:trans':
                _trans_keys.add((str(_tree[1]),str(_tree[2])))
        # Pass 2: materialize; a standalone fluent superseded by a transition
        # for the same (relation, bearer) never stays open alongside it.
        for _rid,_tree,_conf in _pending:
            if _tree[0]=='t:fluent' and (str(_tree[1]),str(_tree[2])) in _trans_keys:
                continue
            try:
                materialize(view,_tree,source_uid=_rid,confidence=_conf)
            except Exception:
                continue
        # Derived kernel fluents and causal links (consequences, not claims).
        try:
            _seen_states={(str(st.relation),str(view.display(st.subject)),str(view.display(st.value)),st.start,st.end)
                          for st in view.k.states}
            for tree in templates_from_states(self.current, exclude=_trans_keys):
                _rel=str(tree[1]); _subj=str(tree[2]); _val=str(tree[3])
                _key=(_rel,_subj,_val,tree[7],tree[8])
                _norm_key=((_rel.split('::')[-1] if '::' not in _rel else _rel),_subj,_val,tree[7],tree[8])
                if _norm_key in _seen_states or _key in _seen_states:
                    continue
                try:
                    materialize(view,tree,source_uid='derived')
                except Exception:
                    continue
                _seen_states.add(_norm_key)
        except Exception:
            pass
        try:
            _sigs=getattr(view,'_unified_cause_sigs',None)
            if _sigs is None:
                _sigs=set(); view._unified_cause_sigs=_sigs
            for tree in templates_from_causes(self.current):
                if tree in _sigs:
                    continue
                _sigs.add(tree)
                try:
                    materialize(view,tree,source_uid='cause')
                except Exception:
                    continue
        except Exception:
            pass
        # Sync entity types from the legacy kernel (by display surface), then
        # learn slot-type priors from unified participations.
        try:
            from .templates import learn_role_priors as _learn_priors
            _legacy_types = {}
            for _eid, _ent in self.current.k.entities.items():
                _t = getattr(_ent, 'types', {}) or {}
                if _t:
                    _legacy_types[str(self.current.display(_eid)).casefold()] = dict(_t)
            for _eid, _ent in view.k.entities.items():
                _lt = _legacy_types.get(str(view.display(_eid)).casefold())
                if _lt and not getattr(_ent, 'types', None):
                    _ent.types = dict(_lt)
            _learn_priors(view)
        except Exception:
            pass
        return self

    def read(self,story,*,source=None,delivery=None,at=None,document=None):
        if not isinstance(story,str):raise TypeError('text expected')
        origin=source or delivery
        doc=document or self.document
        batch=[(origin or f'r{self.revision+i+1}',doc,'text',dict(text=sentence,offset=offset),at,
                f'{delivery}/{i}' if delivery else '',self._branch)
               for i,(sentence,offset) in enumerate(self.language.segment(story))]
        result=self._commit(batch)
        if getattr(self,'_unified',False):
            self._unified_ingest(story)
        return result
    def read_batch(self,reports,*,document=None):
        """Commit (source,text) records together, keeping per-source retraction.
        Learning and projection occur at the end of the transaction.
        """
        doc=document or self.document
        batch=[]
        for source,text in reports:
            if not source or not isinstance(text,str):raise ValueError('expected source and text')
            batch.extend((source,doc,'text',dict(text=sentence,offset=offset),None,'',self._branch)
                         for sentence,offset in self.language.segment(text))
        result=self._commit(batch) if batch else self
        if batch and getattr(self,'_unified',False):
            self._unified_ingest(' '.join(text for _s,text in reports))
        return result
    def assert_events(self,claims,*,source=None,at=None,delivery=''):
        """Atomically admit all proposals belonging to one source occurrence."""
        if not claims or any(not c.get("op") for c in claims):raise ValueError("empty or incomplete proposal set")
        return self._commit([(source or delivery or f'r{self.revision+1}',self.document,'structured',
                            dict(claims=list(claims)),at,delivery,self._branch)])
    def assert_event(self,op,*,source=None,at=None,delivery='',observed=False,**roles):
        if not op or not roles:raise ValueError('predicate and roles required')
        return self._commit([(source or delivery or f'r{self.revision+1}',self.document,
            'perception' if observed else 'structured',dict(claim=dict(op=op,**roles)),at,delivery,self._branch)])
    def observe(self,entity,relation,value,*,source=None,at=None,**meta):
        return self.assert_event('state',actor=entity,relation=relation,value=value,source=source,observed=True,at=at,**meta)
    def withdraw(self,record,*,source=None):
        rev=int(str(record).removeprefix('r'))
        return self._commit([(source or f'withdraw-{self.revision+1}',self.document,'withdraw',[rev],None,'',self._branch)])
    def retract(self,source):
        targets=[r.rev for r in self.journal.records if r.source==source and (not r.branch or r.branch==self._branch)]
        changed=self.classroom.retract(source)|self.language.retract(source)
        if targets:return self._commit([(f'retract-{self.revision+1}',self.document,'withdraw',targets,None,'',self._branch)])
        if changed:self._activate()
        return self
    def correct(self,record,text,*,source):
        rev=int(str(record).removeprefix('r'))
        if rev<1 or rev>self.revision:raise ValueError('invalid revision')
        old=self.journal.records[rev-1]
        return self._commit([(source,old.document,'withdraw',[rev],None,'',self._branch),
                             (source,old.document,'text',dict(text=text,offset=0),old.valid,'',self._branch)])
    def fork(self,branch):
        if not branch:raise ValueError('branch ID needed')
        other=deepcopy(self)
        other._branch=branch
        other._activate()
        return other
    def _query_view(self,cut):
        return self.view(document=self._recall) if self._recall and not cut else self.view(**cut)
    def summarize(self,limit=None,**cut):
        from .retelling import summarize
        return summarize(self._query_view(cut),limit)
    def verify_summary(self,report,**cut):
        from .retelling import verify
        return verify(self._query_view(cut),report)
    def _frontier_replays(self,v,question,d):
        records=v.records
        language_sources=self.language.provenance_sources
        if not set(d.evidence)<={r.source for r in records}|language_sources:return False
        sub=tuple(r for r in records if r.source in d.evidence)
        if len(sub)==len(records):return True
        from .frontier import execute_frontier
        witness_view=Situation(sub,self.beam,self.language,frontier=True)
        w=execute_frontier(witness_view,question,graded=False,
                             config=getattr(self,'_frontier_config',None),_replaying=True)
        return (w.value,w.status)==(d.value,d.status)
    def comprehend(self,question,**cut):
        """Graded native comprehension: best candidate with honest status.

        Unlike decide(), a hypothesis value may be returned with its open
        dependencies named; 'supported' still requires full soft coverage,
        a committed (non-rival) frame, proof validation, and subset replay.
        """
        _unified_candidate=None
        if getattr(self,'_unified',False) and not cut:
            try:
                _scored_q=self.language.parse_template_scored(question,goal='Q',limit=8)
                trees=[_m for _m,_s,_src in _scored_q]
            except Exception:
                _scored_q=(); trees=()
            if trees:
                from .templates import execute_template, has_pronoun_leaf as _has_pron
                from .frontier import _coverage_key as _covkey
                trees=[_t for _t in trees if not _has_pron(_t, self.language)]
                _best=None; _best_key=None
                from .templates import (tree_role_score as _role_score, tree_incompatible as _incompat,
                                        tree_topology as _topology, TRANS as _TT,
                                        tree_proposal_agreement as _agreement)
                import math as _math
                _topos=[_topology(_t) for _t in trees]
                _has_trans=any(_TT in _tp for _tp in _topos)
                _qscores=[float(_s) for _m,_s,_src in _scored_q]
                _qtop=max(_qscores) if _qscores else 0.
                _qden=sum(_math.exp(_s-_qtop) for _s in _qscores) or 1.
                _qweights=[_math.exp(_s-_qtop)/_qden for _s in _qscores]
                for _ti,_tree in enumerate(trees):
                    _uv=self._unified_situation()
                    d=execute_template(_uv,_tree,
                                       select_holes=('h0',),mode='bind',
                                       question=question,
                                       config=getattr(self,'_frontier_config',None))
                    if d.status=='supported':
                        return d
                    if d.status!='unknown' and d.value is not None \
                            and all(_s=='satisfied' for _t,_s in (getattr(d,'term_coverage',()) or ())):
                        _mass=float(d.probabilities[0][1]) if getattr(d,'probabilities',()) else 0.
                        _w=_qweights[_ti] if _ti < len(_qweights) else 0.
                        _agree=_agreement(_uv, _tree, question)
                        _key=(1 if _incompat(_uv, _tree) else 0,
                              0 if d.status=='hypothesis' else 1, _covkey(d.term_coverage),
                              (0 if (_TT in _topos[_ti] or not _has_trans) else 1),
                              -_agree, -(_w*_mass), -_role_score(_uv, _tree))
                        if _best_key is None or _key<_best_key:
                            _best_key=_key; _best=d
                if _best is not None and _unified_candidate is None:
                    _unified_candidate=_best
            # Starter bridge: Compiler causal/state/boundary plans as templates.
            # Uncertified unified candidates rescue legacy abstentions only;
            # they never displace a legacy graded value.
            try:
                from .templates import execute_template, template_from_plan
                from .questions import Compiler as _Compiler
                _uv=self._unified_situation()
                _lv=self._frontier_view(cut)
                for _req in _Compiler(_lv).compile(question):
                    _tree=template_from_plan(_lv,_req.plan)
                    if _tree is None:
                        continue
                    _d=execute_template(_uv,_tree,select_holes=('h0',),mode='bind',
                                         question=question,
                                         config=getattr(self,'_frontier_config',None))
                    if _d.status=='supported':
                        return _d
                    if _d.value is not None and _unified_candidate is None \
                            and all(_s=='satisfied' for _t,_s in (getattr(_d,'term_coverage',()) or ())):
                        _unified_candidate=_d
                        break
            except Exception:
                pass
        from .frontier import execute_frontier
        v=self._frontier_view(cut)
        _legacy=execute_frontier(v,question,graded=True,
                                  config=getattr(self,'_frontier_config',None))
        if _legacy.value is not None:
            return _legacy
        if _unified_candidate is not None:
            return _unified_candidate
        return _legacy
    def decide(self,question,**cut):
        from .retelling import decision
        v=self._query_view(cut)
        is_frontier=getattr(self,'_frontier',False)
        narrative=decision(v,question)
        if narrative is not None:
            if is_frontier and narrative.status=='hypothesis':
                return replace(narrative,status='unresolved',value=None,proof_hash='')
            return narrative
        if is_frontier:
            from .frontier import execute_frontier
            frontier_d=execute_frontier(v,question,graded=False,
                                          config=getattr(self,'_frontier_config',None))
            if frontier_d.status=='supported':
                if not self._frontier_replays(v,question,frontier_d):
                    return replace(frontier_d,status='unresolved',value=None,proof_hash='',missing=('source replay failed',))
                return frontier_d
            # An uncertified frontier hypothesis is graded comprehension only;
            # strict decide() falls through to legacy certification, and
            # uncovered topologies also use the legacy compiler.
        d=answer(v,question)
        if d.status in ('supported','contradicted','assumed','disputed') and not self._replays(v,question,d):
            return replace(d,status='unresolved',value=None,proof_hash='',missing=('source replay failed',))
        if is_frontier and d.status=='hypothesis':
            return replace(d,status='unresolved',value=None,proof_hash='')
        return d
    def diagnose(self,question,**cut):
        from .draft import diagnose
        return diagnose(self._query_view(cut),question,self.decide(question,**cut))
    def predict(self,question,**cut):
        """Opt in to a tentative source span when no execution succeeds."""
        d=self.decide(question,**cut)
        if d.status!='unknown' or cut.get('branch',self._branch):return d
        from .proposals import propose
        return propose(self._query_view(cut),question,d)
    def retrieve(self,question,**cut):
        """Project a source excerpt. Interpretations already live on the decision."""
        d=self.decide(question,**cut)
        if d.status!='unknown' or cut.get('branch',self._branch):return d
        from .proposals import retrieve
        return retrieve(self._query_view(cut),question,d)
    def see(self,detections,*,predicted=None,expect=None):
        items=tuple(detections)
        if expect is not None:
            if predicted is not None:raise ValueError("one forecast source at a time")
            predicted=self.expect(expect)
        alts=self.tracker.step(items,predicted=predicted)
        self._frames=(self._frames+[items])[-self.tracker.window:]
        if alts:
            ids=alts[0].ids
            if self.learning:self.concepts.describe(items,ids)
            facts=sorted(self._facts(ids),key=str)
            self._commit([(f'@perception:{self.tracker.time}',self.document,'tracks',dict(ids=ids,facts=facts),self.tracker.time,'',self._branch)])
        return alts
    def ask(self,text,**cut):
        d=self.decide(text,**cut)
        value=None if d.value is None else ('yes' if d.value is True else 'no' if d.value is False else str(d.value).casefold())
        return Answer(value,d.status,d.evidence,d.probabilities,d.program,d.missing,
                      d.spans[0][1:] if d.spans else (),d.truncated)
    def choose(self,text,options,**cut):
        options=tuple(options)
        d=self.decide(text,**cut)
        idx=select(d,options,self.language.scalar,self.language)
        if idx is None and options:
            # Reconstruct every offered answer against the same native
            # episode instead of treating its surface similarity as a vote.
            # Operators come from living language memory; contextual clauses
            # constrain the eligible events before scoring.  This supports
            # causal/conditional multiple choice without reviving the old
            # procedural English choice engine.
            v=self._query_view(cut)
            question_tokens=tuple(w for chunk in self.language.lexicon.chunks(text)
                                  for w in chunk)
            context_at=next((i for i,w in enumerate(question_tokens)
                             if i>0 and w.has('context_link')),None)
            context=(key(' '.join(w.form for w in question_tokens[context_at:]
                                  if not w.has('drop')))
                     if context_at is not None else '')
            candidates=[c for c in v.claims if not context or c.context==context]
            operations={c.op for c in candidates}
            role_words={word for c in candidates for _,value in c.roles
                        for word in key(v.display(value)).split()}
            ranked=[]
            for index,option in enumerate(options):
                words=tuple(w for chunk in self.language.lexicon.chunks(option)
                            for w in chunk)
                option_ops={self.language.lemma(w.form) for w in words
                            if self.language.lemma(w.form) in operations}
                proposed={self.language.lemma(w.form) for w in words
                          if w.has('verb_like','predicates','motion','travel','own_state',
                                   'goal','attitude','cop')}
                missing=len(proposed-operations)
                content={key(w.form) for w in words
                         if not w.has('drop','skip','aux','cop','modal','interrogative',
                                      'link','clause_link','relative','goal_link') and
                         self.language.lemma(w.form) not in option_ops}
                score=3*len(option_ops)-2*missing+len(content&role_words)
                evidence=unique(e.source for c in candidates if c.op in option_ops
                                for e in c.proof)
                ranked.append((score,index,evidence))
            ranked.sort(reverse=True)
            if (ranked[0][0]>0 and
                    (len(ranked)==1 or ranked[0][0]-ranked[1][0]>=2)):
                _,idx,semantic_evidence=ranked[0]
            else:semantic_evidence=()
        else:semantic_evidence=()
        return ChoiceAnswer(None if idx is None else options[idx],idx,
            ('hypothesis' if d.status=='hypothesis' else 'native-supported') if idx is not None else ('no-match' if d.value is not None else d.status),
            (),d.evidence or semantic_evidence)
    def account(self,question=None,**cut):
        # Questions never mutate the ledger of reports.
        from .accounting import query
        v=self._query_view(cut)
        data={'records':{r:v.k.account(r) for r in v.k.accounts}}
        if question is not None:
            data['question']=query(v,question,self.decide(question,**cut))
        return data

    def explain(self,question,**cut):
        v=self._query_view(cut)
        d=self.decide(question,**cut)
        return dict(decision=asdict(d),trace=self.diagnose(question,**cut),observations=[asdict(r) for r in v.records if r.source in d.evidence],
                    effects=[t for t in v.transitions if set(t[-1])<=set(d.evidence)],blocked=v.blocked)
    def verify(self,question,decision,**cut):
        """Rebuild from live source reports, then replay the proof's source closure alone."""
        if decision.route=='retelling':
            from .retelling import verify_decision
            return verify_decision(self._query_view(cut),question,decision)
        if decision.status not in ('supported','contradicted','disputed','assumed') or not decision.evidence:return False
        v=self._query_view(cut)
        records=v.records
        language_sources=self.language.provenance_sources
        if not set(decision.evidence)<={r.source for r in records}|language_sources:return False
        if decision!=answer(Situation(records,self.beam,self.language),question):return False
        return self._replays(v,question,decision)
    def _replays(self,v,question,decision):
        # A proof may rely on explicit teaching, but no other lesson is silently trusted.
        records=v.records
        from .proof import validate,covers_question
        if not validate(v,decision) or not covers_question(v,question,decision.program):return False
        language_sources=self.language.provenance_sources
        if not set(decision.evidence)<={r.source for r in records}|language_sources:return False
        sub=tuple(r for r in records if r.source in decision.evidence)
        if len(sub)==len(records):return True
        witness=answer(Situation(sub,self.beam,self.language),question)
        return (witness.value,witness.status)==(decision.value,decision.status)
    def clarify(self,question,choice,*,source):
        d=self.decide(question)
        if d.status!='unresolved' or key(choice) not in {key(x) for x in d.alternatives}:raise ValueError('not a live alternative')
        mentions=[m for m in self.nucleus.mentions.values() if {key(self.current.display(i)) for i,p in self.nucleus.binding_options(m.identity)}=={key(x) for x in d.alternatives}]
        if len(mentions)>1:
            leaves={e[2][0] for _,rows in d.proofs for e in rows if e[1]=='report'}
            mentions=[m for m in mentions if dict(m.features).get('address','').split('.')[0] in leaves]
        if len(mentions)!=1:raise ValueError('specify a unique mention')
        address=dict(mentions[0].features).get('address')
        if not address:raise ValueError('no source occurrence')
        self.lesson('resolve',address,choice,source=source,local=True)
        return self.decide(question)
    def lesson(self,kind,key_,value,*,source,local=False,**extra):
        if not self.learning:raise ValueError('learning disabled')
        doc=self.document if local else '*'
        return self._commit([(source,doc,'lesson',dict(type=kind,key=key_,value=value,**extra),None,'',self._branch)])
    def propose(self,form,meaning,*,source):
        """Retain an unconfirmed lexical hypothesis without executing its effects."""
        return self.lesson('pending',form,meaning,source=source,local=True)
    def confirm(self,record,*,source):
        index=int(str(record).removeprefix('r'))
        r=next((r for r in self.current.records if r.rev==index),None)
        if not r or r.kind!='lesson' or r.data.get('type')!='pending':
            raise ValueError('expected live pending hypothesis')
        lesson=deepcopy(self.language.lessons.get(source,{'revision':1}))
        lesson.setdefault('forms',{})[str(r.data['key']).casefold()]=str(r.data['value']).casefold()
        lesson['support_sources']=list(dict.fromkeys((*lesson.get('support_sources',()),r.source)))
        lesson['requires_sources']=list(dict.fromkeys((*lesson.get('requires_sources',()),r.source)))
        self.language.learn(lesson,source)
        return self.lesson('operator',r.data['key'],r.data['value'],source=source,requires=r.rev)
    def teach_pronoun(self,person,form,*,source):
        _w=self.language.lexicon.word(str(form).casefold())
        if not (_w.has('person_ref','plural_ref','subject_ref')
                and not _w.has('first_person','second_person')):
            raise ValueError('subject form required')
        return self.lesson('pronoun',key(person),form.casefold(),source=source,local=True)
    def teach_association(self,cue,concept,*,source):
        return self.lesson('association',cue,concept,source=source)
    def teach_operator(self,form,meaning,*,source,weight=1.):
        if weight<=0:raise ValueError('positive weight needed')
        lesson=deepcopy(self.language.lessons.get(source,{'revision':1}))
        lesson.setdefault('forms',{})[str(form).casefold()]=str(meaning).casefold()
        self.language.learn(lesson,source)
        return self.lesson('operator',form,meaning,source=source,weight=weight)
    def teach_selection(self,operator,role,classes,*,source):
        """A source-owned disjunction of acceptable types for one argument."""
        classes=(classes,) if isinstance(classes,str) else tuple(classes)
        if not operator or not role or not classes or any(not isinstance(x,str) or not x for x in classes):
            raise ValueError('type constraints require operator, port and categories')
        return self.lesson('selection',operator,None,source=source,role=role,classes=classes)
    def teach_transition(self,op,*,requires,effects,source):
        """Teach a guarded effect as triples of relation and two event roles."""
        guards=tuple(tuple(t) for t in requires)
        writes=tuple(tuple(t) for t in effects)
        if not op or not guards or not writes or any(len(t)!=3 or
                not all(isinstance(x,str) and x for x in t) for t in guards+writes):
            raise ValueError('expected nonempty relation/subject role/value role triples')
        return self.lesson('transition',op,None,source=source,guards=guards,writes=writes)
    def teach_effect(self,op,relation,subject_role,value_role,*,source):
        return self.lesson('effect',op,None,source=source,effect=[relation,subject_role,value_role])
    def demonstrate_effect(self,op,roles,before,after,*,source):
        """Induce role-relative effects from a verified before/after contrast."""
        inverse={v:k for k,v in roles.items() if list(roles.values()).count(v)==1}
        new=set(map(tuple,after))-set(map(tuple,before))
        effects=[(r,inverse[a],inverse[b]) for r,a,b in sorted(new) if a in inverse and b in inverse]
        if len(effects)!=1:raise ValueError('additional disambiguating evidence needed')
        return self.teach_effect(op,*effects[0],source=source)
    def teach_form(self,sentence,op,slots,*,source,requested=''):
        pattern=align(sentence,slots)
        if not any(w.startswith('$') for w in pattern):raise ValueError('example has no transferable slots')
        return self.lesson('construction',op,None,source=source,op=op,pattern=pattern,requested=requested)
    def teach_grammar(self,text,*,operator,source=None,name=None,**roles):
        src=source or f'teach-{self.revision+1}'
        slots={dict(subject='actor',object='item',target='to').get(k,k):v for k,v in roles.items()}
        self.teach_form(text,'',dict(op=operator,**slots),source=src)
        return self.nucleus.grammar.teach(text,dict(operator=operator,**roles),src,name)
    def diagnose_correction(self,text,value,*,source=None):
        """A corrected answer is specific testimony, never a global training label."""
        from .questions import Compiler
        requests=list(Compiler(self.current).compile(text))
        if not self.learning or len(requests)!=1 or requests[0].polar:return 'needs-clarification'
        terms=requests[0].plan.constraints
        if not terms or terms[0][0]!='event' or any(x[0]!='role' for x in terms[1:]):return 'needs-clarification'
        if any(x[3].startswith('?') and x[3]!='?answer' for x in terms[1:]):return 'needs-clarification'
        op=terms[0][2]
        ids=self.current.resolve(value,False)
        if len(ids)==1:value=self.current.display(ids[0])
        roles={x[2]:value if x[3]=='?answer' else self.current.display(x[3]) for x in terms[1:]}
        if not roles:return 'needs-clarification'
        self.assert_event(op,source=source,**roles)
        return 'structure_learned'
    def alternatives(self,text):
        return self.decide(text).probabilities
    def teach_concept(self,label,**knowledge):
        source=knowledge.pop('source',f'knowledge-{self.revision+1}')
        return self._commit([(source,'*','concept',dict(label=label,knowledge=knowledge),None,'',self._branch)])
    def teach_comprehension(self,lesson,*,source=None):
        if not self.learning:return self
        data=json.loads(Path(lesson).read_text(encoding='utf-8')) if isinstance(lesson,(str,Path)) else lesson
        src=source or digest(data)
        self.classroom.learn(data,src)
        self.language.learn(data,src)
        self._activate()
        return self
    def teach_interpretation(self,text,operator,*,source):
        """Apply source-owned success/failure feedback to form ranking."""
        if not self.learning:raise ValueError('learning disabled')
        self.language.teach_selection(text,operator,source)
        self._activate()
        return self
    def save(self,path):
        self.journal.checkpoint(path,document=self.document,branch=self._branch,doc_no=self._doc_no,
            learning=self.learning,beam=self.beam,recall=self._recall,grammar=self.nucleus.grammar.export(),
            classroom=self.classroom.sources,language=self.language.export())
    def load_practice(self,path):
        j,m=Journal.load(path)
        self.journal=j
        # An empty log (freshly created by open_memory) has no meta
        # frame yet: fall back to this reader's current settings.
        self.document=m.get('document',self.document)
        self._branch=m.get('branch',self._branch)
        self._recall=m.get('recall')
        self._doc_no=m.get('doc_no',self._doc_no)
        self.learning=m.get('learning',self.learning)
        self.beam=m.get('beam',self.beam)
        self.language=AcquiredLanguageMemory.load(m['language']) if 'language' in m else self.language
        self._activate()
        if 'grammar' in m:self.nucleus.grammar=self.nucleus.grammar.load(m['grammar'])
        for src,lesson in m.get('classroom',{}).items():self.classroom.learn(lesson,src)
        return self
    save_practice=save
    @classmethod
    def load(cls,path):return cls().load_practice(path)
    @classmethod
    def open_memory(cls,path):
        """Open a reader whose journal is the continuous memory log at
        ``path`` (created if absent): every later commit appends to
        the same log instead of requiring another whole checkpoint.
        Close it with ``reader.journal.close()`` when done."""
        from .journal import Journal as _Journal
        from .memory_log import MemoryLog as _MemoryLog, is_memory_log as _is_log
        if not Path(path).exists():
            _Journal.open_log(path).close()
        reader = cls.load(path)
        if _is_log(path):
            reader.journal._log = _MemoryLog(path, strict=True)
        return reader
