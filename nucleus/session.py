"""Bounded durable episode journal and cooperative reinterpretation.

Only input records, reviewed lessons and progress are durable; truth is rebuilt
from active evidence. SQLite serializes writers; old revisions remain in log.
"""
from copy import deepcopy
import json
from pathlib import Path
import re
import sqlite3
from .seed import load_seed
from .model import Atom, Form, Ref, Var, Number, atom, decode, encode
from .world import World, Gap
from .language import Grounder, unresolved, word_candidates
from .grounding import digest, observed_action_candidates
from .acquisition import repeated_schema, definition_entries, regular_forms, contextual_expectations, expected_action_candidates


def _reference_names(value):
    """Collect reference names from an encoded answer fragment."""
    names=set()
    if isinstance(value,dict):
        if value.get('type')=='Ref' and isinstance(value.get('name'),str):names.add(value['name'])
        else:
            for item in value.values():names|=_reference_names(item)
    elif isinstance(value,(list,tuple)):
        for item in value:names|=_reference_names(item)
    return names


class Engine:
    MAX_UNITS = 256
    # Ordinary source collections have their own existing document-unit cap.
    # A cold reconstruction may exceed a single situated episode's allowance.
    MAX_PROSE_UNITS = 2048
    PROFILE = 'grounded-episode/65'

    def __init__(self, db=None, *, source='scene', chronological=False, seed=None, language_adapter=None, diagnostics=True, trace_limit=1024,_upgrade_cognition=True,_upgrade_foundation=None,_journal_prefix=None):
        if not isinstance(diagnostics,bool) or not isinstance(trace_limit,int) or not 1<=trace_limit<=8192:raise ValueError('invalid_diagnostic_options')
        if type(_upgrade_cognition) is not bool:raise ValueError('invalid_cognitive_profile_option')
        # Historical/replay callers already disable cognitive registration.
        # Unless explicitly overridden, preserve that same pinned horizon for
        # the additive foundation profile as well.
        if _upgrade_foundation is None:_upgrade_foundation=_upgrade_cognition
        if type(_upgrade_foundation) is not bool:raise ValueError('invalid_foundation_profile_option')
        self.diagnostics,self.trace_limit=diagnostics,trace_limit
        self.db = sqlite3.connect(':memory:' if db is None else str(db))
        self.db.execute('PRAGMA busy_timeout=3000')
        self.db.execute('CREATE TABLE IF NOT EXISTS episode_log(seq INTEGER PRIMARY KEY, op TEXT NOT NULL, payload TEXT NOT NULL)')
        if _journal_prefix is not None:
            if db is not None:raise ValueError('journal_snapshot_requires_memory')
            self.db.executemany('INSERT INTO episode_log VALUES(?,?,?)',_journal_prefix)
        self.db.commit()
        if language_adapter not in {None,"en","native"}:raise Gap("unsupported_language_adapter")
        self.native_words={}
        self.seq = 0
        self.records = []
        self.questions = {}
        self.support_scopes = {}
        self.cognitive_goals = {}
        self.cognitive_profile = None
        self.foundation_profile = None
        self._prose_cache = {}
        self.confirmations = {}
        self.modal_senses = {}
        self.lessons = {}
        self.direct_lessons = {}
        self.definitions = {}
        self.pending_definitions = {}
        self.nominal_lessons = {}
        self.property_lessons = {}
        self.assumptions = {}
        self.rejections = {}
        self.cursor = 0
        self.seed = None
        base = deepcopy(seed) if seed is not None else load_seed()
        rows = self.db.execute('SELECT seq,op,payload FROM episode_log ORDER BY seq').fetchall()
        if not rows:
            self._append('init', {'profile':self.PROFILE,'source':source,'chronological':chronological,'seed':base,'language_adapter':language_adapter or 'en'})
        else:
            for seq, op, payload in rows:
                if seq != self.seq+1: raise Gap('journal_sequence')
                self._apply(op,json.loads(payload));self.seq=seq
            if seed is not None and digest(base)!=self.base_digest:
                raise Gap('seed_profile_mismatch')
        if language_adapter is not None and self.language_adapter!=language_adapter:raise Gap('language_adapter_mismatch')
        # Record the small native-operator upgrade separately from the pinned
        # original seed. Raw sources and reviewed lessons remain unchanged.
        from .cognitive_profile import upgrade_patch, extend_patch
        cognitive_patch=upgrade_patch(self.seed) if _upgrade_cognition else None
        from .foundation_profile import upgrade_patch as foundation_upgrade, extend_patch as foundation_extend
        protected=set(self.direct_lessons)|set(self.definitions)|set(self.nominal_lessons)|set(self.property_lessons)|set(self.native_words)
        foundation_patch=foundation_upgrade(self.seed,protected=protected) if _upgrade_foundation else None
        # Validate both plans before appending either automatic registration.
        # An incompatible native identity must not leave a partial upgrade.
        if cognitive_patch is not None:self._append('cognitive_profile',extend_patch(self.cognitive_profile,cognitive_patch))
        if foundation_patch is not None:self._append('foundation_profile',foundation_extend(self.foundation_profile,foundation_patch))
        self.w = self._blank()
        # Progress is a cursor, not a cached semantic conclusion. Reopen
        # deterministically reconstructs only the completed prefix.
        for record in self.records[:self.cursor]: self._process(self.w,record)

    def __enter__(self): return self
    def __exit__(self,*args): self.close()
    def close(self): self.db.close()

    @property
    def inputs(self):
        return [(r['text'],r['speaker'],r['addressee']) for r in self.records if r['active']]

    def _blank(self):
        world=World(source=self.source,chronological=self.chronological,seed=deepcopy(self.seed),confirmations=deepcopy(self.confirmations),learned_forms={surface:lesson['id'] for surface,lesson in self.lessons.items()},learned_frames={lesson['frame']:lesson['id'] for lesson in self.lessons.values() if 'schema' in lesson},learned_kinds={k:v['id'] for k,v in self.nominal_lessons.items() if 'head' in v},learned_modifiers={k:v['id'] for k,v in self.nominal_lessons.items() if 'domain' in v})
        world.diagnostics=self.diagnostics
        world.trace_limit=self.trace_limit
        world.decoding_records={}
        world.decoding_observer=None
        world._decode_selected=set()
        world.language_adapter=self.language_adapter
        from .native_pieces import active_bindings
        world.native_binding_gaps={}
        world.native_words=active_bindings(self,blocked=world.native_binding_gaps)
        world.modal_senses=deepcopy(self.modal_senses)
        world.property_lessons=deepcopy(self.property_lessons)
        world.source_assumptions=deepcopy(self.assumptions)
        return world

    def _native_base_seed(self):
        """The pinned native basis plus its exact recorded native upgrades."""
        base=deepcopy(self.base_seed)
        if self.cognitive_profile is not None:
            from .cognitive_profile import apply_patch
            apply_patch(base,self.cognitive_profile)
        if self.foundation_profile is not None:
            from .foundation_profile import apply_patch
            apply_patch(base,self.foundation_profile)
        return base

    def _apply(self, op, data):
        if op=='init':
            if self.seed is not None or data['profile']!=self.PROFILE: raise Gap('journal_profile_mismatch')
            self.language_adapter=data.get('language_adapter','en')
            self.source=data['source'];self.chronological=data['chronological'];self.base_seed=deepcopy(data['seed']);self.seed=deepcopy(self.base_seed);self.base_digest=digest(self.seed)
        elif op=='native_bind':
            self.native_words[data['surface']]=data;self.cursor=0
        elif op=='native_unbind':
            self.native_words.pop(data['surface'],None);self.cursor=0
        elif op=='append': self.records.extend(data)
        elif op=='support_scope':self.support_scopes[data['scope']]=data
        elif op=='cognitive_goal':self.cognitive_goals[data['id']]=data
        elif op=='cancel_cognitive_goal':self.cognitive_goals.pop(data['id'],None)
        elif op=='cognitive_profile':
            self.cognitive_profile=deepcopy(data);self._rebuild_seed()
        elif op=='foundation_profile':
            from .foundation_profile import apply_patch
            basis=deepcopy(self.base_seed)
            if self.cognitive_profile is not None:
                from .cognitive_profile import apply_patch as cognitive_apply
                cognitive_apply(basis,self.cognitive_profile)
            apply_patch(basis,data)
            self.foundation_profile=deepcopy(data);self._rebuild_seed()
        elif op=='search_progress':
            # Scheduling metadata shares the source journal without copying
            # every retained raw document on each unsuccessful provider call.
            self.support_scopes[data['scope']]['search_agenda']=data['agenda']
        elif op=='drop_support_scope':
            self.support_scopes.pop(data['scope'],None)
            self._prose_cache.pop(data['scope'],None)
            self.cognitive_goals={key:value for key,value in self.cognitive_goals.items()
                                  if value.get('source_scope')!=data['scope']}
        elif op=='source_knowledge':
            self.definitions.update({v['surface']:v for v in data['definitions']})
            self.records.extend(data['records']);self._rebuild_seed();self.cursor=0
        elif op=='replace':
            self.records[data['index']]=data['record'];self.cursor=0
            self.assumptions={k:v for k,v in self.assumptions.items() if v['step']<=data['index']}
            # Induced rules rely on a retained episode prefix, not on the
            # continued existence of trace identifiers after reinterpretation.
            roots={v['id'] for v in self.direct_lessons.values() if v.get('schema_through',0)>data['index']}
            if roots:self._revoke(roots);self._rebuild_seed()
        elif op in ('lesson','definition','unlearn'):
            if op=='lesson':self.direct_lessons[data['surface']]=data
            elif op=='definition':self.definitions[data['surface']]=data
            else:
                lesson=self.lessons.get(data['surface']) or self.definitions.get(data['surface'])
                if lesson:self._revoke({lesson['id']})
            self._rebuild_seed();self.cursor=0
        elif op=='nominal_lesson':
            self.nominal_lessons[data['surface']]=data;self._rebuild_seed();self.cursor=0
        elif op=='nominal_unlearn':
            self.nominal_lessons.pop(data['surface'],None);self._rebuild_seed();self.cursor=0
        elif op=='property_lesson':
            self.property_lessons[data['surface']]=data;self._rebuild_seed();self.cursor=0
        elif op=='property_unlearn':
            lesson=self.property_lessons.get(data['surface'])
            if lesson:self._revoke({lesson['id']})
            self._rebuild_seed();self.cursor=0
        elif op in {'assume','review_assumption'}:
            if data.get('revoke_lesson'):
                self._revoke({data['revoke_lesson']});self._rebuild_seed()
            if data.get('active',True):self.assumptions[data['input']]=data
            else:self.assumptions.pop(data['input'],None)
            if data.get('lesson'):
                self.direct_lessons[data['lesson']['surface']]=data['lesson'];self._rebuild_seed()
            self.cursor=0
        elif op=='reject_candidate':self.rejections.setdefault(data['target'],[]).append(data['candidate'])
        elif op=='confirm':
            self.confirmations[data['target']]=data['bindings'];self.cursor=0
        elif op=='modal_sense':
            self.modal_senses[data['target']]=data;self.cursor=0
        elif op=='modal_unlearn':
            self.modal_senses.pop(data['target'],None);self.cursor=0
        elif op=='question': self.questions[data['id']]=data['text']
        elif op=='progress': self.cursor=data['cursor']
        else: raise Gap('unknown_journal_operation')

    def _revoke(self, removed):
        """Remove direct dependent lessons and the explicitly revoked definition.
        Other reviewed definitions become incomplete and can later be grounded.
        """
        roots=set(removed);removed=set(removed)
        while True:
            dependents={v['id'] for v in [*self.lessons.values(),*self.direct_lessons.values(),*self.property_lessons.values()]
                        if v.get('depends_on') in removed or (set(v.get('schema_dependencies',[])) |
                            set(v.get('expression',{}).get('dependencies',()))) & removed}
            if dependents<=removed:break
            removed.update(dependents)
        self.direct_lessons={k:v for k,v in self.direct_lessons.items() if v['id'] not in removed}
        self.property_lessons={k:v for k,v in self.property_lessons.items() if v['id'] not in removed}
        self.definitions={k:v for k,v in self.definitions.items() if v['id'] not in roots}

    def _rebuild_seed(self):
        """A single fixed point for explicit mappings, acquired frames and aliases.
        No partially resolved definition enters the active seed. Journal replay
        uses the same closure, including after withdrawal or a restart.
        """
        self.seed=self._native_base_seed();self.lessons={}
        for surface,lesson in self.property_lessons.items():self.seed['properties'][surface]=deepcopy(lesson['binding'])
        for k,lesson in self.nominal_lessons.items():
            if 'head' in lesson:self.seed['kinds'][k]=[lesson['head']]
            else:self.seed.setdefault('nominal_modifiers',{})[k]={'role':lesson['role'],'domains':[lesson['domain']]}
        pending=list(self.direct_lessons.values());definitions=list(self.definitions.values());blocked={}
        def add(lesson):
            frame=lesson['frame'];surface=lesson['surface']
            if ('schema' in lesson and not (lesson['schema'].get('derived_expression')
                    and frame in self.seed['frames'])):
                self.seed['frames'][frame]=deepcopy(lesson['schema'])
            if 'expression' in lesson:
                target=lesson.get('phrase_target',surface)
                self.seed.setdefault('predicate_expressions',{})[target]=deepcopy(lesson['expression'])
                if 'phrase_target' in lesson:
                    self.seed['frames'][frame]['forms'].append(target)
                    self.seed.setdefault('imperative_aliases',[]).append(target)
            if 'phrase_target' in lesson:
                self.seed.setdefault('predicate_phrases',{})[surface]=lesson['phrase_target']
                self.lessons[surface]=lesson;return
            if lesson.get('base'):self.seed.setdefault('imperative_aliases',[]).append(surface)
            if lesson.get('role_domains'):self.seed.setdefault('action_role_domains',{})[surface]=deepcopy(lesson['role_domains'])
            forms=self.seed['frames'][frame]['forms']
            if surface not in forms:forms.append(surface)
            if lesson['completed'] and surface not in self.seed['completed_forms']:self.seed['completed_forms'].append(surface)
            for table,value in lesson.get('lexical_parameters',{}).items():
                self.seed[table][surface]=deepcopy(value)
            for key in lesson.get('operator_bindings',()):
                forms=self.seed['complement_operators'][key]['forms']
                if surface not in forms:forms.append(surface)
            if lesson.get('frame_bindings'):
                self.seed.setdefault('surface_alternatives',{})[surface]=list(lesson['frame_bindings'])
            self.lessons[surface]=lesson
        while pending or definitions:
            progress=False;active={v['id'] for v in [*self.lessons.values(),
                *self.property_lessons.values(),*self.nominal_lessons.values()]}
            # The disposable reading compiler may preserve independently
            # validated reviewed bindings while a source shadows their word.
            # Their original dependency IDs remain evidence for frozen
            # reviewed dependents, never for unresolved reviewed declarations.
            active.update(getattr(self,'_reading_reviewed_dependencies',()))
            for lesson in pending[:]:
                deps=(set(lesson.get('schema_dependencies',[])) |
                      set(lesson.get('expression',{}).get('dependencies',())) |
                      ({lesson['depends_on']} if lesson.get('depends_on') else set()))
                if not deps<=active or ('schema' not in lesson and lesson['frame'] not in self.seed['frames']):continue
                existing={f:n for n,s in self.seed['frames'].items() for f in s['forms']}.get(lesson['surface'])
                if existing is not None:continue
                add(lesson);pending.remove(lesson);progress=True
            for declaration in definitions[:]:
                try:entries=definition_entries(self.seed,self.lessons,declaration,property_lessons=self.property_lessons)
                except Gap as exc:blocked[declaration['surface']]=str(exc);continue
                if entries is None:continue
                for lesson in entries:add(lesson)
                definitions.remove(declaration);progress=True
            if not progress:break
        self.pending_definitions={v['surface']:{**v,'reason':blocked.get(v['surface'],'definition_target_ungrounded')} for v in definitions}

    def _append(self,op,data):
        """A stale writer cannot append against a different evidence revision."""
        payload=json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            head=self.db.execute('SELECT coalesce(max(seq),0) FROM episode_log').fetchone()[0]
            if head!=self.seq: raise Gap('stale_session_reopen')
            self.db.execute('INSERT INTO episode_log VALUES(?,?,?)',(head+1,op,payload))
            self.db.commit()
        except BaseException:
            self.db.rollback();raise
        self._apply(op,json.loads(payload));self.seq+=1

    @staticmethod
    def _process(world,record):
        """Atomic reading: only explicit partial fragments retain provisional witnesses."""
        trial=world.fork();trial.step+=1;trial.input_id=record['id'];trial.holes.clear();trial.interpretation_refs.clear()
        if not record['active']:
            world.step=trial.step;world.input_id=trial.input_id;return
        unit=record['text']
        observer=None;trace_failure=None;participants_established=False
        if getattr(trial,'diagnostics',False) and record.get('kind')!='introduce':
            from .decoding_trace import DecodeTrace
            observer=DecodeTrace(world,unit,record['id'],trial.trace_limit,'native' if record.get('kind')=='native' else 'text')
            trial.decoding_observer=observer;trial._decode_selected=set()
        trial.elapsed_seconds=0 if trial.chronological and not trial.events else None
        trial.delay_seconds=None
        try:
            if record.get('kind')=='introduce':
                trial.introduce(record['label'],record['entity_kind'],text=unit,named=False)
                world.__dict__.update(trial.__dict__);return
            if record.get('kind') in {'category_definition','external_category'}:
                subject=decode(record['subject'])
                if record['kind']=='external_category':
                    from .external_learning import category_claims,validate
                    claims=category_claims(trial,unit,subject)
                    matches=[n for positive,n,projected in claims if positive and dict(n.roles)['kind']==Ref(record['parent'],'kind') and projected==record['projected']]
                    if len(matches)!=1 or any(not positive or dict(n.roles)['kind']!=Ref(record['parent'],'kind') for positive,n,_ in claims):raise Gap('external_category_changed')
                    node=matches[0];validate(trial,subject,Ref(record['parent'],'kind'),record['requirements'])
                else:
                    from .clarification import category_definition
                    node=category_definition(trial,unit,subject)
                if dict(node.roles)['kind']!=Ref(record['parent'],'kind'):raise Gap('category_definition_changed')
                parent=record['parent']
                if parent not in trial.seed['kinds'] and not any(ref.name in trial.seed['kinds'] for ref in trial.type_paths(Ref(parent,'kind'))):raise Gap('category_prerequisite_unknown',{'category':parent})
                # Conceptual evidence does not replace the episode's discourse
                # focus, invent a customer instance or run a frame effect.
                fields=('discourse_participants','discourse_focus','discourse_input','discourse_step')
                prior={name:getattr(trial,name) for name in fields}
                if record['kind']=='external_category':trial.interpretation_refs.append('source_only_learning')
                trial.admit(node,unit);trial.__dict__.update(prior)
                world.__dict__.update(trial.__dict__);return
            if record.get('kind')=='external_action_model':
                from .external_learning import retain_action_model
                trial.interpretation_refs.append('source_only_learning')
                retain_action_model(trial,unit,decode(record['meaning']))
                if trial.entities!=world.entities or trial.history!=world.history or trial.events!=world.events:raise Gap('external_action_model_has_situated_effect')
                world.__dict__.update(trial.__dict__);return
            if record.get('kind')=='external_description':
                from .external_learning import description_claim
                node=description_claim(trial,unit,record.get('context',()))
                if node!=decode(record['meaning']):raise Gap('external_description_changed')
                fields=('discourse_participants','discourse_focus','discourse_input','discourse_step','focus')
                prior={name:getattr(trial,name) for name in fields}
                trial.interpretation_refs.append('source_only_learning')
                trial.admit(node,'\n'.join([*record.get('context',()),unit]));trial.__dict__.update(prior)
                if trial.entities!=world.entities or trial.history!=world.history or trial.events!=world.events:raise Gap('external_description_has_situated_effect')
                world.__dict__.update(trial.__dict__);return
            if record.get('kind')=='native_execution':
                from .native_extensions import replay_execution
                replay_execution(trial,record)
                world.__dict__.update(trial.__dict__);return
            if record.get('kind')=='native':
                node=decode(record['meaning'])
                def valid(n):
                    if isinstance(n,Ref):return n.sort!='entity' or n in trial.entities and not trial.entities[n].provisional or n==trial.self_ref
                    if isinstance(n,Atom):return all(valid(v) for _,v in n.roles)
                    if isinstance(n,Form):return all(valid(v) for v in n.args) and valid(n.domain)
                    return True
                if not valid(node):raise Gap('stale_native_identity',{'meaning':record['meaning']})
                from .situations import admit_source_meaning
                admit_source_meaning(trial,node,unit,set(trial.entities),record['occurrence']);world.__dict__.update(trial.__dict__);return
            for field in ('speaker','addressee'):
                name=record[field]
                setattr(trial,field,trial.introduce(name,trial.attribution_kind(name),named=True,attributed=True,text=unit) if name else None)
            participants_established=True
            if record.get('reply_context') is not None:
                from .clarification import apply_reading_reply_context
                apply_reading_reply_context(trial,record['reply_context'])
            prior_entities=set(trial.entities)
            decision=getattr(trial,'source_assumptions',{}).get(record['id'])
            restore=None
            if decision:
                trial.interpretation_refs.append(decision['id'])
                if decision['kind']=='action':
                    surface=decision['unknown_surface'];frame=decision['frame']
                    if frame not in trial.seed['frames']:raise Gap('assumption_frame_unavailable')
                    expression=decision.get('expression')
                    if expression is not None:
                        from .grounding_contracts import describe_contract
                        active=set(trial.learned_forms.values())|set(trial.learned_frames.values())|set(trial.learned_kinds.values())
                        active.update(row['id'] for row in getattr(trial,'property_lessons',{}).values())
                        if not set(expression.get('dependencies',()))<=active:
                            raise Gap('assumption_grounding_dependency_unavailable')
                        describe_contract(trial,expression)
                    restore=(trial.forms.copy(),trial.seed,trial.confirmations.copy())
                    trial.seed=deepcopy(trial.seed)
                    trial.forms[surface]=frame
                    if expression is not None:
                        trial.seed.setdefault('predicate_expressions',{})[surface]=deepcopy(expression)
                    if surface not in trial.seed['frames'][frame]['forms']:trial.seed['frames'][frame]['forms'].append(surface)
                    if decision['completed'] and surface not in trial.seed['completed_forms']:trial.seed['completed_forms'].append(surface)
                else:
                    restore=(trial.forms.copy(),trial.seed,trial.confirmations.copy())
                    trial.confirmations[decision['target']]=decision['bindings']
            # Retain finite reference operands until the complete root exists.
            trial._decode_open_mode=(getattr(trial,'language_adapter','en')=='en')
            trial._decode_open_domains={}
            from .grounding import resolve
            def finish_root(node,occ=False,*,query=False):
                from .reasoning import free_vars
                live=set(trial._decode_open_domains)|set(trial.holes)
                if live.intersection(free_vars(node)):
                    try:node=resolve(trial,node,occurrence=occ,final=True,query=query)
                    except Gap as exc:
                        if exc.detail.get('native_root'):exc.detail['query_root']=query
                        raise
                    if not query:trial.remember_discourse(node)
                return node
            polite=re.match(r'^(?:can|could|would|will)\s+you\s+please\s+(.+?)[?.!]*$',unit,re.I)
            if getattr(trial,'language_adapter','en')=='en' and (unit.lower().startswith('please ') or polite):
                if trial.addressee is None:raise Gap('request_addressee_missing')
                g=Grounder(trial);tokens=g.tokens(polite.group(1) if polite else unit[7:])
                instruction=getattr(g,'instruction',None);node=instruction(tokens,unit) if instruction else None
                from .grounding import resolve
                if node is None:node=Form('request',(resolve(trial,g.pred(trial.addressee,tokens,unit,scoped=True)),))
                node=finish_root(node)
                from .situations import admit_source_meaning
                admit_source_meaning(trial,node,unit,prior_entities)
            elif unit.endswith('?'):
                trial.inquiry_scope=True
                try:node,_=Grounder(trial).decode(unit,query=True)
                finally:trial.__dict__.pop('inquiry_scope',None)
                node=finish_root(node,query=True)
                if unresolved(node):trial.keep_fragment(Form('question',(node,)),unit,prior_entities)
                else:trial.admit(atom('inquiry',owner=trial.speaker or trial.self_ref,content=node),unit)
            else:
                node,occ=Grounder(trial).decode(unit)
                node=finish_root(node,occ)
                from .situations import admit_source_meaning
                admit_source_meaning(trial,node,unit,prior_entities,occ)
            trial.holes.clear();trial.__dict__.pop('_decode_open_mode',None);trial.__dict__.pop('_decode_open_domains',None)
            if restore:trial.forms,trial.seed,trial.confirmations=restore
            world.__dict__.update(trial.__dict__)
        except Gap as e:
            trace_failure=e
            world.step+=1;world.input_id=record['id']
            # The attributed identity is supplied by the source envelope, not
            # inferred by decoding its body. Recreate only this independent
            # evidence at the original step, never a failed branch's witnesses,
            # ownership, claims or effects. Stable introduction IDs are retained.
            if participants_established:
                world.holes.clear();world.interpretation_refs.clear()
                for field in ('speaker','addressee'):
                    name=record[field]
                    setattr(world,field,world.introduce(name,world.attribution_kind(name),named=True,attributed=True,text=unit) if name else None)
            elif record.get('kind') in (None,'text'):
                world.speaker=world.addressee=None
            detail=e.detail
            if str(e)=='ambiguous_reference' and record.get('id') not in getattr(world,'source_assumptions',{}) and record.get('kind') in (None,'text'):
                from .concepts import retain_binding
                detail=retain_binding(world,detail,unit,record,decoded_trial=trial)
                # Commit only discourse over an audited native root, never
                # the discarded speculative entities, claims, or effects.
                if detail.get('retained_trace') and detail.get('native_root') and not detail.get('query_root'):
                    world.remember_discourse(decode(detail['meaning']))
            world.gaps.append({'step':world.step,'input':record['id'],'text':unit,'reason':str(e),'detail':detail})
        except Exception as e:
            trace_failure=e;raise
        finally:
            if observer is not None:
                world.decoding_records={**world.decoding_records,record['id']:observer.finish(world,trace_failure)}
                world.decoding_observer=None;world._decode_selected=set()

    def read(self,text,*,speaker=None,addressee=None,max_units=None):
        from .corrections import correction_turn
        if correction_turn(text):
            return self.correct(text,speaker=speaker,addressee=addressee,max_units=max_units)
        from .reading import split_units
        units=split_units(text)
        if len(self.records)+len(units)>self.MAX_UNITS:raise Gap('step_budget')
        if any(len(u)>4096 for u in units):raise Gap('input_size')
        if units:
            self._append('append',[{'id':f'u{len(self.records)+i+1}r1','revision':1,'active':True,'text':u,'speaker':speaker,'addressee':addressee} for i,u in enumerate(units)])
        return self.resume(max_units)

    def read_transcript(self,turns,*,max_units=None):
        """Read explicitly attributed turns in an ordered local episode.
        Speaker identity is supplied by the caller, never guessed from prose.
        All turns are validated before one journal append.
        """
        from .reading import split_units
        if not self.chronological:raise Gap('transcript_requires_ordered_episode')
        if not isinstance(turns,list) or len(turns)>self.MAX_UNITS:raise Gap('invalid_transcript')
        records=[]
        for turn in turns:
            if not isinstance(turn,dict) or not set(turn)<={'text','speaker','addressee'} or not isinstance(turn.get('text'),str):raise Gap('invalid_transcript_turn')
            if any(turn.get(k) is not None and (not isinstance(turn[k],str) or not 0<len(turn[k])<=256) for k in ('speaker','addressee')):raise Gap('invalid_transcript_participant')
            for unit in split_units(turn['text']):
                if len(unit)>4096:raise Gap('input_size')
                records.append({'id':f'u{len(self.records)+len(records)+1}r1','revision':1,'active':True,'text':unit,'speaker':turn.get('speaker'),'addressee':turn.get('addressee')})
        if len(self.records)+len(records)>self.MAX_UNITS:raise Gap('step_budget')
        if records:self._append('append',records)
        return self.resume(max_units)

    def _native_record(self,kind,text,**fields):
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if len(self.records)>=self.MAX_UNITS:raise Gap('step_budget')
        index=len(self.records)+1
        row={'id':f'u{index}r1','revision':1,'active':True,'text':text,'speaker':None,'addressee':None,'kind':kind,**fields}
        self._append('append',[row]);self.resume()
        return row['id']

    def introduce(self,label,kind='entity'):
        if not all(isinstance(s,str) and 0<len(s)<=256 for s in (label,kind)):raise Gap('invalid_introduction')
        key=self._native_record('introduce','native introduction: '+label,label=label,entity_kind=kind)
        matches=[r for r,e in self.w.entities.items() if self.w.traces[e.introduction].input_id==key]
        if len(matches)!=1:raise Gap('introduction_unresolved')
        return matches[0]

    def observe(self,meaning,*,occurrence=False,text='native observation'):
        if not isinstance(meaning,(Atom,Form)) or not isinstance(text,str) or len(text)>4096:raise Gap('invalid_native_input')
        self._native_record('native',text,meaning=encode(meaning),occurrence=bool(occurrence))
        return self.resume(0)

    def execute_native(self,meaning,*,bindings=None,text='Explicit native model transition'):
        """Apply a validated native transition through the replayable journal."""
        from .native_extensions import execute_native
        return execute_native(self,meaning,bindings=bindings,text=text)

    def _current(self):
        return self.seq==self.db.execute('SELECT coalesce(max(seq),0) FROM episode_log').fetchone()[0]

    def _reconstruct(self,end):
        world=self._blank()
        for record in self.records[:end]:self._process(world,record)
        return world

    def resume(self,max_units=None):
        """Advance at most max_units readings; never certify unfinished replay."""
        if not self._current():raise Gap('stale_session_reopen')
        limit=self.MAX_UNITS if max_units is None else max_units
        if type(limit) is not int or not 0<=limit<=self.MAX_UNITS:raise Gap('invalid_replay_budget')
        end=min(len(self.records),self.cursor+limit)
        if end>self.cursor:
            trial=self.w.fork()
            for record in self.records[self.cursor:end]: self._process(trial,record)
            self._append('progress',{'cursor':end});self.w=trial
        return {'gaps':deepcopy(self.w.gaps),'entities':len(self.w.entities),'events':len(self.w.events),
                'cursor':self.cursor,'remaining':len(self.records)-self.cursor,'pending':self.cursor<len(self.records)}

    def replace(self,step,text,*,max_units=None,addressee=None):
        return self._replace_source(step,text,max_units=max_units,addressee=addressee)

    def _replace_source(self,step,text,*,max_units=None,addressee=None,correction=None):
        from .reading import split_units
        if type(step) is not int or not 1<=step<=len(self.records):raise Gap('unknown_input')
        if addressee is not None and (not isinstance(addressee,str) or not addressee.strip() or len(addressee)>256 or any(ord(c)<32 or ord(c)==127 for c in addressee)):raise Gap('invalid_addressee')
        if text is not None and (not isinstance(text,str) or not text.strip() or len(text)>4096 or len(split_units(text))!=1):raise Gap('replacement_requires_one_unit')
        row=deepcopy(self.records[step-1]);row['revision']+=1
        row.pop('correction',None)
        if correction is not None:row['correction']=deepcopy(correction)
        if addressee is not None:row['addressee']=addressee.strip()
        row.update(id=f'u{step}r{row["revision"]}',active=text is not None,text=row['text'] if text is None else text.strip())
        if text is not None:
            for key in ('label','entity_kind','meaning','occurrence','subject','parent','external_source','projected','learning_question','requirements','context','execution'):row.pop(key,None)
            row['kind']='text'
        self._append('replace',{'index':step-1,'record':row});self.w=self._blank()
        return self.resume(max_units)

    def withdraw(self,step,*,max_units=None):return self.replace(step,None,max_units=max_units)

    def correct(self,text,*,step=None,source_scope=None,document_id=None,unit_index=None,
                max_units=None,unit_budget=128,speaker=None,addressee=None):
        """Revise one explicit/uniquely identified source through native replay.

        Leading 'No,' in read() invokes this intent boundary. Other correction
        forms can call it explicitly. Ambiguous or unsupported targets return
        clarification without journal writes. unit_index is one-based.
        """
        from .corrections import correct
        return correct(self,text,step=step,source_scope=source_scope,document_id=document_id,
                       unit_index=unit_index,max_units=max_units,unit_budget=unit_budget,
                       speaker=speaker,addressee=addressee)

    def _learning_evidence(self,answer):
        """Expose the active reviewed lessons behind an answer, including
        dependencies of learned native frames and recursive definitions.
        """
        active={v['id']:v for v in [*self.lessons.values(),*self.nominal_lessons.values(),*self.property_lessons.values(),*self.modal_senses.values(),*self.assumptions.values(),*self.native_words.values()]};out={}
        queue=[x for t in answer.get('trace',{}).values() for x in t['interpretation'] if x in active]
        queue.extend(x for x in answer.get('query_learning',[]) if x in active)
        while queue:
            key=queue.pop()
            if key in out:continue
            lesson=active[key];out[key]=deepcopy(lesson)
            queue.extend(x for x in [lesson.get('depends_on'),*lesson.get('schema_dependencies',[])] if x in active)
        query=decode(answer.get('query'));body=query.args[0] if isinstance(query,Form) and query.op=='not' else query
        from .reasoning import quantified_query
        if answer.get('status')=='unknown' and quantified_query(query):
            answer['query_limits']=['quantifier_closure_unavailable']
        if isinstance(body,Atom) and body.predicate in {'state','in','owner'}:
            roles=dict(body.roles);subject=roles.get('subject')
            slot=roles.get('dimension') if body.predicate=='state' else 'location' if body.predicate=='in' else 'owner'
            at=answer.get('at',self.w.step)
            for decision in self.assumptions.values():
                if decision['status']!='tentative' or not decision.get('occurrence_candidate') or decision['step']>at:continue
                participants=dict(decode(decision['candidate_meaning']).roles).values()
                if subject not in participants:continue
                # Choosing one possible action does not certify that its
                # alternatives left all other participant states unchanged.
                values=self.w.values(subject,slot,at)
                if not values or any(self.w.traces[tr].step<=decision['step'] for _,tr in values):out[decision['id']]=deepcopy(decision)
        if out:answer['learning_evidence']=out
        if any(r.get('external_source') for r in self.records):
            inputs={t['input'] for t in answer.get('trace',{}).values()}
            sources={r['id']:{**r['external_source'],'projected':r['projected'],'text':r['text']} for r in self.records if r['active'] and r['id'] in inputs and r.get('external_source')}
            if sources:answer['external_evidence']=sources
        provisional=[v for v in out.values() if v.get('status')=='tentative']
        if provisional:
            answer['tentative']=True;answer['model_complete']=answer.get('complete',False);answer['complete']=False
            answer['assumptions']=[v['id'] for v in provisional]
        return answer

    def _answer(self,world,text,at,*,active=False):
        trial=world.fork();trial.input_id='query:'+digest([text,at]);trial.holes.clear();trial.interpretation_refs.clear();trial.confirmations={}
        # A current reviewed value-operator binding may decode a pure query in
        # any reading collection; it supplies no source assertions or entities.
        trial.native_words={**{s:v for s,v in getattr(trial,'native_words',{}).items()
                              if v['piece']['type']!='computation'},
            **{s:v for s,v in self.native_words.items() if v['piece']['type']=='computation'}}
        query_native_words=dict(trial.native_words)
        def selectable(candidate):
            # Reading queries compute from the same revisable native premises
            # as ask_meaning. Source authentication is an admission boundary,
            # not permission to select a supported role, function or capability.
            # The caller retains the selected scope and preferred/unverified
            # answer status. Live-world question selection remains certified.
            statuses={'supported','conflict'} if active else {'supported'}
            return candidate['status'] in statuses and bool(candidate.get(
                'premise_derivation_valid' if active else 'proof_verified'))
        try:
            # Source-relative discourse scope is a query envelope, not a
            # participant or locative in the described world. Only the
            # explicit active collection licenses that reading. A successful
            # literal decode remains authoritative, including a literal gap
            # in its answer; do not broaden valid queries after proof fails.
            context=None
            def decode_query(grounder, owner, source_text, method='decode'):
                # The live question path marks an inquiry while its operands
                # are decoded. A reading query is the same inquiry: a scoped
                # possession may become an owned description, never a witness.
                if getattr(owner,'language_adapter','en')=='en':
                    owner._decode_open_mode=True
                    owner._decode_open_domains={}
                    owner.lexical_interpretations=[]
                if not active: return getattr(grounder,method)(source_text,True)
                missing=object()
                prior=owner.__dict__.get('inquiry_scope',missing)
                owner.inquiry_scope=True
                try: return getattr(grounder,method)(source_text,True)
                finally:
                    # An outer inquiry scope is restored, not discarded.
                    if prior is missing: owner.__dict__.pop('inquiry_scope',None)
                    else: owner.inquiry_scope=prior
            try:n,_=decode_query(Grounder(trial),trial,text)
            except Gap as original:
                if not active or getattr(trial,'language_adapter','en')!='en':raise
                from .language import source_query_context
                context=source_query_context(Grounder(trial),text,original)
                if context is None:raise
                # No speculative mutation from the failed literal parse may
                # supply identities or grounding to the context interpretation.
                previous=trial
                trial=world.fork();trial.input_id=previous.input_id
                trial.holes.clear();trial.interpretation_refs.clear();trial.confirmations={}
                trial.native_words=query_native_words
                words=Grounder(trial).tokens(text)
                n,_=decode_query(Grounder(trial),trial,words[:context['body_tokens']],'decode_words')
            # The active reader can already select an owned symbolic action
            # question. Its revisable native query need not become a lexical
            # definition before computation; the caller keeps answer status
            # preferred. The live-world answer boundary remains unchanged.
            from .reference_queries import constrain,attach
            n,reference=constrain(world,n,{**getattr(trial,'_decode_open_domains',{}),**trial.holes})
            if unresolved(n) and not active:raise Gap('query_action_unresolved',{'meaning':encode(n)})
            answer=world.ask(n)
            if active and answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import owned_nominal_answer
                selected=owned_nominal_answer(world,n)
                if selected is not None:answer=selected
            if active and answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import owned_inflection_answer
                selected=owned_inflection_answer(world,n)
                if selected is not None:answer=selected
            if active and answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import owned_count_answer
                selected=owned_count_answer(world,n,answer)
                if selected is not None:answer=selected
            if active and answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import owned_native_role_answer
                selected=owned_native_role_answer(world,n)
                if selected is not None:answer=selected
            if active and answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import owned_existential_role_answer
                selected=owned_existential_role_answer(world,n)
                if selected is not None:answer=selected
            from .situations import fixed_role_query
            role_query=fixed_role_query(world,n)
            if role_query is not None and answer['status'] not in {'conflict','denied'} and 'cognition' not in answer:
                selected=world.ask(role_query)
                if selectable(selected):
                    answer=selected
                    answer['query_interpretation']={'kind':'scoped_fixed_role_selection','literal_query':encode(n),'selected_query':answer['query'],
                        'selection':'source_backed_fixed_roles_without_witnesses'}
            if answer['status']=='unknown' and 'cognition' not in answer:
                from .situations import facet_role_answer
                selected=facet_role_answer(world,n,active=active)
                if selected is not None:answer=selected
            # A present question about a kind can ask its stated function.
            # Select this sense only from support for the exact action and
            # operands. Keep the function scope in the answered
            # meaning; neither an instance action nor an effect is asserted.
            functional_content=n
            if isinstance(n,Atom) and n.predicate=='situation':
                roles=dict(n.roles)
                functional_content=(roles.get('content') if set(roles)=={'content','id','mode'}
                    and isinstance(roles['id'],Var) and isinstance(roles['mode'],Var)
                    and roles['mode'].sort=='text' else None)
            if answer['status']=='unknown' and 'cognition' not in answer and not world.chronological and isinstance(functional_content,Atom) and functional_content.predicate in world.seed['frames']:
                owner=dict(functional_content.roles).get('subject')
                if isinstance(owner,Ref) and owner.sort=='kind':
                    functional=world.ask(atom('function',subject=owner,content=functional_content))
                    if selectable(functional):
                        answer=functional
                        answer['query_interpretation']={'kind':'generic_function',
                            'literal_query':encode(n),'selected_query':answer['query'],
                            'selection':'exact_supported_function'}
            if answer['status']=='unknown' and 'cognition' not in answer and isinstance(n,Atom) and n.predicate=='function':
                # A question about use can request a stated affordance. Keep
                # the capability wrapper in the actual answered proposition.
                affordance=world.ask(Form('capable',(n,)))
                if selectable(affordance):
                    answer=affordance
                    answer['query_interpretation']={'kind':'functional_affordance',
                        'literal_query':encode(n),'selected_query':answer['query'],
                        'selection':'exact_supported_capable_function'}
            property_ids={v['id'] for v in [*self.property_lessons.values(),*self.native_words.values()]}
            property_ids.update(getattr(world,'reading_reviewed_knowledge',{}))
            property_ids.update(getattr(world,'reading_definitions',{}))
            owned_roles=[marker[len('query_owned_role:'):] for marker in trial.interpretation_refs
                         if isinstance(marker,str) and marker.startswith('query_owned_role:')]
            if active and owned_roles and 'query_interpretation' not in answer:
                from .situations import context_owner_root
                owners=[]
                for projection in answer.get('projection',{}).values():
                    owner=projection.get('ownership',{});source=owner.get('source')
                    record=world.active_roots.get(source)
                    if record is None:continue
                    receipt={'source':source,'address':owner.get('address',()),
                             'source_owner':encode(context_owner_root(record))}
                    if owner.get('context_guard') is not None:receipt['context_guard']=owner['context_guard']
                    if receipt not in owners:owners.append(receipt)
                voice=[marker[len('query_owned_voice:'):] for marker in trial.interpretation_refs
                       if isinstance(marker,str) and marker.startswith('query_owned_voice:')]
                answer['query_interpretation']={'kind':'owned_open_role_selection','role':owned_roles[-1],
                    'selected_query':answer.get('query'),'selection':voice[-1] if voice else 'explicit_passive_role_in_retained_context',
                    'owners':owners}
            query_lessons=sorted(property_ids.intersection(trial.interpretation_refs))
            if query_lessons:answer['query_learning']=sorted(set(answer.get('query_learning',()))|set(query_lessons))
            aliases=[x[12:] for x in trial.interpretation_refs if x.startswith('designation:') and x[12:] in world.traces]
            if aliases:
                answer['query_designations']=sorted(set(aliases));answer.setdefault('trace',{}).update(world.explain_trace(aliases))
                if world.gaps:answer['complete']=False
            if context is not None:answer['query_context']=context
            answer=attach(answer,reference)
            # A query pronoun may depend on unresolved discourse, even when
            # its currently selected native state has sufficient evidence.
            if answer.get('coverage',{}).get('irrelevant') and any(w.lower() in {'he','she','it','they','him','her','them'} for w in Grounder(trial).tokens(text)):
                answer['complete']=False;answer['coverage']['query_reference_unresolved']=True
        except Gap as e:answer={'status':'unknown','complete':False,'query_gap':str(e),'detail':e.detail,'gaps':deepcopy(world.gaps)}
        from .lexical_reconciliation import interpretations
        lexical=interpretations(trial)
        if lexical:
            receipt=answer.setdefault('lexical_interpretation',{
                'kind':'graded_lexical_reconciliation','query':[],'source':[],
                'selected_query':answer.get('query')})
            receipt['query']=list(receipt.get('query',()))
            receipt['query'].extend(deepcopy(row) for row in lexical if row not in receipt['query'])
            guessed=any(row.get('approximate',row.get('basis') not in {'surface','registered_inflection','regular_inflection'}) for row in lexical)
            receipt['conditional_on_interpretation']=bool(receipt.get('conditional_on_interpretation') or guessed)
            if guessed:
                answer['complete']=False
                answer['native_complete']=False
                answer['proof_verified']=False
                answer['interpretation_dependent']=True
                if 'cognition' in answer:
                    cognition=answer['cognition']
                    if cognition.get('state') in {'known','competent','sensed'}:
                        cognition['state']='partial'
                    cognition['search_complete']=False
                    cognition['decisive']=False
        return {**self._learning_evidence(answer),'revision':self.seq,'question':text}

    def _reading_answer(self,query,source_scope,*,text=False,unit_budget=128,envelope=None):
        from .prose_memory import query_view
        reader,work=query_view(self,source_scope,unit_budget=unit_budget)
        return self._reading_snapshot_answer(query,source_scope,reader,work,text=text,envelope=envelope)

    def _reading_snapshot_answer(self,query,source_scope,reader,work,*,text=False,envelope=None):
        """Answer against one already reconstructed prefix, without advancing it."""
        if text:
            world=reader._active_cache['world']
            if envelope is not None:
                if self.support_scopes[source_scope].get('mode')!='conversational_reading':
                    raise Gap('reading_query_participant_requires_chat')
                world=world.fork()
                for field,name in envelope.items():
                    if name is not None and (not isinstance(name,str) or not name.strip() or len(name)>256
                            or any(ord(c)<32 or ord(c)==127 for c in name)):
                        raise Gap('invalid_transcript_participant')
                    matches=[entity.ref for entity in world.entities.values()
                             if entity.label==name.casefold() and entity.display is not None and not entity.provisional
                             and world.reference_visible(entity.ref)] if name is not None else []
                    if name is not None and len(matches)!=1:raise Gap('chat_query_participant_not_retained')
                    if matches and world.compatibility(matches[0],world.attribution_kind(name)) is False:raise Gap('attribution_kind_mismatch:'+name)
                    setattr(world,field,matches[0] if matches else None)
            raw=self._answer(world,query,None,active=True)
            answer=reader._preferred_answer(decode(raw.get('query')),raw)
            # A supported binding may name a source-owned entity that lives in
            # this reading world, not in the live world consulted by render().
            # Carry only the labels actually used, never the whole world.
            by_name={ref.name:(entity.display or entity.label)
                     for ref,entity in world.entities.items()}
            used=_reference_names([answer.get('bindings'),answer.get('cognition')])
            labels={name:by_name[name] for name in used if name in by_name}
            if labels:answer['render_labels']=labels
            # A wh-location question can concern containment, topology or
            # signed spatial order. Try those existing native queries only
            # when the literal containment answer is unknown, and retain a
            # unique supported answer. No disjunctive proof is invented.
            if answer.get('native_status',answer.get('status'))=='unknown':
                literal=decode(answer.get('query'))
                roles=dict(literal.roles) if isinstance(literal,Atom) else {}
                place=roles.get('object')
                if (isinstance(literal,Atom) and literal.predicate=='in'
                        and isinstance(place,Var) and place.name=='place'):
                    alternatives=(
                        atom('spatial_topology',subject=roles['subject'],reference=place,
                             relation=Var('@relation','topology')),
                        atom('spatial_order',subject=roles['subject'],reference=place,
                             direction=Var('@direction','direction')))
                    supported=[]
                    for alternative in alternatives:
                        candidate=reader._preferred_answer(alternative,world.ask(alternative))
                        if (candidate.get('native_status',candidate.get('status'))=='supported'
                                and candidate.get('bindings')):
                            supported.append((alternative,candidate))
                    if len(supported)==1:
                        alternative,answer=supported[0]
                        answer['question']=raw.get('question',text)
                        by_name={ref.name:(entity.display or entity.label)
                                 for ref,entity in world.entities.items()}
                        used=_reference_names(answer.get('bindings'))
                        labels={name:by_name[name] for name in used if name in by_name}
                        if labels:answer['render_labels']=labels
            for key in ('question','query_interpretation','query_learning','query_designations',
                        'query_gap','detail','gaps','learning_evidence','tentative','assumptions','computation','query_context',
                        'cognition','inspection_verified','observation_stages','reference_issues','epistemic_report',
                        'reference_resolution','reference_ambiguous','lexical_interpretation','interpretation_dependent'):
                if key in raw:answer[key]=raw[key]
            if 'query_context' in answer:answer['query_context']={**answer['query_context'],'source_scope':source_scope}
            if (raw['status']=='unknown' and raw.get('query_gap')
                    and not work.get('pending_units') and not work.get('lexical_replay_pending')
                    and work.get('source_reconstruction_complete',True)):
                forecast=reader.query_forecast_text(query,world=world)
                if forecast is not None:answer['event_forecast']=forecast
        else:answer={**reader.query_active(query),'native_query':encode(query)}
        if work.get('pending_units'):
            # A derivation from the reconstructed prefix remains useful, but
            # unseen source units may add opposing evidence or interpretations.
            answer['native_complete']=False;answer['dependency_check_complete']=False
            answer['coverage']={**answer.get('coverage',{}),'pending_source_units':work['pending_units']}
        return {**answer,'revision':self.seq,'source_scope':source_scope,
                'source_mode':self.support_scopes[source_scope].get('mode'),
                **({'query_envelope':dict(envelope)} if envelope is not None else {}),
                'source_units':len(reader._reading_sources),
                'view':'active_reading_collection','reading_work':work,
                'committed':False,'certifies_truth':False,'authorizes_action':False}

    def ask(self,text,*,at=None,retain=False,source_scope=None,unit_budget=128,speaker=None,addressee=None):
        """Ask the live world, or an explicitly selected reading collection.

        Collection answers are current, revisable working interpretations.
        Historical steps and retained live-world questions have no implicit
        mapping into a collection and must not silently query another world.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if source_scope is not None:
            if at is not None:raise Gap('reading_historical_query_unsupported')
            if retain:raise Gap('reading_question_retention_unsupported')
            envelope={'speaker':speaker,'addressee':addressee} if speaker is not None or addressee is not None else None
            return self._reading_answer(text,source_scope,text=True,unit_budget=unit_budget,envelope=envelope)
        if speaker is not None or addressee is not None:raise Gap('query_participant_requires_chat_scope')
        if retain:
            key=digest(text)[:24]
            if key not in self.questions:self._append('question',{'id':key,'text':text})
        if self.cursor<len(self.records):return {'status':'unknown','complete':False,'reason':'replay_pending','remaining':len(self.records)-self.cursor,'revision':self.seq}
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        # Use the actual historical discourse prefix, never later focus/mentions.
        world=self.w if at is None or at==self.w.step else self._reconstruct(at)
        return self._answer(world,text,at)

    def ask_meaning(self,meaning,*,at=None,source_scope=None,unit_budget=128):
        """Native query with explicit optional reading-collection selection."""
        if not self._current():raise Gap('stale_session_reopen')
        if source_scope is not None:
            if at is not None:raise Gap('reading_historical_query_unsupported')
            return self._reading_answer(meaning,source_scope,unit_budget=unit_budget)
        if self.cursor<len(self.records):return {'status':'unknown','complete':False,'reason':'replay_pending','revision':self.seq}
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        world=self.w if at is None or at==self.w.step else self._reconstruct(at)
        return {**self._learning_evidence(world.ask(meaning)),'revision':self.seq,'native_query':encode(meaning)}

    def cognitive(self,meaning,*,evidence=None,source_scope=None,speaker=None,
                  addressee=None,document_id=None,unit_budget=128):
        """Execute an explicit native inspection or acquisition intention."""
        from .cognitive_actions import operate
        return operate(self,meaning,evidence=evidence,source_scope=source_scope,
                       speaker=speaker,addressee=addressee,document_id=document_id,
                       unit_budget=unit_budget)

    def cognitive_text(self,text,*,source_scope,speaker=None,addressee=None,unit_budget=128):
        """Host-dispatched positive learning requests; ordinary text returns None."""
        from .cognitive_actions import request_text
        return request_text(self,text,source_scope=source_scope,speaker=speaker,
                            addressee=addressee,unit_budget=unit_budget)

    def learning_goals(self,*,source_scope=None,unit_budget=128):
        from .cognitive_actions import goals
        return goals(self,source_scope=source_scope,unit_budget=unit_budget)

    def knowledge_change(self,target,*,before_revision,after_revision=None,source_scope=None,unit_budget=128):
        """Inspect a native knowledge change from two exact retained revisions."""
        from .knowledge_changes import inspect_change
        return inspect_change(self,target,before_revision=before_revision,after_revision=after_revision,
                              source_scope=source_scope,unit_budget=unit_budget)

    def verify_knowledge_change(self,receipt):
        from .knowledge_changes import verify_change
        return verify_change(self,receipt)

    def compare_knowledge(self,before,after,*,unit_budget=128):
        """Compare the same native inquiry at two recorded interpretation states."""
        from .knowledge_changes import compare_observations
        return compare_observations(self,before,after,unit_budget=unit_budget)

    def cancel_learning_goal(self,goal_id):
        if not self._current():raise Gap('stale_session_reopen')
        if goal_id not in self.cognitive_goals:raise Gap('unknown_cognitive_goal')
        self._append('cancel_cognitive_goal',{'id':goal_id})
        return {'cancelled':goal_id,'revision':self.seq}

    def retained_answers(self):return {key:self.ask(text) for key,text in self.questions.items()}

    def hypotheses(self,goal=None,*,limit=5):
        """Rank bounded native interpretations; weights are not calibrated truth."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if type(limit) is not int or not 1<=limit<=16:raise Gap('hypothesis_budget')
        from .hypotheses import candidate_hypotheses
        irrelevant=set()
        if goal is not None:
            answer=self.ask(goal)
            if answer.get('complete'):return []
            from .grounding import deferred_gap_keys
            irrelevant=deferred_gap_keys(answer)
        from .grounding import gap_key
        groups=[]
        for gap in self.w.gaps:
            if gap_key(gap) in irrelevant:continue
            rows=candidate_hypotheses(self.w,gap,limit)
            if rows:groups.append(rows)
        # Scores are comparable only inside one source's alternative set.
        return [{**row,'revision':self.seq} for group in groups for row in group][:limit]

    def assume(self,hypothesis,*,max_units=None):
        """Try an exact current candidate in the local model, retaining doubt."""
        if not isinstance(hypothesis,dict) or hypothesis.get('revision')!=self.seq:raise Gap('stale_hypothesis')
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        from .hypotheses import candidate_hypotheses
        candidates=[{**row,'revision':self.seq} for gap in self.w.gaps if gap['input']==hypothesis.get('input') for row in candidate_hypotheses(self.w,gap,16)]
        def choice(row):return {k:v for k,v in row.items() if k not in {'retained_mass','omitted_mass'}}
        current=next((row for row in candidates if digest(choice(row))==digest(choice(hypothesis))),None)
        if current is None:raise Gap('stale_hypothesis')
        if len(self.assumptions)>=64:raise Gap('assumption_budget')
        row={k:deepcopy(v) for k,v in current.items() if k!='revision'}
        fragment=next(decode(gap['detail'].get('meaning')) for gap in self.w.gaps if gap['input']==row['input'] and gap['detail'].get('target')==row['target'])
        row['occurrence_candidate']=bool(self.chronological and row['kind']=='action' and row['completed'] and isinstance(fragment,Atom) and fragment.predicate=='unresolved_action')
        row.update(id=f'assumption:{self.seq+1}:{row["input"]}',status='tentative',hypothesis_id=hypothesis['id'])
        self._append('assume',row);self.w=self._blank();result=self.resume(max_units)
        return {'accepted':True,'assumption_id':row['id'],**result,'answers':self.retained_answers()}

    def review_assumption(self,assumption_id,*,accept=True,known=None,bindings=None,learn=False,max_units=None):
        """Confirm, correct or withdraw a source-local guess, then replay.
        learn=True additionally records the reviewed action mapping for reuse.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        matches=[v for v in self.assumptions.values() if v['id']==assumption_id]
        if len(matches)!=1:raise Gap('unknown_assumption')
        if type(accept) is not bool or type(learn) is not bool:raise Gap('invalid_assumption_review')
        row=deepcopy(matches[0]);previous_lesson=row.pop('lesson',None);row.pop('revoke_lesson',None)
        row.update(status='confirmed',active=accept)
        if not accept:
            if known is not None or bindings is not None or learn:raise Gap('invalid_assumption_review')
            if previous_lesson:row['revoke_lesson']=previous_lesson['id']
        elif row['kind']=='action':
            if bindings is not None:raise Gap('invalid_assumption_review')
            if known is not None:
                if not isinstance(known,str) or known not in self.w.forms:raise Gap('unknown_action_definition')
                frame=self.w.forms[known]
                original=decode(row['candidate_meaning'])
                roles=(decode(row['expression_arguments']) if row.get('expression_arguments') is not None
                       else dict(original.roles) if isinstance(original,Atom) else None)
                if roles is None:raise Gap('incompatible_assumption_correction')
                from .grounding import constraints
                from .transitions import role_shape
                from .grounding_contracts import expression_contract,instantiate_contract
                expression=expression_contract(self.seed,known)
                if expression is not None:
                    if set(roles)!=set(expression['parameters']):
                        raise Gap('incompatible_assumption_grounding_roles')
                    try:meaning=instantiate_contract(self.w,expression,roles)
                    except Gap as exc:raise Gap('incompatible_assumption_grounding:'+str(exc)) from exc
                    expression=deepcopy(expression)
                    dependency=self.w.learned_forms.get(known)
                    expression['dependencies']=sorted(set(expression['dependencies'])|({dependency} if dependency else set()))
                    row['expression']=expression;row['expression_arguments']=encode(roles)
                else:
                    meaning=atom(frame,**roles)
                    if not role_shape(self.seed['frames'][frame],roles) or not constraints(self.w,meaning):raise Gap('incompatible_assumption_correction')
                    row.pop('expression',None);row.pop('expression_arguments',None)
                row.update(frame=frame,surface=known,completed=known in self.seed['completed_forms'],candidate_meaning=encode(meaning))
            if learn:
                surface=row['unknown_surface']
                old=self.direct_lessons.get(surface)
                owned=previous_lesson and old and old['id']==previous_lesson['id']
                if surface in self.w.forms and self.w.forms[surface]!=row['frame'] and not owned:raise Gap('conflicting_lesson')
                if owned:row['revoke_lesson']=old['id']
                row['lesson']={'surface':surface,'frame':row['frame'],'completed':row['completed'],
                               'id':f'lesson:{self.seq+1}:{surface}','evidence':{'review':assumption_id,'known':row['surface']},'depends_on':None}
                if row.get('expression') is not None:
                    row['lesson'].update(expression=deepcopy(row['expression']),
                        schema_dependencies=list(row['expression']['dependencies']))
            elif previous_lesson:row['lesson']=previous_lesson
        else:
            if known is not None or learn:raise Gap('invalid_assumption_review')
            if bindings is not None:
                # Reconstruct the original prefix without this provisional
                # choice; use its native binding alternatives as the license.
                trial=self._blank();trial.source_assumptions.pop(row['input'],None)
                for record in self.records[:row['step']]:self._process(trial,record)
                options=[a for g in trial.gaps if g['input']==row['input'] for a in g['detail'].get('alternatives',[])]
                match=next((a for a in options if a['bindings']==bindings),None)
                if match is None:raise Gap('unlicensed_binding')
                row.update(bindings=deepcopy(bindings),candidate_meaning=match['meaning'])
        self._append('review_assumption',row);self.w=self._blank();result=self.resume(max_units)
        return {'accepted':accept,'assumption_id':row['id'],**result,'answers':self.retained_answers()}

    def clarifications(self,goal=None,*,limit=8,source_scope=None,unit_budget=128):
        """Deduplicated, answerable open prerequisites with source evidence.
        Unsupported syntax requests a rephrase, never a made-up word meaning.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if type(limit) is not int or not 0<=limit<=self.MAX_UNITS:raise Gap('invalid_question_budget')
        if source_scope is not None:
            from .reading_questions import questions
            return questions(self,source_scope,goal,limit=limit,unit_budget=unit_budget)
        from .clarification import questions
        return questions(self,goal)[:limit]

    def decoding_trace(self, input_id=None):
        """Read-only execution diagnostics; these records are never proof roots."""
        rows=getattr(self.w,'decoding_records',{})
        if input_id is not None:return deepcopy(rows.get(input_id))
        return {'revision':self.seq,'sources':deepcopy(list(rows.values()))}

    def grounding_report(self, *, include_prefix=False, source_scope=None,
                         probes=(),threshold=0.5,central_policy='either',
                         unit_budget=128,max_queries=128):
        """Inspect source-relative coverage, central anchors and native use.

        A named collection uses the same current preferred view as ask().
        Its raw source inventory retains unread or unparsed obligations.
        This diagnostic is independent of the query-specific proof verdict.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if source_scope is not None:
            if include_prefix:raise Gap('reading_prefix_grounding_unsupported')
            from .prose_memory import query_view
            reader,work=query_view(self,source_scope,unit_budget=unit_budget)
            semantic=reader.grounding_report(probes=probes,threshold=threshold,
                                             central_policy=central_policy,max_queries=max_queries)
            return {'revision':self.seq,'source_scope':source_scope,
                    'view':'active_reading_collection','pending':not work['completed'],
                    'semantic':semantic,'reading_work':work}
        from .inspection import report
        return report(self,include_prefix=include_prefix,probes=probes,
                      threshold=threshold,central_policy=central_policy,max_queries=max_queries)

    def association_mentions(self,owner):
        """Recall unresolved list members from the journal, not factual truth."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        from .situations import positive_open_attachments
        from .relational import active_gaps
        if owner not in self.w.entities or self.w.entities[owner].provisional:raise Gap('unknown_owner')
        rows=[]
        for gap in active_gaps(self.w):
            if gap['reason']!='unresolved_fragment:association_member':continue
            detail=gap['detail'];node=decode(detail.get('attachment'))
            if node not in tuple(positive_open_attachments(decode(detail.get('meaning')))):continue
            roles=dict(node.roles)
            if roles.get('subject')!=owner or roles.get('relation')!='has':continue
            row={'surface':roles['surface'],'owner':encode(owner),'relation':'has','status':'source_mention_only','input':gap['input'],'step':gap['step'],'text':gap['text']}
            if 'start' in roles and 'end' in roles:
                start,end=int(roles['start'].value),int(roles['end'].value)
                if gap['text'][start:end]==roles['surface']:row['source_span']={'start':start,'end':end}
            rows.append(row)
        return rows

    def assess_turn(self, *, from_step=None, question_budget=2):
        """Report detected semantic blockers for the latest source unit or turn.

        A clean interpretation is not evidence of truth, successful resolution,
        or permission to act. Earlier unresolved inputs remain independently open.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if type(question_budget) is not int or not 0<=question_budget<=self.MAX_UNITS:raise Gap('invalid_question_budget')
        if from_step is not None and (type(from_step) is not int or not 1<=from_step<=len(self.records)):raise Gap('unknown_input')
        from .inspection import assess_turn
        return assess_turn(self,from_step,question_budget)

    def read_prose(self,documents=(),*,source_scope=None,unit_budget=128):
        """Read ordinary documents without target questions or lexical lessons.

        Return a fresh preferred reader using independently owned conceptual
        evidence. Named collections retain raw documents in the existing journal.
        Neither this operation nor its queries admit authenticated knowledge.
        """
        from .prose_memory import read_prose
        return read_prose(self,documents,source_scope=source_scope,unit_budget=unit_budget)

    def read_chat(self,turns=(),*,source_scope,unit_budget=128,participants=None,self_name=None):
        """Learn from durable, attributed turns in one revisable conversation.

        Each turn contains text and optional id, speaker and addressee fields.
        The same native partial reader, questions and source revision apply.
        """
        from .prose_memory import read_chat
        return read_chat(self,turns,source_scope=source_scope,unit_budget=unit_budget,
                         participants=participants,self_name=self_name)

    def revise_chat(self,source_scope,turn_id,text=None,*,unit_budget=128):
        """Revise or withdraw one turn while retaining its original envelope."""
        from .prose_memory import _scope,revise_prose
        _scope(self,source_scope,existing=True,mode='conversational_reading')
        return revise_prose(self,source_scope,turn_id,text,unit_budget=unit_budget)

    def revise_prose(self,source_scope,document_id,text=None,*,unit_budget=128):
        """Revise/withdraw source evidence and rebuild its dependent suffix.

        Existing reader snapshots stay isolated. New readers use the revised
        source collection; no cached interpretation is an authoritative fact.
        """
        from .prose_memory import revise_prose
        return revise_prose(self,source_scope,document_id,text,unit_budget=unit_budget)

    def acquire_from(self,documents,*,max_rounds=8,max_candidates=64):
        """Seek grounded conceptual evidence in a bounded, approved text corpus."""
        from .external_learning import acquire
        return acquire(self,documents,max_rounds=max_rounds,max_candidates=max_candidates)

    def acquire_support(self,documents,*,topics=None,max_rounds=8,max_candidates=64,source_scope=None):
        """Continue a bounded, explicitly approved document collection if named.

        Raw source evidence and topics survive independent acquisition calls and
        reopen. Ordinary stateless calls and adapter approval lists stay isolated.
        Unresolved source units are never admitted merely by being retained.
        """
        from .external_learning import acquire_support,document_units,_ready
        if source_scope is None:return acquire_support(self,documents,topics=topics,max_rounds=max_rounds,max_candidates=max_candidates)
        _ready(self);document_units(documents)
        if not isinstance(source_scope,str) or not 0<len(source_scope)<=128:raise Gap('invalid_source_scope')
        if source_scope not in self.support_scopes and len(self.support_scopes)>=8:raise Gap('source_scope_budget')
        if type(max_rounds) is not int or not 0<=max_rounds<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:raise Gap('invalid_acquisition_budget')
        prior=self.support_scopes.get(source_scope,{})
        if prior.get('mode') in {'ordinary_reading','conversational_reading'}:raise Gap('source_scope_mode_mismatch')
        merged={d['id']:d for d in prior.get('documents',[])}
        for d in documents:
            if d['id'] in merged and d!=merged[d['id']]:raise Gap('retained_source_changed')
            merged[d['id']]=d
        docs=list(merged.values());document_units(docs)
        if topics is None:topics=prior.get('topics')
        if topics is None:topics=sorted({ent.kind for ent in self.w.entities.values() if ent.display is None and ent.kind!='person'} | {q['subject']['name'] for q in self.clarifications(limit=self.MAX_UNITS) if q['kind']=='category'})
        if not isinstance(topics,(tuple,list)) or len(topics)>32 or any(not isinstance(t,str) or not 0<len(t)<=128 for t in topics):raise Gap('invalid_learning_topics')
        topics=list(dict.fromkeys([*prior.get('topics',[]),*topics]))
        if len(topics)>32:raise Gap('invalid_learning_topics')
        row={'scope':source_scope,'documents':docs,'topics':topics}
        if row!=prior:self._append('support_scope',row)
        result=acquire_support(self,docs,topics=topics,max_rounds=max_rounds,max_candidates=max_candidates)
        return {**result,'source_scope':source_scope,'retained_documents':len(docs)}

    def drop_support_scope(self,source_scope):
        """Stop resuming a source collection; admitted evidence stays separate."""
        from .external_learning import _ready
        _ready(self)
        if source_scope not in self.support_scopes:raise Gap('unknown_source_scope')
        self._append('drop_support_scope',{'scope':source_scope})

    def seek_support(self,retrieve,*,approved_ids,topics=None,max_queries=8,max_candidates=64,
                     source_scope=None,goal=None,unit_budget=128):
        """Retrieve approved evidence for the selected native reading context."""
        if source_scope is not None:
            from .reading_questions import seek
            return seek(self,retrieve,source_scope=source_scope,approved_ids=approved_ids,goal=goal,
                        topics=topics,max_queries=max_queries,max_candidates=max_candidates,unit_budget=unit_budget)
        if goal is not None:raise Gap('reading_goal_requires_source_scope')
        from .external_learning import seek_support
        return seek_support(self,retrieve,approved_ids=approved_ids,topics=topics,max_queries=max_queries,max_candidates=max_candidates)

    def support_options(self,bindings):
        from .external_learning import support_options
        return support_options(self,bindings)

    def support_progress(self,bindings,*,after_step=0,goal=None):
        from .external_learning import support_progress
        return support_progress(self,bindings,after_step=after_step,goal=goal)

    def seek_goal(self,retrieve,bindings,*,approved_ids,after_step=0,goal=None,max_queries=8,max_candidates=64):
        from .external_learning import seek_goal
        return seek_goal(self,retrieve,bindings,approved_ids=approved_ids,after_step=after_step,goal=goal,max_queries=max_queries,max_candidates=max_candidates)

    def export_knowledge(self):
        from .external_learning import export_knowledge
        return export_knowledge(self)

    def import_knowledge(self,bundle):
        from .external_learning import import_knowledge
        return import_knowledge(self,bundle)

    def respond(self,target,reply,*,max_units=None,speaker=None,addressee=None):
        """Apply an explicit clarification, replay, and revisit retained queries."""
        if not self._current():raise Gap('stale_session_reopen')
        if isinstance(target,dict) and target.get('mode')=='reading_collection':
            from .reading_questions import respond
            return respond(self,target,reply,unit_budget=128 if max_units is None else max_units,
                           speaker=speaker,addressee=addressee)
        if speaker is not None or addressee is not None:raise Gap('reply_participant_requires_chat_scope')
        from .clarification import respond
        return respond(self,target,reply,max_units)

    def withdraw_clarification(self,target,*,max_units=None):
        """Revoke a source-local modal choice; raw text is never overwritten."""
        if not self._current():raise Gap('stale_session_reopen')
        key=target.get('modal_target') if isinstance(target,dict) else target
        if key not in self.modal_senses:raise Gap('unknown_active_clarification')
        self._append('modal_unlearn',{'target':key});self.w=self._blank()
        return self.resume(max_units)

    def verify(self,answer):
        """Rebuild complete answers and independently replay native proofs."""
        return self._verify_answer(answer,require_complete=True)

    def verify_support(self,answer):
        """Verify the supported fragment without claiming coverage is complete.

        Tentative assumptions, unresolved query references and underspecified
        modalities cannot become certified support through this interface.
        Conflict means both proofs replay, not that either side is settled.
        """
        return self._verify_answer(answer,require_complete=False)

    def verify_cognition(self,answer,*,unit_budget=128):
        """Recompute a native inspection receipt without certifying world truth.

        A changed evidence revision or a changed reconstructed prefix makes
        the old observation stale. Ordinary theorem verification is separate.
        """
        if (not isinstance(answer,dict) or answer.get('revision')!=self.seq
                or not self._current() or self.cursor<len(self.records)
                or not isinstance(answer.get('cognition'),dict)
                or answer.get('cognition',{}).get('mode')!='inspect'
                or not answer.get('cognition',{}).get('inspection_verified')):
            return False
        try:
            query=decode(answer['query'])
            scope=answer.get('source_scope')
            if scope is not None:
                fresh=self.ask_meaning(query,source_scope=scope,unit_budget=unit_budget)
            else:
                fresh=self.ask_meaning(query,at=answer.get('at'))
            def observed(value):
                return {'status':value.get('native_status',value.get('status')),
                        **{key:value.get(key) for key in ('query','cognition','bindings','projection','trace')}}
            return self.seq==answer['revision'] and digest(observed(answer))==digest(observed(fresh))
        except (Gap,ValueError,TypeError,KeyError):
            return False

    def _verify_answer(self,answer,*,require_complete):
        if not isinstance(answer,dict) or answer.get('revision')!=self.seq or self.cursor<len(self.records) or not self._current():return False
        if require_complete and not answer.get('complete'):return False
        if not require_complete and (answer.get('status') not in {'supported','denied','conflict'}
                or answer.get('tentative') or answer.get('modal_sense_unresolved')
                or answer.get('coverage',{}).get('query_reference_unresolved')
                or not answer.get('complete') and isinstance(answer.get('question'),str) and re.search(r'\b(?:he|she|it|they|him|her|them|this|that)\b',answer['question'],re.I)
                or any(str(v).startswith('provisional:') for t in answer.get('trace',{}).values() for v in t['interpretation'])):return False
        if not answer.get('proof_verified') or not answer.get('transition_audit',{}).get('valid'):return False
        try:
            at=answer['at']
            if type(at) is not int or not 0<=at<=len(self.records):return False
            world=self._reconstruct(at)
            if 'native_query' in answer:
                expected={**self._learning_evidence(world.ask(decode(answer['native_query']))),'revision':self.seq,'native_query':answer['native_query']}
            else:expected=self._answer(world,answer['question'],at)
            return digest(answer)==digest(expected)
        except (Gap,ValueError,TypeError,KeyError):return False

    def assess(self,query,*,question_budget=2):
        """Evidence status and bounded, relevant follow-up; no confidence scores."""
        if type(question_budget) is not int or not 0<=question_budget<=self.MAX_UNITS:raise Gap('invalid_question_budget')
        answer=self.ask(query) if isinstance(query,str) else self.ask_meaning(query)
        supported=self.verify_support(answer)
        state=('disputed' if supported and answer['status']=='conflict' else
               'complete' if supported and answer.get('complete') else
               'partial' if supported else 'tentative' if answer.get('tentative') else 'unresolved')
        questions=self.clarifications(query,limit=question_budget) if isinstance(query,str) and state!='complete' and question_budget else []
        if state=='partial':questions=[q for q in questions if q.get('native_overlap',0)>0]
        result={'state':state,'support_verified':supported,'answer':answer,
                'clarifications':questions,'clarification_required_for_complete':state!='complete',
                'blocking':answer.get('coverage',{}).get('blocking',[])}
        if state=='unresolved' and answer.get('status')=='unknown' and answer.get('query') and not answer.get('query_gap'):
            from .hypotheses import conditional_nominal_support
            rows=conditional_nominal_support(self.w,decode(answer['query']))
            if rows:result['conditional_support']=rows
        return result

    def learning_targets(self):
        out=[];schemas={}
        from .grounding import shared_action_options
        shared_options=shared_action_options(self.w)
        observed={}
        for gap in self.w.gaps:
            if gap['reason'].startswith('unknown_action:'):
                observed.setdefault(gap['reason'].split(':',1)[1],{})[gap['input']]=observed_action_candidates(self.w,gap)
        from .nominals import grounded_head
        from .relational import active_gaps
        from .concepts import recovered_sources,converged_bindings
        settled={tr for tr,_,_,_ in recovered_sources(self.w)}
        narrowed={}
        if any(g['detail'].get('source_roots') and g['detail'].get('retained_trace') not in settled for g in self.w.gaps):
            narrowed={tr:(node,index,deps) for tr,node,index,projectable,deps in converged_bindings(self.w,self.w.step) if not projectable}
        for original in active_gaps(self.w):
            from .relational import gap_resolved, description_report
            if original['detail'].get('retained_trace'):
                if original['detail']['retained_trace'] in settled:continue
            elif grounded_head(self.w,original) or gap_resolved(self.w,original):continue
            g=deepcopy(original);detail=g['detail'];reason=g['reason'];kind='composition';question='What does this statement mean?';proposal=None
            target=detail.get('target',digest([g['input'],reason,detail]))
            if reason.startswith(('unknown_action:','unknown_action_candidate:')):
                kind='lexical_action';surface=reason.split(':',1)[1]
                candidates=detail.get('candidates',word_candidates(self.w,surface))
                matches=observed.get(surface,{})
                candidates=candidates+matches.get(g['input'],[])+expected_action_candidates(self.w,g)
                rejected=set(self.rejections.get(target,[]))
                for candidate in candidates:
                    candidate['rejected']=digest([candidate['frame'],candidate['surface']]) in rejected
                detail['candidates']=candidates
                if surface in shared_options:detail['contract_domain']=shared_options[surface]
                # Only a same-action proposal can receive yes/no confirmation.
                # Prefixes expressing reversal, negation or repetition may be
                # informative without implying equivalence.
                compatible={ (c['frame'],c['surface']):c for c in candidates
                             if c.get('compatible_roles',False) and not c['rejected'] and c['relation'] in {'compound','effect_match'}}
                if len(compatible)==1:
                    proposal=next(iter(compatible.values()))
                    # A local state match cannot license an episode-wide alias
                    # when other observed occurrences disagree or are untested.
                    if proposal['relation']=='effect_match' and len(matches)>1 and not all({c['frame'] for c in options}=={proposal['frame']} for options in matches.values()):
                        proposal=None
                if proposal is not None:
                    question=f'Does {surface} mean {proposal["surface"]} in this passage?'
                    if proposal.get('observations'):question+=' The observed state change matches that action.'
                else:
                    related=sorted({c['surface'] for c in candidates if not c['rejected']})
                    question=f'What action does {surface} describe here?'
                    if related:question+=' It may be related to '+', '.join(related)+'.'
                # A repeated contrast can license a new semantic frame, not
                # merely an alias to one existing frame's partial effects.
                if surface not in schemas:schemas[surface]=repeated_schema(self.w,surface)
                schema=schemas[surface]
                if schema and digest([schema['frame'],schema['surface']]) not in self.rejections.get('schema:'+surface,[]):
                    kind='action_schema';proposal=schema
                    effects=', '.join(f'{r}.{d} becomes {str(v).lower()}' for r,d,v in schema['schema']['effects'])
                    roles=', '.join(f'{r}: {k}' for r,k in sorted(schema['schema']['roles'].items()))
                    question=f'Does {surface} describe a completed action with distinct participants ({roles}) and these effects: {effects}? This was observed in {len(schema["examples"])} examples.'
            elif reason=='open_relational_grounding':
                kind='relational_operand'
                _,_,missing=description_report(self.w,decode(detail['meaning']))
                detail['missing']=missing
                first=missing[0] if missing else {}
                name=first.get('operand',{}).get('name','this operand')
                expected=first.get('expected','meaning')
                question=f'What is {name}?'+(f' Is it a {expected}?' if expected!='entity' else '')
            elif reason=='unresolved_nominal_modifier':
                kind='nominal_head';surface=detail['compound'];head=detail['head']
                if not detail['blocked'] and digest([surface,head]) not in self.rejections.get('nominal:'+surface,[]):
                    proposal={'surface':surface,'head':head};question=f'Is a {surface} a kind of {head}?'
                else:question=f'What kind of thing is a {surface}?'
            elif reason.startswith('unresolved_fragment:'):
                question='What does '+detail.get('surface','this attachment')+' mean in relation to the preceding entity?'
            elif reason=='ambiguous_reference':
                kind='identity';question='Which of the compatible meanings is intended?'
                labels={r.name:(e.display or e.label) for r,e in self.w.entities.items()}
                domains=detail.get('domains',[])
                if len(domains)==1:
                    d=domains[0];names=list(dict.fromkeys(labels.get(x['ref']['name'],x['ref']['name']) for x in d['domain']))
                    if len(names)>1:question='Does the reference to '+d['label']+' mean '+' or '.join(names)+'?'
                candidate=narrowed.get(detail.get('retained_trace'))
                if candidate:
                    node,index,deps=candidate;bindings=detail['alternatives'][index]['bindings']
                    detail['converged_root']={'meaning':encode(node),'bindings':bindings,'dependencies':list(deps),'asserted':False}
                    selected=', '.join(labels.get(name,name) for name in dict.fromkeys(bindings.values()))
                    question=f'Later type evidence points to {selected}. Is that the intended reference in the earlier statement?'
            elif reason.startswith('unknown_property:'):
                kind='property';surface=reason.split(':',1)[1]
                subject=self.w.entities.get(decode(detail.get('subject')))
                context=' for '+(subject.display or subject.label) if subject else ''
                question=f'What property does {surface} describe{context} here?'
            elif reason.startswith('literal_kind_mismatch:') and 'frame' in detail:
                kind='role_conflict'
                question=f'I understood {detail["entity"]} as the {detail["role"]} of {detail["frame"]}, but that role requires {detail["expected"]} grounding. Which participant actually has that role?'
            elif reason=='lexical_action_domain_unresolved':
                kind='role_conflict';question=f'Does {detail["surface"]} concern a {detail["expected"]} here? The acquired definition requires that participant type.'
            elif reason=='role_grounding_conflict':
                kind='role_conflict';question=f'Does {detail["entity"]} refer to a different entity here, or should the earlier interpretation be corrected?'
            elif reason.startswith('unresolved_effect_input:'):
                kind='state_input';question='What was the prior '+reason.rsplit(':',1)[-1]+' of the '+reason.split(':')[1]+'?'
            elif reason.startswith('effect_constraint:'):kind='state_constraint';question='Which prior observation or reported effect needs correction?'
            out.append({'id':target,'revision':self.seq,'kind':kind,'state':'open','gap':g,'question':question,'proposal':proposal})
        # Definitions are a separate kind of typed incomplete meaning, not a
        # world assertion. Surface dependencies are resolved recursively.
        for surface,declaration in self.pending_definitions.items():
            known=declaration['known'];reason=declaration['reason']
            out.append({'id':digest(['definition',declaration]),'revision':self.seq,'kind':'definition','state':'open',
                        'gap':{'step':0,'input':declaration['id'],'text':declaration['text'],'reason':reason,
                               'detail':{'surface':surface,'dependency':known}},
                        'question':f'What action does {known} mean?' if reason=='definition_target_ungrounded' else f'How should the conflicting definition of {surface} be corrected?', 'proposal':None})
        return out

    def next_learning_target(self,goal=None):
        targets=self.learning_targets()
        if goal is not None:
            # Structural overlap is an advisory priority, not proof. Unknown
            # lexical material remains a valid target when no overlap is known.
            from .grounding import atoms,deferred_gap_keys,gap_key
            answer=self.ask(goal) if isinstance(goal,str) else self.ask_meaning(goal)
            if answer.get('complete'):return None
            wanted=decode(answer.get('query')) if answer.get('query') else None
            irrelevant=deferred_gap_keys(answer)
            targets=[t for t in targets if gap_key(t['gap']) not in irrelevant]
            if not targets:
                question='What additional evidence resolves: '+(goal if isinstance(goal,str) else repr(goal))
                if isinstance(wanted,Atom) and wanted.predicate=='isa':
                    roles=dict(wanted.roles);e=self.w.entities.get(roles.get('subject'));kind=roles.get('kind')
                    if e:question=f'What kind of entity is {e.display or e.label}?'+(f' Is it a {kind.name}?' if isinstance(kind,Ref) else '')
                if isinstance(goal,str) and goal.lower().startswith(('why ','how ','when ','who ','what ','where ')) and any(a.predicate=='situation' for a in atoms(wanted)):
                    question='What additional source evidence answers: '+goal
                return {'id':digest(['query',goal,self.seq]),'revision':self.seq,'kind':'grounding','state':'open','question':question,'goal':goal}

            roles={v for a in atoms(wanted) for _,v in a.roles if isinstance(v,Ref)}
            predicates={a.predicate for a in atoms(wanted)}
            def relevance(target):
                detail=target['gap']['detail'];fragment=decode(detail.get('attachment') or detail.get('meaning'))
                nodes=list(atoms(fragment));refs={v for a in nodes for _,v in a.roles if isinstance(v,Ref)}
                known={a.predicate for a in nodes}|{c['frame'] for c in target['gap']['detail'].get('candidates',[]) if not c.get('rejected')}
                return (len(refs & roles),len(known&predicates),-target['gap']['step'])
            targets.sort(key=relevance,reverse=True)
            # Proof of a source-relative fact can be usable before all other
            # source units are decoded. Do not invent a relevant learning
            # obligation from an unstructured gap. Completeness stays false;
            # idle learning still sees every retained gap.
            if (isinstance(wanted,Atom) and wanted.predicate in {'isa','has','count','count_bound'}
                    and answer.get('status')=='supported' and self.verify_support(answer)
                    and not any(any(relevance(t)[:2]) for t in targets)):
                return None
        if targets and targets[0]['kind']=='lexical_action':
            surface=targets[0]['gap']['reason'].split(':',1)[-1];seen=set();item=None
            while surface not in seen:
                seen.add(surface)
                candidates=[d for d in self.pending_definitions.values() if surface==d['surface'] or
                            (d['infinitive'] and surface in {f for f,_ in regular_forms(d['surface'])})]
                if len(candidates)!=1:break
                declaration=candidates[0]
                item=next(t for t in targets if t['kind']=='definition' and t['gap']['detail']['surface']==declaration['surface'])
                surface=declaration['known']
            if item is not None:return item
        return targets[0] if targets else None

    def clarify(self,target,bindings,*,max_units=None):
        # Require current exact work item, not a free-form alias or world fact.
        if self.cursor<len(self.records):raise Gap('replay_pending')
        matches=[t for t in self.learning_targets() if t['id']==target and t['kind']=='identity']
        if len(matches)!=1:raise Gap('stale_or_unknown_target')
        options=matches[0]['gap']['detail']['alternatives']
        if not any(b['bindings']==bindings for b in options):raise Gap('unlicensed_binding')
        self._append('confirm',{'target':target,'bindings':bindings});self.w=self._blank()
        return self.resume(max_units)

    def bind_word(self,surface,piece,*,max_units=None):
        """Reviewed native lexical evidence; no English gloss required.
        Native mode is opt-in; pure computation bindings also serve English
        value goals. Rebinding replays sources as a reviewed correction.
        Acquired contracts retain their reviewed prerequisites through replay.
        """
        from .native_pieces import WORD,validate_piece,binding_dependencies
        piece=validate_piece(self.seed,piece)
        dependencies=binding_dependencies(self,piece)
        if self.language_adapter!='native' and piece['type']!='computation':raise Gap('native_adapter_required')
        if not isinstance(surface,str) or not WORD.fullmatch(surface) or len(surface)>80:raise Gap('native_surface_invalid')
        surface=surface.casefold()
        if any(e.label==surface for e in self.w.entities.values()):raise Gap('native_lexical_identity_collision')
        if len(self.native_words)>=256 and surface not in self.native_words:raise Gap('native_lexicon_budget')
        previous=self.native_words.get(surface,{})
        if previous.get('piece')==piece and previous.get('schema_dependencies',[])==dependencies:return self.resume(max_units)
        self._append('native_bind',{'id':f'lesson:{self.seq+1}:native:{surface}',
                     'surface':surface,'piece':piece,'schema_dependencies':dependencies})
        self.w=self._blank();return self.resume(max_units)

    def unbind_word(self,surface,*,max_units=None):
        if not isinstance(surface,str) or surface.casefold() not in self.native_words:raise Gap('native_binding_missing')
        self._append('native_unbind',{'surface':surface.casefold()});self.w=self._blank();return self.resume(max_units)

    def teach_action(self,surface,frame,*,completed=False,max_units=None,_evidence=None,_depends_on=None):
        if not re.fullmatch('[a-z]+',surface) or frame not in self.seed['frames']:raise Gap('invalid_lesson')
        if 'subject' not in self.seed['frames'][frame]['roles']:raise Gap('frame_without_language_contract')
        if surface in self.w.forms and self.w.forms[surface]!=frame:raise Gap('conflicting_lesson')
        if surface in self.w.forms:
            if completed!=(surface in self.seed['completed_forms']):raise Gap('base_morphology_change_requires_seed_revision')
            return self.resume(max_units)
        if _depends_on is None:
            _depends_on=next((v['id'] for v in self.direct_lessons.values() if v['frame']==frame and 'schema' in v),None)
        self._append('lesson',{'surface':surface,'frame':frame,'completed':bool(completed),'id':f'lesson:{self.seq+1}:{surface}','evidence':_evidence,'depends_on':_depends_on});self.w=self._blank()
        return self.resume(max_units)

    def resolve_learning(self,target,reply,*,max_units=None):
        """Resolve one exact, current question. A rejection is evidence about
        an interpretation, not a negated world event or a new lexical rule.
        """
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if not isinstance(target,dict) or target.get('revision')!=self.seq:raise Gap('stale_or_unknown_target')
        matches=[t for t in self.learning_targets() if t['id']==target.get('id') and t['kind'] in {'lexical_action','action_schema','nominal_head'}]
        if len(matches)!=1 or digest(matches[0])!=digest(target):raise Gap('stale_or_unknown_target')
        proposal=matches[0]['proposal']
        if not proposal:raise Gap('explicit_action_definition_required')
        reply=reply.strip().rstrip('.!').casefold()
        if reply not in {'yes','no'}:raise Gap('yes_or_no_required')
        if target['kind']=='nominal_head':
            surface,head=proposal['surface'],proposal['head']
            if reply=='no':
                self._append('reject_candidate',{'target':'nominal:'+surface,'candidate':digest([surface,head]),'question':target['question'],'reply':reply})
                return {'accepted':False,'next':self.next_learning_target()}
            if len(self.nominal_lessons)>=64:raise Gap('nominal_lesson_budget')
            self._append('nominal_lesson',{'id':f'lesson:{self.seq+1}:{surface}','surface':surface,'head':head,'evidence':{'question':target['question'],'reply':reply}})
            self.w=self._blank();return {'accepted':True,**self.resume(max_units)}
        if reply=='no':
            self._append('reject_candidate',{'target':'schema:'+proposal['surface'] if target['kind']=='action_schema' else target['id'],'candidate':digest([proposal['frame'],proposal['surface']]),'question':target['question'],'reply':reply})
            return {'accepted':False,'next':self.next_learning_target()}
        surface=matches[0]['gap']['reason'].split(':',1)[1];known=proposal['surface']
        if target['kind']=='action_schema':
            if surface in self.w.forms or proposal['frame'] in self.seed['frames']:raise Gap('conflicting_lesson')
            lesson={'surface':surface,'frame':proposal['frame'],'schema':proposal['schema'],'completed':True,
                    'id':f'lesson:{self.seq+1}:{surface}','evidence':{'target':target['id'],'question':target['question'],'reply':reply,'proposal':proposal},
                    'schema_through':proposal['through'],'schema_dependencies':sorted({v['id'] for v in [*self.lessons.values(),*self.property_lessons.values()]})}
            self._append('lesson',lesson);self.w=self._blank()
            return {'accepted':True,**self.resume(max_units)}
        result=self.teach_action(surface,proposal['frame'],completed=known in self.seed['completed_forms'],max_units=max_units,
                                 _evidence={'target':target['id'],'question':target['question'],'reply':reply,'proposal':proposal},
                                 _depends_on=self.lessons.get(known,{}).get('id'))
        return {'accepted':True,**result}

    def learn_composition(self,surface,template,*,parameters,dependencies=(),max_units=None):
        """Teach a typed composition of implemented native meanings."""
        from .native_extensions import learn_composition
        return learn_composition(self,surface,template,parameters=parameters,
                                 dependencies=dependencies,max_units=max_units)

    def learn_definition(self,text,*,max_units=None,exact=False):
        """Retain reviewed definitions even when their referenced meaning is
        unknown. Resolve the dependency graph with the same lexical contract.
        """
        if type(exact) is not bool:raise Gap('invalid_lexical_morphology')
        from .external_learning import _action_definition
        pair=_action_definition(text) if isinstance(text,str) else None
        if pair:
            surface,known,argument=pair;infinitive=True
        else:
            # Retain the legacy exact-form declaration (including completed
            # forms) while sharing the richer explicit-infinitive compiler
            # with ordinary source reading.
            match=re.fullmatch(r'\s*(?:to\s+)?([^\W\d_]+)\s+means\s+(to\s+)?([^\W\d_]+)\s*[.!]?\s*',text,re.I)
            if not match:raise Gap('explicit_action_definition_required')
            surface,infinitive,known=match.groups();surface=surface.lower();known=known.lower();argument=None
        if surface in self.definitions:
            old=self.definitions[surface]
            if (old['known']==known and old['infinitive']==bool(infinitive)
                    and old.get('definition_object')==argument and old.get('exact',False)==exact):return self.resume(max_units)
            raise Gap('conflicting_lesson')
        if len(self.definitions)>=64:raise Gap('definition_budget')
        # Do not silently accept a cycle as evidence of meaning. Unanchored
        # inflection-dependent cycles remain pending rather than executable.
        cursor=known;seen={surface}
        while True:
            if cursor in seen:raise Gap('definition_cycle')
            seen.add(cursor)
            if cursor not in self.definitions:break
            cursor=self.definitions[cursor]['known']
        declaration={'surface':surface,'known':known,'infinitive':bool(infinitive),'text':text,
                     'id':f'lesson:{self.seq+1}:{surface}',**({'exact':True} if exact else {}),
                     **({'reviewed_expression':True} if pair else {}),
                     **({'definition_object':argument} if argument else {}),
                     **({'source_owned_phrase':True} if pair and ' ' in surface else {})}
        entries=definition_entries(self.seed,self.lessons,declaration,property_lessons=self.property_lessons)
        if entries is None and surface in self.w.forms:raise Gap('conflicting_lesson')
        if entries==[]:return self.resume(max_units)
        self._append('definition',declaration);self.w=self._blank()
        return {**self.resume(max_units),'pending_definitions':sorted(self.pending_definitions)}

    def learn_modifier(self,modifier,domain,role,*,max_units=None):
        """Reviewed lexical rule: the modifier preserves heads in a declared
        type domain. Its role is descriptive metadata, not a value assertion.
        No generalization beyond the supplied domain is authorized.
        """
        if self.cursor<len(self.records):raise Gap('replay_pending')
        modifier=modifier.casefold();domain=domain.casefold();role=role.casefold()
        if not re.fullmatch(r'[a-z]+(?:-[a-z]+)*',modifier) or domain not in self.base_seed['kinds']:
            raise Gap('invalid_modifier_contract')
        from .language import ARTICLE,BE,HAVE,AUX,PRONOUN
        if (modifier in ARTICLE|BE|HAVE|AUX|PRONOUN|set(self.w.forms)|set(self.seed.get('nominal_modifiers',{}))|set(self.seed.get('non_head_modifiers',[])) or modifier.startswith(('non-','pseudo-'))):raise Gap('conflicting_modifier_contract')
        roles={v['role'] if isinstance(v,dict) else v for v in self.base_seed.get('nominal_modifiers',{}).values()}
        if role not in roles or len(self.nominal_lessons)>=64:raise Gap('invalid_modifier_contract')
        self._append('nominal_lesson',{'id':f'lesson:{self.seq+1}:{modifier}','surface':modifier,'domain':domain,'role':role,
            'evidence':{'kind':'reviewed_modifier_contract','head_preserving':True}})
        self.w=self._blank();return self.resume(max_units)

    def learn_property(self,surface,known,*,max_units=None,_evidence=None):
        """Reviewed lexical equivalence to an existing signed state property.
        No new property, threshold, inverse, or physical consequence is guessed.
        """
        if self.cursor<len(self.records):raise Gap('replay_pending')
        from .acquisition import property_lesson_entry
        entry=property_lesson_entry(self.seed,self.w.forms,self.property_lessons,surface,known)
        if entry is None:return self.resume(max_units)
        self._append('property_lesson',{**entry,'id':f'property_lesson:{self.seq+1}:{entry["surface"]}',
                     'evidence':_evidence or {'kind':'reviewed_property_definition','known':entry['known']}})
        self.w=self._blank();return self.resume(max_units)

    def _reading_property_knowledge(self):
        """Snapshot current reviewed lexical lessons for private source reading.

        Reading hypotheses and source declarations live outside this reviewed
        store. This view neither admits source evidence nor changes export scope.
        """
        return tuple(deepcopy(self.property_lessons[surface]) for surface in sorted(self.property_lessons))

    def _reading_lexical_knowledge(self):
        """Current reviewed lexical records, with no live source assertions.

        Private reading reconstructs these records through the journal's
        ordinary closure. Pending definitions remain pending; source models
        and speculative interpretations never become reviewed lessons.
        """
        return {name:tuple(deepcopy(records[key]) for key in sorted(records))
                for name,records in (('direct_lessons',self.direct_lessons),
                    ('definitions',self.definitions),('nominal_lessons',self.nominal_lessons))}

    def nominal_grounding(self,label):
        """Inspect the retained structural hypothesis and independently ask its head.
        Modifier roles are lexical categories, not asserted property values or purposes.
        """
        from .nominals import shape
        label=label.casefold();spec=shape(self.seed,label) or shape(self.base_seed,label)
        if not spec:return None
        answer=self.ask_meaning(atom('isa',subject=Ref(label,'kind'),kind=Ref(spec['head'],'kind')))
        return {**spec,'head_status':answer['status'],'head_complete':answer['complete'],
                'head_evidence':answer.get('trace',{}),'learning_evidence':answer.get('learning_evidence',{}),
                'unknown_modifiers':[w for w,r in zip(spec['modifiers'],spec['modifier_roles']) if r is None]}

    def expectations(self,subject,*,at=None):
        """Advisory patterns over active source evidence, never proof roots."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        world=self.w if at is None else self._reconstruct(at)
        if isinstance(subject,str):
            refs=[r for r,e in world.entities.items() if e.label==subject.casefold()]
            if len(refs)!=1:raise Gap('ambiguous_or_missing_subject')
            subject=refs[0]
        from .audit import verify_transitions
        if not verify_transitions(world)['valid']:raise Gap('invalid_transition_history')
        return contextual_expectations(world,subject)

    def concept_grounding(self,label,*,at=None):
        """A source-local handle, accumulated native relations and open gaps."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import profile
        world=self.w if at is None else self._reconstruct(at)
        ref=label if isinstance(label,Ref) else Ref(label.casefold(),'kind')
        if ref.sort!='kind':raise Gap('concept_handle_requires_kind')
        return profile(world,ref)

    def rehearse_proportion(self,meaning,*,reference,scenario,at=None):
        """Compare hypothetical assignments under a source-backed proportion.

        One explicit reference fixes the scale for the comparison only. This
        is not a claim of physical causality or universal applicability.
        """
        from .computation import evaluate
        from .quantities import quantity_unit,calculate
        from .grounding import atoms
        from .relational import property_unit
        if not isinstance(meaning,Atom) or meaning.predicate!='proportional':raise Gap('proportion_meaning_required')
        proof=self.ask_meaning(meaning,at=at)
        if proof.get('status')!='supported' or not self.verify(proof):raise Gap('proportion_source_unverified')
        world=self.w if at is None else self._reconstruct(at)
        properties={a for a in atoms(meaning) if a.predicate=='property_of'}
        def values(assignment):
            if not isinstance(assignment,dict) or set(assignment)!=properties:raise Gap('proportion_owned_properties_required')
            for prop,value in assignment.items():
                unit=property_unit(world,prop)
                if not isinstance(value,Number) or not unit or quantity_unit(value)!=unit:raise Gap('proportion_input_dimension')
            r=dict(meaning.roles)
            return evaluate(r['left'],assignment),evaluate(r['right'],assignment)
        try:
            a,b=values(reference);c,d=values(scenario)
            if not a.value or not b.value:raise Gap('proportion_reference_zero')
            x=calculate('div',c,a);y=calculate('div',d,b)
        except Gap:raise
        except (ValueError,ArithmeticError,TypeError) as exc:raise Gap('proportion_computation_unresolved') from exc
        return {'status':'compatible' if x==y else 'discrepancy','left_scale':encode(x),'right_scale':encode(y),
                'source':proof,'committed':False,'assumption_scope':'constant ratio across supplied comparable scenarios',
                'question':None if x==y else 'Which missing condition or interaction changes the proportionality between these scenarios?'}

    def rehearse_rate(self,meaning,*,initial,elapsed,at=None):
        """Evaluate a verified descriptive rate for complete stated intervals.

        The source relationship is evidence; repeating it in a scenario is an
        explicit assumption, not an observed occurrence or a causal law.
        """
        from .quantities import calculate, canonical, quantity_unit, difference_unit
        if not isinstance(meaning,Atom) or meaning.predicate!='rate_change':raise Gap('rate_meaning_required')
        proof=self.ask_meaning(meaning,at=at)
        if not proof.get('proof_verified') or not proof.get('complete'):raise Gap('rate_source_unverified')
        roles=dict(meaning.roles)
        if not isinstance(initial,Number) or not isinstance(elapsed,Number) or quantity_unit(elapsed)!='s' or elapsed.value<0:raise Gap('rate_input_dimension')
        delta,interval=roles['delta'],roles['duration']
        try:
            cycles=calculate('div',elapsed,interval)
            if cycles.value.denominator!=1:raise Gap('rate_fractional_interval_underdetermined')
            if difference_unit(initial.unit)!=quantity_unit(delta):raise Gap('rate_input_dimension')
            change=calculate('mul',delta,cycles);final=calculate('add',initial,change)
            if canonical(initial).value<0 or final.value<0:raise Gap('negative_rate_state')
        except (ValueError,TypeError,ArithmeticError) as exc:raise Gap('rate_input_dimension') from exc
        return {'status':'compatible','initial':encode(canonical(initial)),'elapsed':encode(canonical(elapsed)),
                'change':encode(change),'final':encode(final),'source':proof,'committed':False,
                'assumption_scope':'repeat the stated change for complete intervals; no independent causal or continuous-time claim'}

    def assess_action(self,meaning,*,bindings=None):
        """Assess modeled feasibility, required resources and stated modals separately.

        A compatible model does not entail general ability, permission, actual
        occurrence or success. Evidence is read-only and source-relative.
        """
        from .external_learning import _ready,_support_binding,_prerequisite_evidence,native_action_guards,_guard_blocker,_resource_blocker
        _ready(self)
        mapping={} if bindings is None else _support_binding(self,bindings)[0]
        simulation=self.simulate_interaction(meaning)
        guards=native_action_guards(self,meaning)
        resources=_prerequisite_evidence(self,meaning,mapping)
        status=_guard_blocker(guards) or _resource_blocker(resources) or simulation['status']
        if any(r['status']=='incompatible' for r in simulation['roles']):status='incompatible'
        modals={}
        for sense in ('capable','permitted','possible'):
            proof=self.ask_meaning(Form(sense,(meaning,)))
            modals[sense]={'status':proof['status'] if self.verify_support(proof) else 'unknown','proof':proof}
        return {'meaning':encode(meaning),'status':status,'simulation':simulation,'guards':guards,'resources':resources,
                'modals':modals,'authorizes_action':False,'actual_occurrence':False,'committed':False}

    def assess_goal_action(self,meaning,*,owner=None,bindings=None):
        """Assess needs for an explicitly intended concrete action, not every
        possible route to a desired state. No goal or necessity is invented.
        A subsequent verified matching occurrence completes this action goal.
        """
        from .external_learning import _ready
        _ready(self)
        owner=self.w.speaker if owner is None else owner
        if not isinstance(owner,Ref) or owner not in self.w.entities or not isinstance(meaning,Atom):raise Gap('goal_action_requires_local_actor')
        goal=atom('goal',owner=owner,content=meaning)
        proof=self.ask_meaning(goal)
        result={'goal':encode(goal),'goal_proof':proof,'requirements':[],
                'authorizes_action':False,'committed':False}
        spec=self.w.seed['frames'].get(meaning.predicate,{})
        if not spec or spec.get('stative') or dict(meaning.roles).get('subject')!=owner or proof['status']!='supported' or not self.verify(proof):
            return {**result,'status':'needs_goal_evidence'}
        # Use the latest explicit positive goal, not a prior completed attempt.
        starts=[self.w.traces[tr].step for tr,(n,_) in self.w.claims.items() if n==goal]
        if not starts:return {**result,'status':'needs_goal_evidence'}
        for ev in self.w.events:
            if ev.meaning==meaning and ev.step>max(starts):
                observed=self.ask_meaning(atom('occurred',event=ev.id,content=meaning))
                if observed['status']=='supported' and self.verify(observed):
                    return {**result,'status':'action_goal_observed','occurrence_proof':observed}
        assessment=self.assess_action(meaning,bindings=bindings)
        return {**result,'status':assessment['status'],'requirements':assessment['resources'],
                'guards':assessment['guards'],'action_assessment':assessment}

    def plan_goal(self,meaning,*,owner=None,bindings=None,max_steps=4,max_simulations=64):
        """Discover bounded native routes to an explicitly established goal.

        Returned routes are hypothetical, not proofs of permission or success.
        """
        from .external_learning import plan_goal
        return plan_goal(self,meaning,owner=owner,bindings=bindings,max_steps=max_steps,max_simulations=max_simulations)

    def simulate_interaction(self,meaning,*,at=None):
        """Read-only native feasibility and conditional effects, not truth."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import interaction
        world=self.w if at is None else self._reconstruct(at)
        return interaction(world,meaning)

    def simulate_sequence(self,actions,*,participants=None,initial=(),at=None,max_steps=32,learned=False,max_rounds=16,question_budget=1,model_groups=None,observed_model=None):
        """Pure bounded rehearsal with hypothetical participants and state.

        Participant labels map to acquired/seed kinds. Inputs use Ref(label)
        for imagined participants; registered source references also work.
        Neither assumptions nor predicted effects become evidence in the journal.
        """
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import simulate_sequence
        world=self.w if at is None else self._reconstruct(at)
        return simulate_sequence(world,actions,participants=participants,initial=initial,max_steps=max_steps,learned=learned,max_rounds=max_rounds,question_budget=question_budget,model_groups=model_groups,observed_model=observed_model)

    def action_models(self,surface,*,at=None):
        """Inspect explicitly described consequences of an open action."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        if not isinstance(surface,str) or not surface or len(surface)>128:raise Gap('invalid_action_surface')
        from .concepts import action_model_profile
        return action_model_profile(self.w if at is None else self._reconstruct(at),surface.casefold())

    def assess_behavior(self,surface,*,at=None):
        """Read-only source consequence versus reported outcome comparison."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        if not isinstance(surface,str) or not surface or len(surface)>128:raise Gap('invalid_action_surface')
        from .concepts import behavior_comparisons
        return behavior_comparisons(self.w if at is None else self._reconstruct(at),surface.casefold())

    def observed_outcomes(self,frame):
        from .acquisition import observed_outcomes
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        return observed_outcomes(self.w,frame)

    def functional_models(self,label,*,at=None,diagnostics=False,max_work=None,max_facts=None):
        """Inspect verified source-acquired functional descriptions."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import functional_models
        world=self.w if at is None else self._reconstruct(at)
        ref=label if isinstance(label,Ref) else Ref(label.casefold(),'kind')
        if ref.sort!='kind':raise Gap('concept_handle_requires_kind')
        report={} if diagnostics else None
        models=functional_models(world,ref,discovery=report,max_work=max_work,max_facts=max_facts)
        return encode({'models':models,**report} if diagnostics else models)

    def rehearse_process(self,label,*,participant,initial=None,observed=None,at=None):
        """Hypothetical reuse of a source-acquired physical process definition."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import rehearse_process
        world=self.w if at is None else self._reconstruct(at)
        ref=label if isinstance(label,Ref) else Ref(label.casefold(),'kind')
        if ref.sort!='kind':raise Gap('concept_handle_requires_kind')
        return rehearse_process(world,ref,participant=participant,initial=initial,observed=observed)

    def rehearse_function(self,label,model_id,*,participants,bindings,initial=(),assume_execution=False,assume_applicability=False,at=None):
        """Hypothetical execution of a selected source-backed description."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import rehearse_function
        world=self.w if at is None else self._reconstruct(at)
        ref=label if isinstance(label,Ref) else Ref(label.casefold(),'kind')
        if ref.sort!='kind':raise Gap('concept_handle_requires_kind')
        return rehearse_function(world,ref,model_id,participants=participants,bindings=bindings,initial=initial,assume_execution=assume_execution,assume_applicability=assume_applicability)

    def rehearse(self,assumptions,queries,*,at=None,max_work=4096):
        """Evaluate source-acquired conditional relationships under explicit hypotheses."""
        if not self._current():raise Gap('stale_session_reopen')
        if self.cursor<len(self.records):raise Gap('replay_pending')
        if at is not None and (type(at) is not int or not 0<=at<=self.w.step):raise Gap('invalid_historical_step')
        from .concepts import rehearse_consequences
        world=self.w if at is None else self._reconstruct(at)
        return rehearse_consequences(world,assumptions,queries,max_work=max_work)

    def entity_grounding(self,label):
        """Separate explicit knowledge from contextual role requirements."""
        matches=[e for e in self.w.entities.values() if e.label==label.casefold()]
        return [{'id':e.ref.name,'label':e.display or e.label,'provisional':e.provisional,
                 'known_kinds':sorted(r.name for r in self.w.type_paths(e.ref)),
                 'role_requirements':{kind:tuple(ids) for kind,ids in e.role_types.items()}}
                for e in matches]

    def withdraw_lesson(self,surface,*,max_units=None):
        if surface in self.property_lessons:
            self._append('property_unlearn',{'surface':surface});self.w=self._blank();return self.resume(max_units)
        if surface in self.nominal_lessons:
            self._append('nominal_unlearn',{'surface':surface});self.w=self._blank();return self.resume(max_units)
        if surface not in self.lessons and surface not in self.definitions:raise Gap('unknown_active_lesson')
        self._append('unlearn',{'surface':surface});self.w=self._blank()
        return self.resume(max_units)

    def induce_action(self,surface,demonstrations,*,confirm=False,completed=False,max_units=None):
        if len(demonstrations)<2:raise Gap('need_multiple_demonstrations')
        choices=set(self.seed['frames'])
        for role,dimension,before,after in demonstrations:
            if before==after:raise Gap('no_demonstrated_change')
            choices.intersection_update(self.w.identify_effect(role,dimension,after))
        result={'candidates':sorted(choices),'committed':False}
        if confirm and len(choices)==1:
            result.update(self.teach_action(surface,next(iter(choices)),completed=completed,max_units=max_units));result['committed']=True
        return result

    def render(self,answer):
        status=answer['status']
        if 'cognition' in answer:
            from .conversation_skill import cognitive_reply
            rendered=cognitive_reply(answer,self.seed)
            if rendered is not None:return rendered
        if answer.get('reference_issues'):
            from .conversation_skill import reference_reply
            return reference_reply(answer)
        if answer.get('epistemic_report'):
            from .conversation_skill import historical_report_reply
            return historical_report_reply(answer)
        forecast=answer.get('event_forecast')
        if forecast and forecast.get('status')=='conditional_forecast':
            values=[]
            for branch in forecast['branches']:
                result=branch.get('answer',{})
                if result.get('status')!='computed':continue
                value=decode(result['value'])
                text=(str(value.value)+(' '+value.unit if value.unit else '')
                      if isinstance(value,Number) else str(value))
                if text not in values:values.append(text)
            if values:return 'Observed result unresolved. Predicted possibilities (not observations): '+'; '.join(values)+'.'
        if forecast and forecast.get('status')=='ambiguous_event':return 'Which occurrence of this action do you mean?'
        if answer.get('native_status',status)=='unknown':
            # Only goal-matching proof receipts of current source-owned
            # controller choices are rendered, never an arbitrary winning
            # interpretation or a learned hypothesis without native proof.
            for need in answer.get('goal_dependencies',{}).get('pending',()):
                if need['reason']=='reference_binding_confirmation':
                    assumption=need.get('reference_assumption',{})
                    fragment=decode(need['value']);fields=dict(fragment.roles)
                    source=assumption.get('surface') or fields.get('surface') or 'the retained sentence'
                    labels=dict(answer.get('render_labels',{}))
                    bindings=[]
                    for binding in assumption.get('bindings',()):
                        referent=decode(binding.get('referent'))
                        if isinstance(referent,Ref):
                            name=labels.get(referent.name,binding.get('referent_label') or referent.name)
                            labels[referent.name]=name
                            origin=binding.get('introduced_text')
                            specified=name+(' introduced in "'+origin+'"' if binding.get('label_ambiguous') and origin else '')
                            bindings.append('"'+str(binding.get('label') or 'the reference')+'" refers to '+specified)
                    condition=(' and '.join(bindings) if bindings else 'the retained reference has this interpretation')
                    qualification='This assumes '+condition+' in "'+source+'"; the intended referent is unresolved.'
                    if need.get('bindings'):
                        value=self.render({'status':'supported','native_status':'supported','complete':True,
                                           'bindings':need['bindings'],'render_labels':labels})
                        return 'Possible answer (not confirmed): '+value+'. '+qualification
                    from .reasoning import free_vars
                    query=decode(answer.get('query'))
                    if query is not None and not free_vars(query):
                        return 'Possibly yes (not confirmed). '+qualification
                if need['reason']=='retained_head_argument_open':
                    fragment=decode(need['value']);fields=dict(fragment.roles) if isinstance(fragment,Atom) else {}
                    content=fields.get('content');surface=fields.get('surface') or 'the unresolved description'
                    matches=[word for word,frame in self.w.forms.items() if frame==getattr(content,'predicate',None)] if isinstance(content,Atom) else []
                    phrases=self.w.seed.get('predicate_phrases',{})
                    head=next((phrase for phrase,frame in phrases.items()
                               if isinstance(content,Atom) and frame==content.predicate),None)
                    if head is None and matches:head=min(matches,key=len)
                    head=head or (content.predicate if isinstance(content,Atom) else 'the action')
                    force=need.get('force') or {};form=force.get('form');negated=bool(force.get('negated'))
                    if form=='can' and negated:clause='you cannot '+head
                    elif form:clause='you '+form+(' not ' if negated else ' ')+head
                    else:clause=head+' is mentioned'+(' under negation' if negated else '')
                    marked=fields.get('attachment')
                    if isinstance(marked,Atom) and marked.predicate=='marked_argument':
                        return (f'I understood that {clause}, and I understood "{surface}" as a marked argument. '
                                'I have not selected its role in that action.')
                    return (f'I understood that {clause}, but I have not resolved "{surface}".')
                if need['reason']!='attachment_controller_confirmation':continue
                fragment=decode(need['value']);candidate=decode(need['candidate'])
                fields=dict(fragment.roles);subject=dict(candidate.roles).get('subject') if isinstance(candidate,Atom) else None
                values=list(dict.fromkeys(v.name for binding in need.get('bindings',())
                            if isinstance(v:=decode(binding.get('answer')),Ref)))
                if isinstance(subject,Ref):
                    qualification='The description "'+fields.get('surface','')+'" may refer to '+subject.name+'; its intended participant is unresolved.'
                    if values:
                        return 'Possible answer (not confirmed): '+ '; '.join(values)+'. '+qualification
                    # A closed question has no answer variable. An empty
                    # binding list must not erase its verified conditional proof.
                    from .reasoning import free_vars
                    query=decode(answer.get('query'))
                    if query is not None and not free_vars(query) and not need.get('bindings'):
                        return 'Possibly yes (not confirmed). '+qualification
            for partial in answer.get('partial_consequences',()):
                relation=partial.get('relation_to_goal')
                if (relation in {'owned_relation_hypothesis_not_asserted','context_qualified_exact_nominal_not_unconditional',
                                  'context_qualified_not_unconditional','context_qualified_role_not_occurrence'}
                        and partial.get('native_status')=='supported' and partial.get('premise_derivation_valid')
                        and partial.get('dependency_check_complete') and not partial.get('dependency_conflicts')):
                    node=decode(partial.get('query'))
                    if not isinstance(node,Atom) or node.predicate!='described_part':continue
                    fields=dict(node.roles);body=fields['content'];context=fields['context']
                    surface=dict(context.roles).get('surface') if isinstance(context,Atom) else None
                    if partial.get('bindings'):
                        meaning=self.render({**partial,'status':'supported','native_status':'supported','complete':True})
                    elif isinstance(body,Atom) and body.predicate=='property_interval':
                        roles=dict(body.roles);lo,hi=roles['lower'],roles['upper']
                        meaning=f'a range of {lo.value} {lo.unit} to {hi.value} {hi.unit}'.strip()
                    elif isinstance(body,Atom) and body.predicate=='isa':
                        roles=dict(body.roles);subject=roles['subject'];kind=roles['kind']
                        meaning=(f'{subject.name} is a kind of {kind.name}' if isinstance(subject,Ref) and isinstance(kind,Ref)
                                 else 'the requested classification')
                    elif isinstance(body,Atom) and body.predicate=='composed_of':
                        roles=dict(body.roles)
                        selected=self.render({'status':'supported','complete':True,'bindings':[{'answer':encode(roles['content'])}]})
                        meaning='the described composition is '+selected
                    else:meaning='the requested relationship is supported within this description'
                    if relation=='owned_relation_hypothesis_not_asserted':
                        return 'Possible interpretation (not confirmed): '+meaning+'.'
                    if isinstance(surface,str) and surface.strip():
                        suffix=(' The complete nominal meaning remains unresolved.' if relation=='context_qualified_exact_nominal_not_unconditional'
                                else ' I have not established it outside that context.')
                        return f'Under the retained context "{surface}", '+meaning+'.'+suffix
                if relation not in {'reported_interval_not_exact_value','guarded_interval_not_exact_value'}:continue
                if not (partial.get('premise_derivation_valid') and partial.get('dependency_check_complete') and not partial.get('dependency_conflicts')):continue
                node=decode(partial['query']);guarded=relation=='guarded_interval_not_exact_value'
                if guarded:node=dict(node.roles)['content']
                fields=dict(node.roles);lo,hi=fields['lower'],fields['upper']
                def amount(value):return str(value.value)+(' '+value.unit if value.unit else '')
                label='Possible reported range (not confirmed): ' if guarded else 'Reported range: '
                return 'Exact value unresolved. '+label+amount(lo)+' to '+amount(hi)+'.'
        if (answer.get('bindings') and status!='unknown'
                and any(any(not key.startswith('@') for key in row) for row in answer['bindings'])):
            labels={**answer.get('render_labels',{}),
                    **{r.name:e.display or e.label for r,e in self.w.entities.items()}}
            measurement_units=[]
            for source in answer.get('trace',{}).values():
                for marker in source.get('interpretation',()):
                    if not isinstance(marker,str) or not marker.startswith('measurement_units:'):continue
                    try:receipt=json.loads(marker.split(':',1)[1])
                    except (ValueError,TypeError):continue
                    if receipt not in measurement_units:measurement_units.append(receipt)
            from .grounding import atoms
            query_dimensions={dict(node.roles).get('dimension') for node in atoms(decode(answer.get('query')))
                              if node.predicate=='state'}
            def number_text(value):
                from fractions import Fraction
                amount=Fraction(value['value']['fraction']);denominator=amount.denominator
                for factor in (2,5):
                    while denominator>1 and denominator%factor==0:denominator//=factor
                if denominator==1 and amount.denominator!=1:
                    from decimal import Decimal,localcontext
                    with localcontext() as context:
                        context.prec=max(28,len(str(abs(amount.numerator)))+len(str(amount.denominator))+5)
                        number=format(Decimal(amount.numerator)/Decimal(amount.denominator),'f').rstrip('0').rstrip('.')
                else:number=str(amount)
                return number+(' '+value['unit'] if value.get('unit') and value['unit']!='year' else '')
            def render(v):
                if isinstance(v,str):return v
                if type(v) is bool:return str(v).lower()
                if v.get('type')=='Number':
                    originals={json.dumps(receipt['original'],sort_keys=True) for receipt in measurement_units
                               if receipt.get('canonical')==v and receipt.get('dimension') in query_dimensions
                               and isinstance(receipt.get('original'),dict) and receipt['original'].get('type')=='Number'}
                    return number_text(json.loads(next(iter(originals))) if len(originals)==1 else v)
                if v.get('type')=='Ref':return labels.get(v['name'],v['name'])
                if v.get('type')=='Atom':
                    r=dict(v['roles']);p=v['predicate']
                    if p=='qualified':return render(r['content'])
                    if p=='unresolved_nominal':return r.get('surface') or render(r['identity'])
                    if p=='restricted' and isinstance(r.get('content'),dict):
                        attachment=r['content']
                        if attachment.get('type')=='Atom' and attachment.get('predicate')=='unresolved_fragment':
                            fields=dict(attachment['roles'])
                            if (fields.get('attachment_scope')=='open'
                                    and fields.get('owner_scope')=='enclosing_nominal'
                                    and isinstance(fields.get('nominal_surface'),str)):
                                # This is the source's complete description. A
                                # candidate attachment is not an asserted
                                # relationship and must not become answer text.
                                return fields['nominal_surface']+' (attachment meanings unresolved)'
                    if p=='property_of':
                        if all(x.get('type')=='Ref' and x.get('sort')=='kind' for x in r.values()):return render(r['subject'])+' '+render(r['property'])
                        return render(r['property'])+' of '+render(r['subject'])
                    if p=='member':return render(r['subject'])
                    if p=='portion_of':return render(r['unit'])+' of '+render(r['content'])
                    if p=='measured_group':return render(r['count'])+' '+render(r['group'])
                    if p=='narrative_group':return 'the described group of '+render(r['kind'])
                    if p=='state_restriction' and isinstance(r.get('condition'),dict):
                        condition=r['condition']
                        if condition.get('type')=='Atom' and condition.get('predicate')=='state':
                            fields=dict(condition['roles'])
                            if fields.get('subject')==r.get('subject'):
                                return render(fields['value'])+' '+render(r['subject'])
                    if p=='collection' and r['content'].get('type')=='Form' and r['content']['op']=='and':
                        members=[render(x) for x in r['content']['args']]
                        return ', '.join(members[:-1])+' and '+members[-1] if len(members)>1 else members[0]
                    if p=='material_form':return render(r['subject'])+' made of '+render(r['material'])
                    if p=='part_role':return render(r['part'])+' of '+render(r['subject'])
                    if p=='contextual_place' and r.get('relation',{}).get('name')=='residence':
                        return 'home of '+render(r['anchor'])
                    if p=='other_kind':return 'other '+render(r['kind'])+' (excluding '+render(r['excluded'])+')'
                    if p=='relative_quality':
                        words=self.w.seed.get('comparatives',{})
                        return next((w for w,v in words.items() if v==[r['dimension'],r['direction']]),r['dimension']+' '+r['direction'])
                    if p=='state':return render(r['subject'])+' has '+r['dimension']+' '+render(r['value'])
                    return p+'('+', '.join(k+'='+render(x) for k,x in r.items())+')'
                if v.get('type')=='Form':return v['op']+'('+', '.join(render(x) for x in v['args'])+')'
                return str(v)
            values=[]
            for row in answer['bindings']:
                chosen=[row['answer']] if 'answer' in row else [v for k,v in row.items() if not k.startswith('@')]
                if not chosen:continue
                value=', '.join(render(v) for v in chosen)
                relation=row.get('relation')
                if isinstance(relation,str) and relation in {'cause','causal_type','purpose','method','effect'}:
                    value={'cause':'Reported cause: ','causal_type':'General cause: ','purpose':'Purpose: ','method':'Method: ','effect':'Computed effect of: '}[relation]+value
                if value not in values:values.append(value)
            rendered='; '.join(values)
            if answer.get('query_interpretation',{}).get('kind')=='owned_existential_role_description':
                return 'An unspecified participant described as: '+rendered+'.'
            return rendered if answer.get('complete') else rendered+' (understood so far; unresolved context)'
        if not answer.get('complete'):return 'Unresolved' if status=='unknown' else f'{status.capitalize()} (incomplete interpretation)' 
        return {'supported':'Yes.','denied':'No.','conflict':'Conflicting source evidence.'}.get(status,'Unresolved')
