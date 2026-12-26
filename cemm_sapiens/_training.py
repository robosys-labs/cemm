"""One learner operating over alternative scenes and learned constructions."""
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
import json
from math import exp, fsum, log
from pathlib import Path

from .concepts import Concepts
from .dynamics import Dynamics
from .inference import Answer, Branch, apply, decide, normalize, resolve
from .language import Language, units
from .perception import Tracker, Detection
from .world import World, freeze
from .chart import Parse
from .learning import LearningEvent, LearningJournal
from .classroom import Classroom
from .nucleus import BeliefKernel, Epistemic, Evidence, LearningSignal


class Sapiens:
    def __init__(self, *, tracker=None, beam=32, learning=True):
        if beam<1:
            raise ValueError("positive beam required")
        self.beam=beam
        self.learning=learning
        self.tracker=tracker if tracker is not None else Tracker()
        self.concepts=Concepts()
        self.dynamics=Dynamics()
        self.nucleus=BeliefKernel(beam=beam)
        self.learning_journal=LearningJournal()
        self.classroom=Classroom()
        self._frames=[]
        self._spoken={}
        self._keys={}
        self._roles={}
        self._lessons=[]
        self._evidence=[]
        self._dependencies={}
        self._feedback={}
        self._spans={}
        self._integration={}
        self._serial=0
        self._episodes=[]
        self.use('0')
        self.new_episode()

    def new_episode(self):
        # Attention is reset; lived episodes are not erased.  Keep the old
        # executable view for language queries and consolidate the canonical
        # entity/event/state episode in the nucleus.
        if hasattr(self,'branches'):
            if any(any(w.history.values()) for w in (b.world for b in self.branches)):
                self._episodes.append(tuple(Branch(b.world.fork(),b.score) for b in self.branches))
                self._episodes=self._episodes[-64:]
            self.nucleus.end_episode()
            self.nucleus.begin_episode()
        self._pending=None
        self._turns=[]
        self.branches=[Branch(World(),0.)]
        self.text=''

    def use(self,context):
        self.context=context
        if context not in self._spoken:
            memory=Language()
            memory.key=self._keys
            memory.roles=self._roles
            self._spoken[context]=memory
        return self


    def _source(self):
        used={r[-1] for r in self._lessons}|set(self._evidence)|{r[-1] for r in self._turns}
        while True:
            self._serial+=1
            if f'.{self._serial}' not in used:
                return f'.{self._serial}'

    def learn_file(self,path):
        blob=Path(path).read_bytes()
        return self.learn(json.loads(blob),source=sha256(blob).hexdigest())

    def teach_comprehension(self, lesson, *, source=None):
        """Teach replaceable academic language/world conventions.

        ``lesson`` is either a revision-one mapping or a JSON path.  Lessons
        contain no question/answer pairs and remain source-retractable.
        """
        if not self.learning:
            return self
        if isinstance(lesson,(str,Path)):
            blob=Path(lesson).read_bytes()
            source=source or sha256(blob).hexdigest()
            lesson=json.loads(blob)
            self.classroom.learn(lesson,source)
        else:
            source=source or self._source()
            self.classroom.learn(lesson,source)
        teaching=tuple(str(x) for x in lesson.get('teaching',()))
        scene=self._integration.get(self.context)
        relation=lambda name: scene.lex.roles.get(name,name) if scene else name
        for row in lesson.get('schemas',()):
            operators=row.get('operators',(row.get('operator'),))
            for operator in operators:
                if not operator:
                    continue
                self.nucleus.teach_schema(
                    row['name']+':'+operator,operator,tuple(row['roles']),
                    tuple((relation(x[0]),*x[1:]) for x in row.get('preconditions',())),
                    tuple((relation(x[0]),*x[1:]) for x in row['effects']),source=source,
                    confidence=float(row.get('confidence',1.)))
        for row in lesson.get('relations',()):
            self.nucleus.teach_relation(
                relation(row['relation']),arity=int(row.get('arity',2)),
                functional=bool(row.get('functional',False)),
                persistent=bool(row.get('persistent',True)),
                symmetric=bool(row.get('symmetric',False)),
                transitive=bool(row.get('transitive',False)),
                inverse=(relation(row['inverse']) if row.get('inverse') else None),
                exclusive_values=tuple(tuple(x) for x in row.get('exclusive_values',())),
                source=source)
        self.nucleus.learning.observe(LearningSignal(
            source,'classroom_instruction',observation=teaching,
            context=(('revision',lesson['revision']),)))
        self.learning_journal.record(LearningEvent(
            source,'instruction','comprehension',observation=teaching,
            evidence=tuple(sorted(k for k in lesson if k!='teaching'))))
        return self

    @property
    def memory(self):
        return self._spoken[self.context]

    @classmethod
    def from_directory(cls,directory,**kwargs):
        """Start the complete reader from replaceable language memory."""
        base=Path(directory)
        m=cls(**kwargs).learn_file(base/'developed.json').learn_scene(base/'scene.json')
        return m

    def save_practice(self,path):
        """Save adaptations separately from the curriculum and live episode."""
        scene=self._integration[self.context]
        payload={'revision':4,'serial':self._serial,'focus':scene.focus.export(),
                 'changes':scene.induction.export(),'parents':scene.parents,
                 'corrections':{s:[[k,r,v] for (k,r),v in row.items()]
                                for s,row in scene.adjustments.items()},
                 'dynamics':self.dynamics.export(),'concepts':self.concepts.export(),
                 'feedback':[[s,c,list(k),{a:list(v) for a,v in scores.items()}]
                             for s,(c,k,scores) in self._feedback.items()],
                 'journal':self.learning_journal.export(),
                 'classroom':self.classroom.export(),
                 'nucleus':self.nucleus.export()}
        Path(path).write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding='utf-8')

    def load_practice(self,path):
        """Replace practice for this language without restoring old identities."""
        from .focus import Focus
        from .induction import Induction
        payload=json.loads(Path(path).read_text(encoding='utf-8'))
        if payload['revision'] not in (1,2,3,4):
            raise ValueError('incompatible practice data')
        scene=self._integration[self.context]
        focus=Focus.load(payload['focus'])
        changes=Induction.load(payload['changes'])
        parents={k:tuple(v) for k,v in payload['parents'].items()}
        corrections={s:{(k,r):v for k,r,v in row} for s,row in payload['corrections'].items()}
        self._serial=max(self._serial,payload['serial'])
        scene.focus,scene.induction=focus,changes
        scene.parents,scene.adjustments=parents,corrections
        if payload['revision']>=2:
            self.dynamics=Dynamics.load(payload['dynamics'])
            self.concepts=Concepts.load(payload['concepts'])
            self._feedback={s:(c,tuple(k),{a:tuple(v) for a,v in scores.items()})
                            for s,c,k,scores in payload.get('feedback',())}
            self.learning_journal=LearningJournal.load(payload['journal'])
        if payload['revision']>=3:
            self.nucleus=BeliefKernel.load(payload['nucleus'])
        if payload['revision']>=4:
            self.classroom=Classroom.load(payload['classroom'])
        return self

    def learn_scene(self,path):
        from .scene import Scene
        model=Scene(path)
        self._integration[self.context]=model
        for label in model.lex.roles.values():
            self.memory.key.setdefault(label,(1,))
        return self

    def learn_spans(self,path):
        from .spans import Spans
        self._spans[self.context]=Spans.load(path)

    def learn(self,data,*,source):
        """Load explicit lessons. Every transition is given as a pair of scenes."""
        if not isinstance(data,dict):
            raise TypeError("invalid lesson")
        self._lesson('pack',json.loads(json.dumps(data)),source)
        for i,sample in enumerate(data.get('changes',())):
            before,after,args,cue=sample
            self._observe(freeze(before),freeze(after),tuple(args),cue,1.,
                          f'{source}/{i}',True)
        return self

    def _lesson(self,kind,args,source,*,store=True):
        if not source or not isinstance(source,str):
            raise ValueError("nonempty source required")
        row=(self.context,kind,args,source)
        if store and row in self._lessons:
            return
        if kind=='pack':
            if any(k in self._keys and self._keys[k]!=tuple(v)
                   for k,v in args.get('keys',{}).items()):
                raise ValueError("conflicting relation signatures")
            self.memory.load(args,source)
        elif kind=='point':
            self.memory.point(*args[:2],source,args[2])
        elif kind in ('teach','contrast'):
            text,tree,anchors,weight=args
            if not anchors:
                self.memory.infer_leaf(text,tree,source,weight)
            self.memory.teach(text,tree,anchors,source,weight,keep_names=kind=='teach')
        else:
            raise ValueError("invalid memory origin")
        if store:
            self._lessons.append(row)

    def teach(self,text,tree,*,source=None,anchors=None,weight=1.):
        if self.learning:
            source=source or self._source()
            self._lesson('teach',(text,freeze(tree),dict(anchors or {}),weight),
                         source)
            self.learning_journal.record(LearningEvent(
                source,'instruction','construction',observation=(text,),
                evidence=tuple((anchors or {}).keys())))

    def teach_grammar(self,text,*,operator,source=None,name=None,**roles):
        """Teach a construction using academic roles, not a machine tree.

        Example: ``teach_grammar('Mia daxed the ball', operator='daxed',
        subject='Mia', object='ball')``.  The learned surface construction can
        then decode unfamiliar operators and fillers into native events.
        """
        if not self.learning:
            return None
        source=source or self._source()
        lesson={'operator':operator,**roles}
        identity=self.nucleus.grammar.teach(text,lesson,source,name)
        self.nucleus.learning.observe(LearningSignal(
            source,'instruction',observation=(text,),context=(('construction',identity),)))
        self.learning_journal.record(LearningEvent(
            source,'instruction','grammar',observation=(text,),
            evidence=tuple(sorted(lesson))))
        return identity




    def retract(self,source):
        """Rebuild derived linguistic competence and current discourse from surviving inputs."""
        original=self.context
        for scene in self._integration.values():
            scene.retract(source)
        turns=self._turns.copy()
        removing={source}
        self._feedback.pop(source,None)
        self.learning_journal.retract(source)
        self.classroom.retract(source)
        self.nucleus.retract(source)
        for key,origins in tuple(self._dependencies.items()):
            if source in origins:
                removing.add(key)
                del self._dependencies[key]
        for s in tuple(self._evidence):
            if s in removing or s.startswith(source+'/'):
                self.dynamics.retract(s)
                self._evidence.remove(s)
        lessons=self._lessons
        self._spoken={}
        self._keys.clear()
        self._roles.clear()
        self._lessons=[]
        for context,kind,args,s in lessons:
            if s not in removing:
                self.use(context)
                self._lesson(kind,args,s)
        self.new_episode()
        for scene in self._integration.values():
            for key in scene.lex.roles.values():
                self._keys.setdefault(key,(1,))
        for context,text,s in turns:
            if s!=source:
                self.use(context)
                self.read(text,source=s)
        self.use(original)

    def expect(self,text):
        """Top-down forecasts of measurable feature channels for tracking.

        Ask for a majority across joint scene/utterance alternatives. Keep
        velocity extrapolation when the evidence is inadequate.
        """
        votes=defaultdict(float)
        prototypes=self.concepts.prototypes
        for p in self.forecast(text):
            for symbol,*args in p.added:
                proto=prototypes.get(symbol)
                if proto and proto.family[:2]==(1,0) and len(args)==1:
                    votes[args[0],proto.family[2],proto.mean[0]]+=p.probability
        result={}
        prior=self.tracker.forecasts()[0][1]
        for (track,i,x),mass in votes.items():
            if track in prior and mass>.5:
                row=result.get(track,prior[track])
                if i<len(row.features):
                    result[track]=Detection(row.position,row.features[:i]+(x,)+row.features[i+1:])
        return result


    def _facts(self,ids,lag=0):
        return self.concepts.describe(self._frames[-1-lag],ids,learn=False)

    def _contrast_views(self,first,last,args,lag):
        # Compare only channels actually measured in BOTH views. A lost
        # modality or an unresolved category cannot imply disappearance.
        prototypes=self.concepts.prototypes
        def by_channel(facts):
            return {(prototypes[f[0]].family,f[1:]):f for f in facts
                    if set(f[1:])<=set(args)}
        before=by_channel(self._facts(first,lag))
        after=by_channel(self._facts(last))
        common=before.keys() & after.keys()
        return (frozenset(before[k] for k in common),
                frozenset(after[k] for k in common))




    def _observe(self,before,after,args,cue,mass,source,complete):
        schema=self.dynamics.observe(before,after,args,cue=cue,source=source,
                                     weight=mass,complete=complete)
        if source not in self._evidence:
            self._evidence.append(source)
        self.learning_journal.record(LearningEvent(
            source,'experience','dynamics',prediction=tuple(sorted(before)),
            observation=tuple(sorted(after)),
            discrepancy='transition',evidence=tuple(args)))
        self.nucleus.learning.observe(LearningSignal(
            source,'transition',prediction=tuple(sorted(before)),
            observation=tuple(sorted(after)),context=(('schema',str(schema)),)))
        # Mirror the learned transition as a modality-independent schema.
        role_names=tuple(f'arg{i}' for i in range(len(args)))
        by_arg={str(a):role_names[i] for i,a in enumerate(args)}
        effects=[]
        for atom in sorted(set(after)-set(before)):
            if len(atom)<3:
                continue
            relation,subject,value=map(str,atom[:3])
            effects.append((relation,by_arg.get(subject,subject),by_arg.get(value,value)))
        if effects:
            self.nucleus.teach_schema(str(schema),str(cue or schema),role_names,
                effects=effects,source=source,confidence=min(1.,mass))
        return schema


    def interpret(self,text,goal='S'):
        chunks=tuple(self.memory.chunks(text))
        if len(chunks)!=1:
            return ()
        return self.memory.chart.parse(chunks[0],goal=goal,limit=self.beam)

    def learn_change(self,text,*,source=None,lag=1):
        """Associate a spoken description with a witnessed before/after contrast.

        Discover the visible participants through already acquired names.
        Recover variable order by inverting learned dynamics, including when
        the current language uses an unfamiliar order. If nothing explains
        the observation, induce a new operator in first-mention coordinates.
        """
        if not self.learning or lag<1 or len(self._frames)<=lag:
            return ()
        source=source or self._source()
        tokens=self.memory.tokens(text)
        seen=[]
        for token in tokens:
            readings=self.memory.chart.parse((token,),goal='E')
            if not readings or self.memory.chart.truncated:
                continue
            first=readings[0]
            if (not isinstance(first.meaning,str) or
                sum(exp(p.score-first.score) for p in readings)>=2.):
                continue
            if first.meaning not in seen:
                seen.append(first.meaning)
        if not seen:
            return ()
        cases=[]
        links=[]
        for old,new,mass in self.tracker.trajectories(lag):
            if not set(seen)<=set(old).intersection(new):
                continue
            before,after=self._contrast_views(old,new,seen,lag)
            if before==after or not before or not after:
                continue
            rivals=self.dynamics.explain(before,after,seen)
            bindings=[(r.participants,r.probability) for r in rivals
                      if len(r.participants)==len(seen) and set(r.participants)==set(seen)]
            # Condition on the names actually assigned. Probability mass
            # belonging to other arities is outside this conditional.
            total=fsum(p for _,p in bindings) or 1.
            for args,p in bindings or [(tuple(seen),1.)]:
                p=p/total
                # No external action code. The normalized operator itself
                # becomes the anchor for a form in either language.
                probe=Dynamics()
                schema=probe.observe(before,after,args)
                cases.append((before,after,args,schema,p*mass,True))
                links.append((schema,args,p*mass))
        if not cases:
            return ()
        learned=self.dynamics.observe_many(cases,source=source)
        if source not in self._evidence:
            self._evidence.append(source)
        for schema,args,weight in links:
            if weight>0:
                self.teach(text,('!',schema,*args),source=source,weight=weight)
        return learned


    def forecast(self,text):
        """Combine all distinguishable linguistic and perceptual predictions."""
        models=self.interpret(text)
        alternatives=defaultdict(float)
        scenes=self._scenes()
        for i,u in normalize([(i,p.score) for i,p in enumerate(models)]):
            op,cue,*args=models[i].meaning
            if op!='!' or any(not isinstance(a,str) for a in args):
                continue
            for prob,facts in scenes:
                for pred in self.dynamics.predict(facts,args,cue=cue):
                    alternatives[pred]+=u*prob*pred.probability
        if self._feedback and alternatives:
            shape=self._frame(text)
            feedback=[scores for context,key,scores in self._feedback.values()
                      if context==self.context and key==shape]
            known=fsum(alternatives.values())
            for p in alternatives:
                rows=[scores[p.schema] for scores in feedback if p.schema in scores]
                reliability=(1.+fsum(v for v,_ in rows))/(2.+fsum(t for _,t in rows))
                alternatives[p]*=reliability
            scale=known/fsum(alternatives.values())
            alternatives={p:v*scale for p,v in alternatives.items()}
        return tuple(replace(p,probability=mass) for p,mass in
                     sorted(alternatives.items(),key=lambda kv:-kv[1]))

    def _scenes(self):
        if not self._frames:
            return ((1.,frozenset()),)
        return tuple((a.probability,self._facts(a.ids))
                     for a in self.tracker.alternatives() if a.probability>0.)


    def _frame(self,text):
        return tuple(None if any(isinstance(p.meaning,str) for p in
                         self.memory.chart.parse((w,),goal='E')) else w
                     for w in self.memory.tokens(text))

    def _contrast(self,tokens,source,turn,proposals):
        """A witnessed *report* of a changed fluent can explain a prior gap.

        This is a language hypothesis. Only explicit positive statements may
        supervise it. Neither questions nor inferred effects are teachers.
        """
        pending=self._pending
        self._pending=None
        if not self.learning:
            return
        if not proposals:
            self._pending=(self.context,turn,tokens)
            return
        if (not pending or pending[0]!=self.context or
            len(proposals)!=1 or proposals[0].meaning[0]!='+' or
            len(self.branches)!=1):
            return
        _,origin,raw=pending
        world=self.branches[0].world
        keys=self.memory.key
        if world.truncated or len(world.gaps)!=1:
            return
        current=world.view(keys)[0]
        prior=world.view(keys,time=world.now-1)[0]
        additions=[atom for atom,row in current.items()
                   if atom not in prior and row.time==world.now and source in row.support]
        removed=[atom for atom in prior if atom not in current]
        if len(additions)!=1 or len(removed)!=1 or removed[0][0]!=additions[0][0]:
            return
        aligned={}
        for word in raw:
            candidates=world.names.get(word,())
            if len(candidates)==1:
                aligned[word]=candidates[0]
        args=tuple(aligned.values())
        if (len(args)<2 or not set(additions[0][1:]+removed[0][1:])<=set(args)
            or not any(t not in self.memory.words and t not in aligned for t in raw)):
            return
        # The operator is inferred from an observed relational contrast.
        # Its arguments are the mentioned entities, ordered by occurrence.
        key=f'{source}/inferred'
        schema=Dynamics().observe(removed,additions,args)
        self._observe(removed,additions,args,schema,.5,key,True)
        self._lesson('contrast',(' '.join(raw),('!',schema,*args),aligned,.5),key)
        self._dependencies[key]=(origin,turn,*[s.rsplit('.',1)[0]
                                    for s in prior[removed[0]].support])

    def _grammar_events(self,tokens,source):
        """Materialize explicitly taught grammatical constructions.

        This route is used only when the ordinary chart has no complete
        interpretation.  It creates the same event rows as other language
        constructions, so downstream reasoning has no special fallback.
        """
        readings=self.nucleus.grammar.parse(' '.join(tokens))
        if not readings:
            return False
        best=readings[0][1]
        accepted=[r for r in readings if r[1]>=best-1e-9]
        branches=[]
        for branch in self.branches:
            for roles,score,construction in accepted:
                world=branch.world.fork(); world.now+=1
                values={}
                for role,label in roles.items():
                    if role=='operator':
                        continue
                    names=world.names.get(label.casefold(),world.names.get(label,()))
                    if len(names)==1:
                        values[role]=names[0]
                    else:
                        identity=world.introduce(label.casefold())
                        traits=('person',) if role in ('subject','agent','speaker') else ('thing',)
                        world.nominate(identity,label.casefold(),traits)
                        values[role]=identity
                if not values:
                    continue
                event=f'◆g{world.now}.{len(world.history.get((),()))}'
                proof=(source,'grammar:'+construction)
                world.record(('ι',event,'op',roles['operator']),True,proof)
                for role,value in values.items():
                    world.record(('ι',event,role,value),True,proof)
                branches.append(Branch(world,branch.score+score))
        if not branches:
            return False
        ranked=normalize([(i,b.score) for i,b in enumerate(branches)])[:self.beam]
        self.branches=[]
        for i,mass in ranked:
            if mass>0:
                branches[i].score=log(mass)
                self.branches.append(branches[i])
        return bool(self.branches)

    def _clause(self,tokens,source,turn):
        mem=self.memory
        proposals=mem.chart.parse(tokens,limit=self.beam)
        cut=mem.chart.truncated
        partial=False
        if not proposals and not cut and mem.chart.fragments:
            proposals=self._islands(tokens,mem.chart.fragments)
            partial=bool(proposals)
        if not proposals and not cut and self._grammar_events(tokens,source):
            self._pending=None
            return
        if any(is_query(p.meaning) for p in proposals):
            self._pending=None
            return
        branches=[]
        for branch in self.branches:
            base=branch.world.fork()
            base.now+=1
            base.truncated|=cut
            accepted=False
            for p in proposals:
                candidate=base.fork()
                if partial or p.score<log(.05):
                    candidate.gaps+=(' '.join(tokens),)
                for tree,extra,evidence in resolve(candidate,p.meaning,mem.key,writing=True):
                    dependencies=(source,)+p.sources+evidence
                    for outcome,loss in apply(candidate.fork(),tree,mem,self.dynamics,dependencies):
                        accepted=True
                        branches.append(Branch(outcome,branch.score+p.score+extra+loss))
            if not accepted:
                base.gaps+=(' '.join(tokens),)
                branches.append(Branch(base,branch.score))
        ranked=normalize([(i,b.score) for i,b in enumerate(branches)])
        kept=ranked[:self.beam]
        remaining=fsum(x for _,x in kept)
        self.branches=[]
        for i,mass in kept:
            if mass<=0:
                continue
            b=branches[i]
            b.score=log(mass/remaining)
            b.world.truncated|=len(ranked)>len(kept)
            self.branches.append(b)
        if not cut and not partial and self.context not in self._integration:
            self._contrast(tokens,source,turn,proposals)
        else:
            self._pending=None

    def _islands(self,tokens,fragments):
        """Weighted interval scheduling of fully parsed portions of a turn.

        Excluded regions always mark the resulting episode incomplete.
        Only the provisional discourse projection may use these hypotheses.
        """
        spans=defaultdict(list)
        for a,b,p in fragments:
            if b-a>=3 and not is_query(p.meaning):
                spans[b].append((a,p))
        best=[(0,0.,())]
        for b in range(1,len(tokens)+1):
            options=[best[-1]]
            for a,p in spans[b]:
                length,score,chain=best[a]
                options.append((length+b-a,score+p.score,chain+((a,b),)))
            best.append(max(options,key=lambda r:r[:2]))
        _,_,chain=best[-1]
        if not chain:
            return ()
        paths=[Parse(('seq',),0.,())]
        for i,j in chain:
            paths=sorted((Parse(prefix.meaning+(p.meaning,),prefix.score+p.score,
                                tuple(dict.fromkeys(prefix.sources+p.sources)))
                          for prefix in paths for start,p in spans[j] if start==i),
                         key=lambda p:-p.score)[:self.beam]
        return tuple(paths)

    def read(self,story,*,source=None):
        source=source or self._source()
        event_start=len(self.nucleus.events)
        state_start=len(self.nucleus.states)
        partial_start=set(self.nucleus.partials)
        self._turns.append((self.context,story,source))
        self.text+=((' ' if self.text else '')+story)
        if self.context in self._integration:
            self._remember_partial_clauses(story,source)
            self._integrate_points()
            self._integration[self.context].ingest(self,story,source)
            if self.branches:
                self.nucleus.ingest_worlds(self.branches,source)
                self._ground_unknown_operators(event_start,state_start,source)
            from .cognition import CognitiveCompiler
            CognitiveCompiler(self.nucleus,self.classroom).compile(
                (x for key,x in self.nucleus.partials.items() if key not in partial_start),source)
            return self
        for i,chunk in enumerate(self.memory.chunks(story)):
            self._clause(chunk,f'{source}.{i}',source)
        if self.branches:
            self.nucleus.ingest_worlds(self.branches,source)
            self._ground_unknown_operators(event_start,state_start,source)
        from .cognition import CognitiveCompiler
        CognitiveCompiler(self.nucleus,self.classroom).compile(
            (x for key,x in self.nucleus.partials.items() if key not in partial_start),source)
        return self

    def _remember_partial_clauses(self,story,source):
        """Preserve clause content even when full semantic compilation fails."""
        scene=self._integration.get(self.context)
        if scene is None: return
        base=self.nucleus.now
        for index,row in enumerate(scene.lex.chunks(story)):
            forms=[]; tokens=[]
            for word in row:
                canonical=self.classroom.canonical(word.form)
                tags=[str(tag) for tag in word.tags
                      if not str(tag).startswith('prep:')]
                if word.proper: tags.append('proper')
                if word.genitive: tags.append('genitive')
                tokens.append((canonical,tuple(dict.fromkeys(tags))))
                forms.extend(self.classroom.concepts(canonical))
                forms.extend(tags)
            if forms:
                self.nucleus.add_partial(forms,source=f'{source}/partial/{index}',
                                         time=base+index+1,tokens=tokens)

    def _ground_unknown_operators(self,event_start,state_start,source):
        """Use argument structure and same-clause effects to learn new verbs."""
        scene=self._integration.get(self.context)
        if scene is None:
            return
        states=self.nucleus.states[state_start:]
        for event in self.nucleus.events[event_start:]:
            word=scene.lex.word(event.operator)
            if word.known or not event.roles or (not word.inflected and len(event.roles)<2):
                continue
            participants=set(event.roles.values())
            effects=tuple((row.relation,row.subject,row.value) for row in states
                          if event.start<=row.start<=event.start+1 and row.subject in participants and
                          (row.value in participants or row.value not in self.nucleus.entities))
            self.nucleus.observe_operator(
                event.operator,event.roles,effects,
                source=f'{source}/operator/{event.identity}',evidence=event.evidence)


    def _integrate_points(self):
        votes=defaultdict(dict)
        for context,kind,args,source in self._lessons:
            if context==self.context and kind=='point':
                name,track,p=args
                votes[name.casefold()][track]=p
        for branch in self.branches:
            w=branch.world
            for name,options in votes.items():
                if len(options)==1 and len(w.names.get(name,()))==1:
                    old=w.names[name][0]
                    new=next(iter(options))
                    if new!=old and 'pointed' not in w.traits.get(old,()):
                        from .world import Reference
                        w.references[old]=Reference('identity',tuple(options.items()),('point',))
                        w.bind(old,new,('point',))
                        w.names[name]=(new,)
                        w.traits[new]=w.traits.get(old,frozenset())
                for x,p in options.items():
                    if p>0.:
                        w.nominate(x,name,('pointed',))

    def correct_projection(self,text,value,*,source=None):
        """A correction can teach a role, but may not assert an absent fact."""
        if not self.learning or self.context not in self._integration:
            return False
        from .projection import proposals
        query,options,_=next(proposals(self,text))
        target=options.get(value.casefold())
        if not target or len(options)<2:
            return False
        rivals={c.role for c in options.values() if c.role!=target.role}
        if not rivals:
            return False
        weights={(target.kind,r):-2./len(rivals) for r in rivals}
        weights[target.kind,target.role]=2.
        source=source or self._source()
        query.engine.adjustments[source]=weights
        prior=tuple((name,1./len(options)) for name in options)
        posterior=tuple((name,1. if name==value.casefold() else 0.) for name in options)
        self.nucleus.learning.transact(source,prior,(value.casefold(),),posterior,
                                       (('construction-role',1.),))
        self.learning_journal.record(LearningEvent(
            source,'correction','ranking',prediction=tuple(options),
            observation=(value.casefold(),),discrepancy='candidate_rank',
            evidence=tuple(c.proof for c in options.values())))
        return True

    def _repair_missing_candidate(self,text,value,source):
        """Learn the proposition supplied by corrective answer feedback.

        A correction is treated as a report, not a ranking hint.  The query's
        own construction supplies the predicate and explicit arguments; the
        answer fills only its requested open role.  No question string or
        answer pair is memorised.
        """
        if not self.branches:
            return False
        from .projection import Queries
        repaired=[]
        for branch in self.branches:
            world=branch.world.fork()
            query=Queries(self,world,text)
            if len(query.frames)!=1:
                continue
            frame=query.frames[0]
            operator=frame.head.form
            if not operator or frame.request in ('truth','reason','order'):
                continue
            def resolve_name(name,person=False):
                choices=world.names.get(name.casefold(),world.names.get(name,()))
                if len(choices)==1:
                    return choices[0]
                identity=world.introduce(name.casefold())
                world.nominate(identity,name.casefold(),('person',) if person else ('thing',))
                return identity
            roles={}
            for role,part in frame.roles:
                if role in roles or part.word.has('wildcard','placeholder'):
                    continue
                roles[role]=resolve_name(part.name,part.word.has('person','person_ref'))
            requested={
                'person':'subject','object':'object','location':'location',
                'time':'time','owner':'owner','attribute':'attribute',
                'color':'color','number':'number','name':'name'
            }.get(frame.request)
            if not requested:
                continue
            if requested in roles:
                # A person question with an explicit subject normally asks for
                # the other participant rather than overwriting the subject.
                requested='target' if frame.request=='person' else requested
            roles[requested]=resolve_name(value,frame.request=='person')
            world.now+=1
            event=f'◆feedback{world.now}.{len(world.history.get((),()))}'
            proof=(source,'corrective_report')
            world.record(('ι',event,'op',operator),True,proof)
            for role,identity in roles.items():
                world.record(('ι',event,role,identity),True,proof)
            repaired.append(Branch(world,branch.score))
        if not repaired:
            return False
        self.branches=repaired
        self.nucleus.ingest_worlds(self.branches,source)
        return True

    def diagnose_correction(self,text,value,*,source=None):
        """Attribute answer feedback before changing any memory.

        A missing candidate is a representation/query failure and must never be
        disguised as a rank update.  An existing candidate can safely update
        the projection preference.  The diagnostic is itself persistent.
        """
        if not self.learning or self.context not in self._integration:
            return 'disabled'
        target=value.casefold()
        candidates={c.value.casefold():c for c in self.alternatives(text) if c.value}
        source=source or self._source()
        if target not in candidates:
            repaired=self._repair_missing_candidate(text,value,source)
            self.nucleus.learning.observe(LearningSignal(
                source,'structural_repair',prediction=tuple(sorted(candidates)),
                observation=(target,),context=(('repaired',repaired),)))
            self.learning_journal.record(LearningEvent(
                source,'correction','composition',prediction=tuple(sorted(candidates)),
                observation=(target,),discrepancy=(
                    'structure_learned' if repaired else 'candidate_missing')))
            return 'structure_learned' if repaired else 'candidate_missing'
        return 'ranking_updated' if self.correct_projection(
            text,value,source=source) else 'ranking_underdetermined'

    def alternatives(self,text):
        """Candidate answers and executable supporting joins before arbitration."""
        if self.context not in self._integration:
            return ()
        from .projection import proposals
        return tuple(route for _,routes,_ in proposals(self,text) for route in routes.values())


    def _worlds(self,text=None):
        active=self.branches
        # Empty working memory retrieves durable episodes instead of erasing
        # them.  Recency affects retrieval priority, never stored truth.
        if not any(any(b.world.history.values()) for b in active) and self._episodes:
            active=[]
            for age,episode in enumerate(reversed(self._episodes),1):
                active.extend(Branch(b.world.fork(),b.score-.5*(age-1)) for b in episode)
        for branch in active:
            for prob,facts in self._scenes():
                w=branch.world.fork()
                for fact in sorted(facts):
                    w.record(fact,True,(f'@{self.tracker.time}',))
                if self._frames:
                    w.truncated|=self.tracker.truncated
                yield Branch(w,branch.score+log(prob))



    def teach_concept(self,label,**knowledge):
        """Teach experiential kind/part/capability/function knowledge."""
        from .relational import RelationalCognition
        RelationalCognition(self.nucleus).teach_concept(label,**knowledge)
        return self

    def analogy(self,source,target):
        """Map shared native relational structure between two identities."""
        from .relational import RelationalCognition
        reasoner=RelationalCognition(self.nucleus)
        left=reasoner.resolve(source) if source not in self.nucleus.entities else source
        right=reasoner.resolve(target) if target not in self.nucleus.entities else target
        if left is None or right is None:
            return reasoner.analogy(str(source),str(target))
        return reasoner.analogy(left,right)

    def interpret_metaphor(self,text):
        from .relational import RelationalCognition
        return RelationalCognition(self.nucleus).interpret_metaphor(text)

    def solve_riddle(self,text):
        from .relational import RelationalCognition
        return RelationalCognition(self.nucleus).solve(text)

    def simulate(self,**delta):
        from .relational import RelationalCognition
        return RelationalCognition(self.nucleus).simulate(**delta)


def is_query(term):
    while isinstance(term,tuple) and term and term[0] in ('@','t'):
        term=term[-1]
    return isinstance(term,tuple) and term and term[0] in ('?','?=','#','^','&')
