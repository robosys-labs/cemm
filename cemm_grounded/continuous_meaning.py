"""M69 research interface: continuous, source-owned meaning, not admission.

Native decoding and native graph search are complementary evidence providers.
A failed unit owns a hole, never erases later units, and never authenticates
an event across that hole. Hypotheses and verified native proofs are distinct.
"""
from collections import Counter
from copy import deepcopy
from math import sqrt
from uuid import uuid4
import re
from .model import Atom, Form, Ref, Number, atom, encode, decode
from .grounding import atoms
from .meaning_graph import propose_unit, solve, fork_graph, reference_hints, complete_native_island, consensus_projection, Choice
from .reading import split_units
from .language import Grounder
from .session import Engine
from .world import Gap
from .reasoning import WorkLimit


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

    Source offsets are unit-relative plus document offset. Reading and questions
    are nonasserting. An attached Engine supplies revisioned durable knowledge;
    reviewed teaching and approved-source acquisition use its existing journal.
    A bare World preserves the original isolated speculative interface.
    """
    def __init__(self,world,*,vector_hints=False,limit=512,contextual=False,incremental=False,native_completion=False,unified=False,progressive=False,operations=False,scoped_operations=False,fragments=False,convergence=False,operand_composition=False,recursive_scope=False,directional=False,spatial=False,analogical=False,source_composition=False,contextual_composition=False,relational_composition=False,situated=False,source_id=None,reference_learning=True):
        # An Engine supplies revisioned reviewed knowledge. A bare World
        # remains an isolated snapshot for speculative callers.
        self._engine=world if isinstance(world,Engine) else None
        if type(reference_learning) is not bool:raise Gap('invalid_reference_learning_policy')
        self.reference_learning=reference_learning
        self.last_reference_learning=None
        self._engine_revision=None;self._engine_world=None
        if self._engine is not None:
            if not world._current():raise Gap('stale_session_reopen')
            if world.cursor<len(world.records):raise Gap('replay_pending')
            self._engine_revision=world.seq;self._engine_world=world.w;world=world.w
        self.base=world.fork() if incremental or self._engine is not None else world
        if source_id is not None and (self._engine is None or not isinstance(source_id,str) or not source_id.strip()):
            raise Gap('continuous_source_requires_engine_and_identity')
        self.source_id=source_id
        self._source_namespace='reading:'+source_id if source_id is not None else 'reading:'+uuid4().hex
        saved=self._engine.reading_sources.get(source_id,{}) if source_id is not None else {}
        self._source_revision=saved.get('revision',0);self.text=saved.get('text','')
        self.vector_hints=vector_hints;self.limit=limit
        self.situated=situated;relational_composition=relational_composition or situated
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
        self._cache=None;self._frontier={};self._index=None;self._lexical_index=None
        self._profile={name:getattr(self,name) for name in ('vector_hints','limit','contextual','native_completion','unified','progressive','operations','scoped_operations','fragments','convergence','operand_composition','recursive_scope','directional','spatial','analogical','source_composition','contextual_composition','relational_composition','situated')}

    def _sync_learning(self):
        """Rebase on a complete reviewed journal revision, never stale paths."""
        e=self._engine
        if e is None:return False
        if not e._current():raise Gap('stale_session_reopen')
        if e.cursor<len(e.records):raise Gap('replay_pending')
        if self.source_id is not None:
            saved=e.reading_sources.get(self.source_id,{})
            if saved.get('revision',0)!=self._source_revision:
                self.text=saved.get('text','');self._source_revision=saved.get('revision',0)
                self._cache=None;self._frontier.clear()
        if e.seq==self._engine_revision:return False
        self._engine_revision=e.seq
        if e.w is self._engine_world:return False
        self._engine_world=e.w;self.base=e.w.fork()
        self._cache=None;self._frontier.clear();self._index=None;self._lexical_index=None
        return True

    def _learning_targets(self,result):
        """Project source-owned dependencies, using existing native role types.

        Retrieval targets are not facts: only the acquisition validators can
        admit an explicit reviewed definition or a supported source category.
        """
        from .external_learning import grounded
        from .concepts import references
        from .nominals import shape
        from .transitions import role_types
        needs={};world=result.get('consensus',{}).get('working_world',result['native_world'])
        def add(kind,surface,u,meaning):
            row=needs.setdefault((kind,surface),{'kind':kind,'surface':surface,
                'question':f'What does {surface} mean here?' if kind!='category' else f'What kind of thing is {surface}?','sources':[]})
            source={'unit':u['index'],'text':u['text'],'meaning':meaning}
            if source not in row['sources']:row['sources'].append(source)
            return row
        for u in result['units']:
            for gap in u['gaps']:
                prefix,_,surface=gap['reason'].partition(':')
                kind={'unknown_action':'action','unknown_property':'property'}.get(prefix)
                if kind is not None and surface:add(kind,surface,u,gap['detail'].get('meaning'))
            # The graph owns action surfaces even when the whole-clause
            # reader fails. Scope remains in the learning source; asking for
            # a missing meaning does not assert the described interaction.
            from .nominals import is_pending,pending_compatibility
            for item in u['alternatives']:
                if item['provider'] not in {'native_graph','native_reader','native_open'}:continue
                for node in atoms(decode(item['content'])):
                    if item['provider']=='native_graph' and node.predicate=='unresolved_action':
                        surface=dict(node.roles).get('surface')
                        if isinstance(surface,str):add('action',surface,u,encode(node))
                    if node.predicate=='unresolved_fragment':
                        fields=dict(node.roles)
                        if fields.get('reason') in {'nominal_relation_unresolved','nominal_relation_attachment_open'}:
                            content=fields.get('content')
                            for marked in atoms(content) if isinstance(content,(Atom,Form)) else ():
                                if marked.predicate!='marked_argument':continue
                                relation=dict(marked.roles);marker=relation.get('marker')
                                if not isinstance(marker,str):continue
                                target=add('construction',marker,u,encode(node))
                                target.update(construction='nominal_relation',marker=marker,
                                    question=f'What relationship does {marker} express between these operands?',
                                    requirements=[])
                                source=next(s for s in target['sources'] if s['unit']==u['index'] and s['meaning']==encode(node))
                                if isinstance(fields.get('start'),Number) and isinstance(fields.get('end'),Number):
                                    a,b=int(fields['start'].value),int(fields['end'].value)
                                    if 0<=a<b<=len(u['text']) and u['text'][a:b]==fields.get('surface'):
                                        source['span']=[a,b];source['surface']=fields['surface']
                                source['scope_open']=item.get('scope_open',False)
                                source['source_context']=item['content'];source['provider']=item['provider'];source['asserted']=False
                                for ref in {value for part in atoms(node) for _,value in part.roles
                                            if isinstance(value,Ref) and value.sort in {'kind','entity','agent'}}:
                                    use={'reference':encode(ref),'label':world.entities[ref].label if ref in world.entities else ref.name,
                                         'unit':u['index'],'roles':['nominal_relation'],
                                         'meaning':encode(node),'source_context':item['content'],'asserted':False}
                                    if use not in target.setdefault('identity_uses',[]):target['identity_uses'].append(use)
                    if item['provider']!='native_graph':continue
                    if not is_pending(node) or pending_compatibility(node,'entity') is not None:continue
                    roles=dict(node.roles);identity=roles['identity']
                    if grounded(world,identity):continue
                    # A nested unknown nominal is already a native operand.
                    # Its containing claim may remain qualified or ambiguous;
                    # the open category still supplies a learning question.
                    # The retained head is a candidate, never an isa premise.
                    row=add('category',identity.name,u,encode(node));row['subject']=encode(identity)
                    requirement={'role':'nominal','expected':roles['expected'].name}
                    if requirement not in row.setdefault('requirements',[]):row['requirements'].append(requirement)
                    use={'unit':u['index'],'attachment':encode(node),
                         'candidate_head':encode(roles['head']),'source_context':item['content'],
                         'scope_open':True,'asserted':False}
                    if 'start' in roles:
                        start,end=int(roles['start'].value),int(roles['end'].value)
                        if 0<=start<end<=len(u['text']) and u['text'][start:end]==roles['surface']:
                            use['source_span']={'start':start,'end':end,'text':roles['surface']}
                    if use not in row.setdefault('nominal_candidates',[]):row['nominal_candidates'].append(use)
            # Predictions narrow clarification, not the acquisition validator.
            for prediction in u.get('source_activation',{}).get('operation_predictions',{}).get('alternatives',()):
                row=needs.get(('action',prediction['surface']))
                if row is None:continue
                row.setdefault('contextual_hypotheses',[]).append({
                    'unit':u['index'],'frame':prediction['frame'],'meaning':prediction['meaning'],
                    'activation':prediction['activation'],'lexical_support':False,'unknown_alternative':True})
            # Later source-owned observations narrow a learning target without
            # granting lexical support or establishing a causal relation.
            for key in ('prior_state_hypotheses','subsequent_state_hypotheses'):
                receipt=u.get('source_activation',{}).get(key,{})
                row=needs.get(('action',receipt.get('surface')))
                if row is not None and not receipt.get('exhausted'):
                    row.setdefault('contextual_hypotheses',[]).extend({
                        'unit':u['index'],'frame':a['frame'],'meaning':a['meaning'],
                        'subsequent_evidence':a['evidence'],'prior_evidence':a.get('prior_evidence',[]),'lexical_support':False,
                        'unknown_alternative':True} for a in receipt['alternatives'])
            # Reuse independent role addresses even when no clause decoded.
            # Learning validators still require independent definitions; a
            # predicted role requirement is a retrieval target, not a type.
            from .meaning_search import addressed_roles
            for role,c,expected,terms in addressed_roles(u.get('source_activation',{})):
                ref=decode(c['reference'])
                if ref.sort!='kind' or grounded(world,ref) or shape(world.seed,ref.name):continue
                if expected not in world.seed['kinds']:continue
                if any(t['scope_tokens'] for t in terms) and 'native_role_nominal' not in c['basis']:continue
                row=add('category',ref.name,u,terms[0]['meaning']);row['subject']=encode(ref)
                req={'role':role,'expected':expected};requirements=row.setdefault('requirements',[])
                if req not in requirements:requirements.append(req)
                row.setdefault('activation_sources',[]).append({'unit':u['index'],'span':c['span'],'scope_open':True})
            items=[a for a in u['alternatives'] if a['provider'] in {'native_reader','native_open'}]
            shared=next((r for r in result.get('consensus',{}).get('units',()) if r['unit']==u['index']),{})
            if shared.get('status') in {'partial_agreement','closed_agreement'}:
                items.extend({'content':n} for n in shared.get('common',()))
            for item in items:
                node=decode(item['content']);refs=set(references(node))
                # Quantified native operands can own a kind in the domain.
                def domains(n):
                    if isinstance(n,Form):
                        if isinstance(n.domain,Ref) and n.domain.sort=='kind':refs.add(n.domain)
                        for child in n.args:domains(child)
                    elif isinstance(n,Atom):
                        for _,v in n.roles:domains(v)
                domains(node)
                for ref in sorted(refs,key=lambda r:r.name):
                    if grounded(world,ref) or shape(world.seed,ref.name):continue
                    row=add('category',ref.name,u,item['content']);row['subject']=encode(ref)
                    requirements=row.setdefault('requirements',[])
                    for a in atoms(node):
                        spec=world.seed['frames'].get(a.predicate)
                        from .relational import contract
                        relation=contract(world,a) or {}
                        types=role_types(spec) if spec else relation.get('roles',{})
                        for role,expected in types.items():
                            req={'role':role,'expected':expected}
                            if dict(a.roles).get(role)==ref and expected in world.seed['kinds'] and req not in requirements:requirements.append(req)
        # Partial effect knowledge should narrow the next learning question,
        # not mark an open action as a complete lexical lesson. Preserve the
        # source-unit/role association (different senses may share a surface).
        for dep in result.get('consensus',{}).get('operation_dependencies',[]):
            n=needs.get(('action',dep['surface']))
            if n is not None and dep.get('observational_hypotheses'):
                n.setdefault('observed_associations',[]).append({'unit':dep['unit'],'roles':dep['roles'],
                    'hypotheses':dep['observational_hypotheses'],'hypothetical':True})
            if n is None or dep['status']!='partial_operation_reuse':continue
            rehearsal=dep['rehearsal']
            n.setdefault('known_consequences',[]).append({
                'unit':dep['unit'],'roles':dep['roles'],
                'effects':rehearsal['evaluated_effects'],
                'conditional_conclusions':rehearsal['conditional_conclusions'],
                'conditional_relations':rehearsal.get('conditional_relations',[]),
                'model_sources':dep.get('model_sources',[]),'model_units':dep['model_units'],
                'question':rehearsal['question'],'hypothetical':True})
        # The unified source graph owns per-identity relevance. Lexical
        # retrieval may stay deduplicated by surface while every use retains
        # its native participant, role and scope (including unknown senses).
        dependencies=result.get('consensus',{}).get('semantic_dependencies',{})
        for identity in dependencies.get('identities',()):
            for dependency in identity['open_dependencies']:
                kind=dependency['kind'];surface=dependency.get('surface')
                if kind not in {'action','property'} or not isinstance(surface,str):continue
                unit=dependency['unit'];u=result['units'][unit]
                row=add(kind,surface,u,dependency.get('meaning'))
                roles=sorted({r['role'] for r in identity['roles'] if r['unit']==unit and r['meaning']==dependency.get('meaning')})
                use={'reference':identity['reference'],'label':identity['label'],
                     'unit':unit,'roles':roles,'scope':dependency.get('scope',[]),'meaning':dependency.get('meaning')}
                if use not in row.setdefault('identity_uses',[]):row['identity_uses'].append(use)
            category=needs.get(('category',identity['kind']))
            if category is not None:
                for unit in identity['source_units']:
                    use={'reference':identity['reference'],'label':identity['label'],'unit':unit,
                         'roles':sorted({r['role'] for r in identity['roles'] if r['unit']==unit})}
                    if use not in category.setdefault('identity_uses',[]):category['identity_uses'].append(use)
        from .acquisition import construction_targets
        for target in construction_targets(result):
            for source in target['sources']:
                for identity in dependencies.get('identities',()):
                    roles=[role for role in identity['roles'] if role['unit']==source['unit']
                           and role['predicate']==target.get('frame')]
                    if not roles:continue
                    target.setdefault('identity_uses',[]).append({'reference':identity['reference'],
                        'label':identity['label'],'unit':source['unit'],
                        'roles':sorted({r['role'] for r in roles}),
                        'native_paths':[r.get('native_path',[]) for r in roles]})
            needs[('construction',target['surface'],target.get('frame'))]=target
        for n in needs.values():
            # Only narrow the request if each affected source use has some
            # consequence evidence. Otherwise the remaining sense is open.
            known=n.get('known_consequences',[])
            if known and {k['unit'] for k in known}>={s['unit'] for s in n['sources']}:
                n['question']=known[0]['question']
        return sorted(needs.values(),key=lambda n:(-len({s['unit'] for s in n['sources']}),n['sources'][0]['unit'],n['surface'],n['kind']))

    def _identity(self,identity,result):
        rows=result.get('consensus',{}).get('semantic_dependencies',{}).get('identities',())
        if isinstance(identity,dict):identity=decode(identity)
        matches=[row for row in rows if decode(row['reference'])==identity] if isinstance(identity,Ref) else [row for row in rows if isinstance(identity,str) and row['label'].casefold()==identity.casefold()]
        # A label addresses a source individual when one exists; callers can
        # still request its distinct category explicitly with a kind Ref.
        if isinstance(identity,str):
            individuals=[row for row in matches if decode(row['reference']).sort in {'entity','agent'}]
            if individuals:matches=individuals
        if len(matches)!=1:
            raise Gap('ambiguous_continuous_identity' if matches else 'missing_continuous_identity',{'candidates':[row['reference'] for row in matches]})
        return matches[0]

    def learning_needs(self,identity=None):
        """Open native dependencies, optionally restricted to one source identity."""
        result=self.inspect();needs=self._learning_targets(result)
        if identity is None:return needs
        return self._identity_needs(self._identity(identity,result)['reference'],needs)

    @staticmethod
    def _identity_needs(ref,needs):
        selected=[]
        for need in needs:
            uses=[u for u in need.get('identity_uses',()) if u['reference']==ref]
            if not uses:continue
            units={u['unit'] for u in uses}
            selected.append({**need,'identity_uses':uses,'sources':[s for s in need['sources'] if s['unit'] in units]})
        return selected

    def describe(self,identity,*,at=None):
        """Project an entity's retained native graph without requiring closure.

        Scope and unresolved roles remain visible. These source interpretations
        are not promoted into durable facts or executed events.
        """
        if at is not None:
            value=self._prefix(at).describe(identity);value['at_source_unit']=at
            return value
        result=self.inspect();row=self._identity(identity,result)
        reference=decode(row['reference']);world=result['consensus']['working_world']
        history=[]
        for (ref,dimension),versions in world.history.items():
            if ref!=reference:continue
            current={(value,trace) for value,trace in world.values(ref,dimension)}
            for step,value,trace in versions:
                source=world.traces[trace];unit=None
                prefix='hypothetical:consensus:'
                if source.input_id.startswith(prefix) and source.input_id[len(prefix):].isdigit():unit=int(source.input_id[len(prefix):])
                history.append({'dimension':dimension,'value':encode(value),'source_unit':unit,
                                'source':source.text,'current':(value,trace) in current,'trace':trace})
        return {**deepcopy(row),'history':history,'learning_needs':self._identity_needs(row['reference'],self._learning_targets(result)),
                'exhausted':result['consensus']['semantic_dependencies']['exhausted'],
                'support_verified':False,'committed':False}

    def clarifications(self,identity=None,*,final=True,limit=2):
        """Ask about remaining local dependencies when reading pauses or ends."""
        if type(final) is not bool or type(limit) is not int or not 0<=limit<=32:raise Gap('invalid_continuous_clarification_budget')
        if not final or not limit:return []
        result=self.inspect();projection=result['consensus'].get('semantic_dependencies',{})
        identities=[self._identity(identity,result)] if identity is not None else projection.get('identities',())
        needs=self._learning_targets(result);questions=[];seen=set()
        from .reasoning import semantic_key
        agreed={(r['unit'],semantic_key(a)) for r in result['consensus']['units'] for n in r.get('common',()) for a in atoms(decode(n))}
        for row in identities:
            for dependency in row['open_dependencies']:
                key=(dependency['kind'],dependency['unit'],dependency.get('surface'),dependency.get('role'),
                     tuple(dependency.get('span',())),repr(dependency.get('variable')))
                if key in seen:continue
                seen.add(key);surface=dependency.get('surface');role=dependency.get('role')
                need=next((n for n in needs if n['kind']==dependency['kind'] and n['surface']==surface),None)
                if dependency['kind']=='identity':question=f'Which entity does {surface} refer to in this passage?'
                elif dependency['kind']=='role':question=f'What fills the {role} role in this interaction involving {row["label"]}?'
                elif need:question=need['question']
                else:continue
                questions.append({'question':question,'identity':row['reference'],'label':row['label'],
                    'dependency':deepcopy(dependency),'source':result['units'][dependency['unit']]['text'],
                    'known_interactions':[r for r in row['roles'] if r['lexical'] and not r['open'] and (r['unit'],semantic_key(decode(r['meaning']))) in agreed],
                    'committed':False})
                if len(questions)>=limit:return questions
            for need in self._identity_needs(row['reference'],needs):
                key=('category',need['surface'])
                if need['kind']!='category' or key in seen:continue
                seen.add(key);unit=need['sources'][0]['unit']
                questions.append({'question':need['question'],'identity':row['reference'],'label':row['label'],
                    'dependency':{'kind':'category','surface':need['surface'],'unit':unit,'requirements':need.get('requirements',[])},
                    'source':result['units'][unit]['text'],'known_interactions':[r for r in row['roles'] if r['lexical'] and not r['open'] and (r['unit'],semantic_key(decode(r['meaning']))) in agreed],
                    'committed':False})
                if len(questions)>=limit:return questions
        # An uncovered native construction is itself a useful question even
        # when no complete root exists from which to enumerate identities.
        construction_needs=needs if identity is None else self._identity_needs(identities[0]['reference'],needs)
        for need in construction_needs:
            if need['kind']!='construction':continue
            key=('construction',need['surface'],need.get('frame'))
            if key in seen:continue
            seen.add(key);source=need['sources'][0]
            questions.append({'question':need['question'],'identity':identities[0]['reference'] if identity is not None else None,
                'label':need['surface'],'dependency':{'kind':'construction','surface':need['surface'],
                'frame':need.get('frame'),'unit':source['unit'],'span':source.get('span'),
                'requirements':need.get('requirements',[])},'source':source['text'],
                'known_interactions':[],'committed':False})
            if len(questions)>=limit:break
        return questions

    def acquire(self,documents,*,max_rounds=8,max_candidates=64):
        """Seek definitions, descriptions and partial operation models in approved documents.

        One bounded acquisition budget through the existing source learner.
        The input document stays untouched; only validated lessons are journaled.
        """
        e=self._engine
        if e is None:raise Gap('continuous_learning_requires_engine')
        if type(max_rounds) is not int or not 0<=max_rounds<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:raise Gap('invalid_acquisition_budget')
        from .external_learning import acquire_support,document_units
        from .concepts import references
        from .grounding import digest
        document_units(documents);before=self.inspect();needs=self._learning_targets(before)
        targets=[{'kind':'category','id':digest(['continuous_category',n['surface']]),'subject':n['subject'],
                  'requirements':n['requirements'],'targets':n['sources'],'question':n['question']}
                 for n in needs if n['kind']=='category']
        hints={n['surface'] for n in needs if n['kind']=='action'}
        # Native participants, not the question or an expected answer, select
        # relevant documents. Retained open action guards own their roles.
        topics={n['surface'] for n in needs if n['kind']=='category'}
        for n in needs:
            for source in n['sources']:
                if source['meaning'] is not None:
                    topics.update(r.name for r in references(decode(source['meaning'])) if r.sort=='kind')
        topics=sorted(t for t in topics if 0<len(t)<=128)[:32]
        if not max_rounds or not max_candidates or not needs:
            return {'categories':[],'category_attempts':[],'action_definitions':[],
                    'action_attempts':[],'pending_actions':sorted(hints),'descriptions':[],
                    'action_models':[],'description_attempts':[], 'remaining_candidates':max_candidates,
                    'rounds_used':0,'open_needs':needs,'work':before['work'],
                    'certifies_truth':False,'authorizes_action':False}
        acquired=acquire_support(e,documents,topics=topics,max_rounds=max_rounds,
                                 max_candidates=max_candidates,document_targets=targets,action_hints=hints,
                                 construction_hints=[n for n in needs if n['kind']=='construction'])
        after=self.inspect()
        return {'categories':acquired['committed'],'category_attempts':acquired['attempts'],
                'action_definitions':acquired['action_definitions'],'action_attempts':acquired['action_attempts'],
                'pending_actions':acquired['action_targets'],'descriptions':acquired['descriptions'],
                'action_models':acquired['action_models'],'description_attempts':acquired['description_attempts'],
                'document_gaps':acquired['document_gaps'],'remaining_candidates':acquired['remaining_candidates'],
                'rounds_used':acquired['rounds_used'],'open_needs':self._learning_targets(after),'work':after['work'],
                'certifies_truth':False,'authorizes_action':False}

    def read_and_learn(self,documents,*,source_scope='ordinary-reading',replace=False,
                       max_rounds=8,max_candidates=64,acquire_explicit=True):
        """Read approved ordinary documents and accumulate defeasible hypotheses.

        The existing support-scope journal retains raw documents, not learned
        rules. A repeated call extends the collection. Explicit replacement
        revises that collection; drop_support_scope removes its hypotheses.
        Reviewed explicit knowledge has its own existing withdrawal lifecycle.
        """
        e=self._engine
        if e is None:raise Gap('continuous_learning_requires_engine')
        from .external_learning import document_units,_ready
        from .reading_induction import frontier
        _ready(e);document_units(documents)
        if not isinstance(source_scope,str) or not 0<len(source_scope)<=128:raise Gap('invalid_source_scope')
        if type(replace) is not bool or type(acquire_explicit) is not bool:raise Gap('invalid_reading_policy')
        if type(max_rounds) is not int or not 0<=max_rounds<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:raise Gap('invalid_acquisition_budget')
        prior=e.support_scopes.get(source_scope,{})
        if prior and not prior.get('ordinary_reading'):raise Gap('source_scope_policy_conflict')
        if not prior and len(e.support_scopes)>=8:raise Gap('source_scope_budget')
        merged={} if replace else {d['id']:d for d in prior.get('documents',[])}
        for d in documents:
            if d['id'] in merged and d!=merged[d['id']]:raise Gap('retained_source_changed')
            merged[d['id']]=d
        docs=list(merged.values());document_units(docs)
        all_docs=docs+[d for key,row in e.support_scopes.items() if key!=source_scope and row.get('ordinary_reading') for d in row['documents']]
        if len(all_docs)>64 or sum(len(split_units(d['text'])) for d in all_docs)>256 or any(len(split_units(d['text']))>32 for d in all_docs):raise Gap('ordinary_reading_budget')
        row={'scope':source_scope,'documents':docs,'topics':[],'ordinary_reading':True}
        # Reuse the ordinary approved-source acquisition before publishing the
        # observational collection. Neither route treats a story as a rule.
        explicit=self.acquire(docs,max_rounds=max_rounds,max_candidates=max_candidates) if acquire_explicit else None
        if row!=prior:e._append('support_scope',row)
        learned=frontier(e)
        reference_receipt=None
        if self.reference_learning and e.reference_library is not None and self.text:
            reference_receipt=self.learn_references()
        return {'reference_learning':reference_receipt,'source_scope':source_scope,'explicit_acquisition':explicit,'ordinary_reading':learned,
                'open_needs':self.learning_needs(),'certifies_truth':False,'authorizes_action':False}

    def correct_explanation(self,step,document):
        """Review a specific learned action consequence from corrected prose."""
        if self._engine is None:raise Gap('continuous_learning_requires_engine')
        from .external_learning import correct_operation_source
        self._sync_learning()
        receipt=correct_operation_source(self._engine,step,document)
        result=self.inspect()
        return {**receipt,'work':result['work'],'open_needs':self._learning_targets(result)}

    def teach(self,definition,*,correct=False,kind=None):
        """Reviewed lexical equivalence; existing journal owns all learning.

        A novel native operation still requires demonstrations or definition
        machinery, not guessed synonymy. Explicit corrections are opt-in.
        """
        e=self._engine
        if e is None:raise Gap('continuous_learning_requires_engine')
        self._sync_learning()
        if not isinstance(definition,str) or type(correct) is not bool:raise Gap('invalid_lesson')
        match=re.fullmatch(r'\s*([^\W\d_]+)\s+means\s+(to\s+)?([^\W\d_]+)\s*[.!]?\s*',definition,re.I)
        if not match:
            paradigm=re.fullmatch(r'\s*([^\W\d_]+)\s+is\s+(?:the\s+)?past\s+tense\s+of\s+([^\W\d_]+)\s*[.!]?\s*',definition,re.I)
            if not paradigm or kind not in {None,'action'}:raise Gap('explicit_lexical_definition_required')
            lesson=e.learn_definition(definition,correct=correct)
            result=self.inspect()
            return {'revision':self._engine_revision,'lesson':lesson,'work':result['work'],'kind':'action','surface':paradigm[1].casefold()}
        surface,infinitive,known=match.groups();surface=surface.casefold();known=known.casefold()
        possible=set()
        if not infinitive and known in e.seed['properties']:possible.add('property')
        if known in e.w.forms or infinitive:possible.add('action')
        if kind is None:
            if correct:
                prior=({'property'} if surface in e.property_lessons else set())|({'action'} if surface in e.definitions else set())
                if prior:possible&=prior
            if len(possible)>1:
                indicated={n['kind'] for n in self.learning_needs() if n['surface']==surface}
                if indicated:possible&=indicated
            if len(possible)!=1:raise Gap('lexical_definition_kind_open')
            kind=next(iter(possible))
        if kind=='property' and not infinitive and known in e.seed['properties']:
            lesson=e.learn_property(surface,known,correct=correct,_evidence={'kind':'reviewed_reader_definition','text':definition})
        elif kind=='action':lesson=e.learn_definition(definition,correct=correct)
        else:raise Gap('invalid_lexical_definition_kind')
        result=self.inspect()
        return {'revision':self._engine_revision,'lesson':lesson,'work':result['work'], 'kind':kind,'surface':surface}

    def _save_source(self,text):
        if not isinstance(text,str):raise Gap('invalid_continuous_source')
        units=split_units(text)
        if len(units)>32:raise Gap('continuous_unit_budget')
        if any(len(unit)>4096 for unit in units):raise Gap('input_size')
        if self.source_id is not None:
            saved=self._engine.save_reading_source(self.source_id,text,expected_revision=self._source_revision)
            self._source_revision=saved['revision']
        self.text=text

    def learn_references(self,*,max_lookups=32,max_candidates=64,max_rounds=6):
        """Resume bounded autonomous acquisition from an approved local index."""
        if self._engine is None or self._engine.reference_library is None:
            raise Gap('reference_library_not_configured')
        from .reference_learning import learn
        self.last_reference_learning=learn(self,self._engine.reference_library,max_lookups=max_lookups,
                                          max_candidates=max_candidates,max_rounds=max_rounds)
        return self.last_reference_learning

    def _auto_reference_learning(self,result,observed_after=()):
        if self.reference_learning and self._engine is not None and self._engine.reference_library is not None and self.text:
            self.learn_references()
            result=self.inspect(observed_after=observed_after)
            result={**result,'reference_learning':self.last_reference_learning}
        elif not self.text:self.last_reference_learning=None
        return result

    def append(self,text,*,observed_after=()):
        rebased=self._sync_learning()
        self._save_source(self.text+(' ' if self.text else '')+text)
        result=self.inspect(observed_after=observed_after)
        if rebased:result['work']['knowledge_rebased']=True
        return self._auto_reference_learning(result,observed_after)

    def replace(self,text):
        """Revise the source while retaining reviewed knowledge and journal history."""
        revision=self._source_revision
        self._sync_learning()
        if self.source_id is not None and self._source_revision!=revision:raise Gap('stale_reading_source')
        self._save_source(text)
        return self._auto_reference_learning(self.inspect())

    def withdraw(self):
        """Withdraw this reading source without withdrawing independent lessons."""
        return self.replace('')

    def _prefix(self,at):
        """Read a source prefix in the same native layer, with no future context."""
        self._sync_learning();units=split_units(self.text)
        if type(at) is not int or not 0<=at<len(units):raise Gap('continuous_source_unit_out_of_range')
        reader=ContinuousMeaning(self.base,**self._profile)
        reader._source_namespace=self._source_namespace
        if self._engine is not None and any(row.get('ordinary_reading') for row in self._engine.support_scopes.values()):
            from .reading_induction import frontier
            reader._approved_reading_frontier=frontier(self._engine)
        elif hasattr(self,'_approved_reading_frontier'):
            reader._approved_reading_frontier=self._approved_reading_frontier
        reader.append(' '.join(units[:at+1]))
        return reader

    def ask(self,question,*,mode="strict",at=None):
        """Ask the same episode's native proof views without admitting a question.

        The closed view is conditional on source interpretation, not verified
        external truth. An open binding or a larger working answer must never
        silently inherit the closed view's confidence. No text realization,
        permanent learning or chronological question answering is implied.
        """
        if at is not None:
            answer=self._prefix(at).ask(question,mode=mode);answer['at_source_unit']=at
            return answer
        if not self.unified or self.base.chronological:raise Gap('continuous_question_requires_descriptive_unification')
        if not isinstance(question,str) or not question.rstrip().endswith('?'):raise Gap('continuous_question_force')
        if mode not in {'strict','conversational'}:raise ValueError('continuous_question_mode')
        result=self.inspect()
        answer=self._ask_agreed(question,result)
        if mode=='conversational' and answer['status']=='unknown':
            preferred=self._ask_probable(question,result,answer)
            if preferred['status']!='unknown':return preferred
            if answer.get('query_meaning') is not None:
                partial=self._partial_native_answer(decode(answer['query_meaning']),result)
                if partial:return {**partial,'question':question,**{key:answer[key] for key in ('query_interpretation','query_perspective') if key in answer}}
            return preferred
        return answer

    def converse(self,question,*,at=None):
        """Ordinary descriptive conversation; preserve conditional answers."""
        return self.ask(question,mode='conversational',at=at)

    def ask_meaning(self,node,*,mode='conversational',at=None):
        """Query the same episode using a native term, without a language adapter.

        No query modifies source or knowledge.
        """
        if at is not None:
            answer=self._prefix(at).ask_meaning(node,mode=mode);answer['at_source_unit']=at
            return answer
        if not self.unified or self.base.chronological:raise Gap('continuous_question_requires_descriptive_unification')
        if not isinstance(node,(Atom,Form)) or mode not in {'strict','conversational'}:raise ValueError('continuous_native_question')
        return self._ask_meaning(node,self.inspect(),mode)

    def _source_example_answer(self,node,result):
        """Expose an explicit example without promoting it to a class rule.

        Illustrations preserve their category, examples and modal governor.
        An unresolved interaction containing an example only supplies related
        evidence: its role relation cannot answer a classification question.
        """
        from .model import Var
        from .reasoning import match,free_vars
        query=node;query_modal=None
        if isinstance(query,Atom) and query.predicate=='modal_unspecified':
            fields=dict(query.roles)
            if fields.get('negated'):return None
            query=fields.get('content');query_modal=fields.get('form')
        if not isinstance(query,Atom) or query.predicate!='isa':return None
        fields=dict(query.roles);category=fields.get('kind');member=fields.get('subject')
        if not isinstance(category,Ref) or category.sort!='kind' or not isinstance(member,(Ref,Var)):return None
        world=result['consensus']['working_world'];sources=[];bindings=[];related=[]
        def roots(value,path=(),governors=()):
            if isinstance(value,Form) and value.op in {'and','contrast'}:
                for i,child in enumerate(value.args):yield from roots(child,(*path,'args',i),governors)
            elif isinstance(value,Atom) and value.predicate=='qualified' and dict(value.roles).get('occurrence') is False:
                yield from roots(dict(value.roles)['content'],(*path,'roles','content'),governors)
            elif isinstance(value,Atom) and value.predicate=='modal_unspecified':
                if not dict(value.roles).get('negated'):
                    yield from roots(dict(value.roles).get('content'),(*path,'roles','content'),(*governors,value))
            else:yield value,path,governors
        def examples(value,path=()):
            if isinstance(value,Form) and value.op=='and':
                for i,child in enumerate(value.args):yield from examples(child,(*path,'args',i))
            elif isinstance(value,Atom) and value.predicate=='illustration':
                example=dict(value.roles).get('subject')
                if isinstance(example,(Ref,Atom)) and not free_vars(example):yield example,path
        retained={r['unit']:r for r in result['consensus']['units']}
        for unit in result['units']:
            review=retained.get(unit['index'],{})
            if review.get('status')=='type_conflict':continue
            keep=review.get('retained_interpretations')
            for item in unit['alternatives']:
                if item['provider']!='native_graph' or item.get('scope_open') or item.get('occurrence'):continue
                if keep is not None and not any(item['content']==r['meaning'] and item.get('bindings',[])==r['bindings'] for r in keep):continue
                for value,path,governors in roots(decode(item['content'])):
                    direct=isinstance(value,Atom) and value.predicate=='illustrated'
                    if direct:head=dict(value.roles).get('subject');illustration=value
                    elif isinstance(value,Atom) and value.predicate=='unresolved_action':
                        roles=dict(value.roles);head=roles.get('subject');illustration=roles.get('object')
                        if not isinstance(illustration,Atom) or illustration.predicate!='illustrated':continue
                    else:continue
                    if not isinstance(head,Ref) or head.sort!='kind':continue
                    nominal_open=False
                    if head!=category:
                        # A regular number-form resemblance is a retrieval
                        # dependency only; it never merges concept identities.
                        if direct or Grounder(world).singular(head.name)!=category.name:continue
                        nominal_open=True
                    for example,example_path in examples(dict(illustration.roles).get('examples')):
                        bound=match(member,example,projection=True)
                        if bound is None:continue
                        row={'unit':unit['index'],'source':unit['text'],'root':item['content'],
                            'meaning':encode(value),'native_path':list(path),'example':encode(example),
                            'example_path':list(example_path),'category':encode(head),
                            'governors':[encode(g) for g in governors],'interpretation_bindings':item.get('bindings',[]),
                            'lexical':item.get('lexical',False),'scope_open':False,'deferred':item.get('deferred',()),
                            'interpretation_requirements':[{'reason':'illustration_is_not_classification','meaning':encode(illustration),'conditional':True}]}
                        if query_modal is not None or governors:
                            row['interpretation_requirements'].append({'reason':'source_modal_comparison_open',
                                'query_modifier':query_modal,'source_modifiers':[dict(g.roles).get('form') for g in governors],'conditional':True})
                        if nominal_open:row['interpretation_requirements'].append({'reason':'category_number_form_open','query_category':encode(category),'source_category':encode(head),'conditional':True})
                        if not direct or query_modal is None:
                            row['interpretation_requirements'].append({'reason':'source_classification_unresolved' if direct else 'source_relation_unresolved','meaning':encode(value),'conditional':True})
                            if row not in related:related.append(row)
                            continue
                        if row not in sources:sources.append(row)
                        values={v.name:encode(vv) for v,vv in bound.items()}
                        if values not in bindings:bindings.append(values)
        if not sources:
            if related:return {'question':encode(node),'status':'unknown','evidence_level':'open',
                'reason':'source_relation_unresolved' if any(r['reason']=='source_relation_unresolved' for s in related for r in s['interpretation_requirements']) else 'source_classification_unresolved','related_source_descriptions':related,
                'source_units':sorted({r['unit'] for r in related}),'matches_description':None,
                'support_verified':False,'committed':False}
            return None
        restrictions=[r for s in sources for r in s['interpretation_requirements']]
        return {'question':encode(node),'status':'partial_description','evidence_level':'source_description',
            'reason':'source_examples_with_unresolved_classification','bindings':bindings,
            'binding_references':world.describe_bindings(bindings),'source_interpretations':sources,
            'source_units':sorted({r['unit'] for r in sources}),'source_restrictions':restrictions,
            'answer_scope':'source_examples','matches_description':None,'ambiguous':True,
            'identity_resolved':False,'conditional_on_interpretation':True,'unresolved_meaning':True,
            'reference_dependencies':[],'support_verified':False,'committed':False}

    def _partial_native_answer(self,node,result):
        """Read owned roles and scoped parts from a native source description.

        Structural projection is not entailment. Only positive independent
        conjunction parts are exposed; every other scope must match exactly.
        Unqueried open roles do not erase an explicitly supplied participant.
        """
        from .language import unresolved
        from .reasoning import free_vars,match,semantic_key,negate
        from .concept_frontier import positive
        def role_content(value,requirements):
            if isinstance(value,Atom):
                roles=dict(value.roles)
                if value.predicate=='unresolved_fragment' and roles.get('reason') in {'source_role_unbound','possession_or_perfect'} and isinstance(roles.get('content'),(Atom,Form)):
                    requirements.append({'reason':roles['reason'],'surface':roles.get('surface'),'meaning':encode(value)})
                    return role_content(roles['content'],requirements)
                return Atom(value.predicate,tuple((r,role_content(v,requirements)) for r,v in value.roles))
            if isinstance(value,Form):return Form(value.op,tuple(role_content(v,requirements) for v in value.args),value.var,role_content(value.domain,requirements))
            return value
        def owned_parts(value,path=()):
            if isinstance(value,Form) and value.op in {'and','contrast','because','means','after'}:
                for i,child in enumerate(value.args):yield from owned_parts(child,(*path,'args',i))
                return
            if isinstance(value,Form) and value.op in {'before','purpose'}:
                yield value,path
                yield from owned_parts(value.args[0],(*path,'args',0));return
            if isinstance(value,Form) and value.op in {'generic','while'}:
                # A partial source answer may expose this matrix while its
                # generic/temporal condition stays attached below. This is
                # not an unconditional proposition or a fact projection.
                yield value,path
                yield from owned_parts(value.args[0],(*path,'args',0));return
            if isinstance(value,Atom) and value.predicate=='qualified':
                roles=dict(value.roles)
                if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
                    yield from owned_parts(roles['content'],(*path,'roles','content'));return
            yield value,path
            if isinstance(value,Form) and value.op=='past' and len(value.args)==1:
                # Preserve tense on each independently owned conjunct. Every
                # other governor stays in its native tree, including unknown
                # predicate modifiers, conditionals, quotation and modality.
                children=list(owned_parts(value.args[0],(*path,'args',0)))
                if len(children)>1:
                    for child,child_path in children:yield Form('past',(child,)),child_path
        def source_scope(original,path):
            requirements=[];value=original
            for i in range(0,len(path),2):
                section,key=path[i:i+2]
                if section=='args' and isinstance(value,Form):
                    if value.op=='generic':
                        requirements.append({'reason':'source_generic_description','meaning':encode(value),
                                             'native_path':list(path[:i]),'conditional':True})
                    elif value.op=='while' and key==0:
                        requirements.append({'reason':'source_temporal_condition','operator':'while',
                            'condition':encode(value.args[1]),'meaning':encode(value),
                            'native_path':list(path[:i]),'conditional':True})
                    value=value.args[key]
                elif section=='roles' and isinstance(value,Atom):value=dict(value.roles)[key]
                else:break
            return requirements
        def reference_slots(value,path=()):
            if isinstance(value,Ref) and value.sort in {'entity','agent','kind'}:yield path,value
            elif isinstance(value,Atom):
                for role,child in value.roles:
                    if role not in {'kind','dimension','value'}:yield from reference_slots(child,(*path,'roles',role))
            elif isinstance(value,Form):
                for i,child in enumerate(value.args):yield from reference_slots(child,(*path,'args',i))
        def surface_alignment(wanted,actual,links,requirements,path=()):
            # Regular inflection only relates two unresolved surface labels.
            # It never assigns a frame, closes a meaning, or edits evidence.
            from .model import Var
            if isinstance(wanted,Var):return actual
            if isinstance(actual,Atom):
                fields=dict(actual.roles)
                if actual.predicate=='state_restriction' and isinstance(wanted,Ref) and wanted.sort=='entity':
                    from .relational import description_bearer
                    head=description_bearer(result['consensus']['working_world'],actual)
                    if head==wanted and head in result['consensus']['working_world'].entities:
                        requirements.append({'reason':'source_bearer_restriction','native_path':list(path),
                            'meaning':encode(actual),'reference':encode(head),'conditional':True})
                        return wanted
                if actual.predicate in {'illustrated','restricted'} and isinstance(fields.get('subject'),(Ref,Atom)):
                    local_links=[];local_requirements=[]
                    value=surface_alignment(wanted,fields['subject'],local_links,local_requirements,(*path,'roles','subject'))
                    if match(wanted,value,projection=True) is not None:
                        links.extend(local_links);requirements.extend(local_requirements)
                        requirements.append({'reason':'source_nominal_description','native_path':list(path),
                            'meaning':encode(actual),'conditional':True})
                        return value
                if actual.predicate=='collection' and isinstance(fields.get('content'),Form) and fields['content'].op=='and':
                    for index,member in enumerate(fields['content'].args):
                        if not isinstance(member,Atom) or member.predicate!='member':continue
                        local_links=[];local_requirements=[]
                        value=surface_alignment(wanted,dict(member.roles)['subject'],local_links,local_requirements,
                                                (*path,'roles','content','args',index,'roles','subject'))
                        if match(wanted,value,projection=True) is None:continue
                        links.extend(local_links);requirements.extend(local_requirements)
                        requirements.append({'reason':'collection_operand_membership','native_path':list(path),
                            'meaning':encode(actual),'member':encode(dict(member.roles)['subject']),
                            'distributivity_resolved':False,'conditional':True})
                        return value
                if actual.predicate=='unresolved_fragment' and fields.get('reason') in {'spatial_attachment_ambiguous','situation_place_description_open'}:
                    for branch in ('content','alternative'):
                        if not isinstance(fields.get(branch),(Atom,Form)):continue
                        local_links=[];local_requirements=[]
                        value=surface_alignment(wanted,fields[branch],local_links,local_requirements,(*path,'roles',branch))
                        if match(wanted,value,projection=True) is None:continue
                        links.extend(local_links);requirements.extend(local_requirements)
                        requirements.append({'reason':fields['reason'],'native_path':list(path),
                            'surface':fields.get('surface'),'meaning':encode(actual),
                            'assumed_attachment':branch,'conditional':True})
                        return value
                # A single counted participant can match its category in a
                # conditional description. Never generalize a collective of
                # two or more participants to one capable individual.
                if (actual.predicate=='measured_group' and isinstance(wanted,Ref)
                        and wanted==fields.get('group') and fields.get('count')==Number(1)):
                    requirements.append({'reason':'source_single_participant','native_path':list(path),
                        'meaning':encode(actual),'conditional':True})
                    return wanted
                if actual.predicate=='located' and isinstance(fields.get('subject'),(Ref,Atom)):
                    local_links=[];local_requirements=[]
                    value=surface_alignment(wanted,fields['subject'],local_links,local_requirements,(*path,'roles','subject'))
                    if match(wanted,value,projection=True) is not None:
                        links.extend(local_links);requirements.extend(local_requirements)
                        requirements.append({'reason':'source_location_restriction','native_path':list(path),
                            'meaning':encode(actual),'conditional':True})
                        return value
            if isinstance(wanted,Atom) and isinstance(actual,Atom) and wanted.predicate==actual.predicate:
                w=dict(wanted.roles);a=dict(actual.roles)
                if (wanted.predicate=='unresolved_fragment'
                        and w.get('reason')==a.get('reason')=='predicate_phrase_modifier_scope'
                        and isinstance(w.get('surface'),str) and isinstance(a.get('surface'),str)):
                    query_words=w['surface'].casefold().split();source_words=a['surface'].casefold().split()
                    if query_words and len(source_words)>len(query_words) and source_words[-len(query_words):]==query_words:
                        # The same explicit modifier head identifies related
                        # source content, but its extra qualification remains
                        # an unresolved comparison, never an entailment.
                        requirements.append({'reason':'source_qualifier_comparison_open','native_path':list(path),
                            'query_modifier':w['surface'],'source_modifier':a['surface'],
                            'meaning':encode(actual),'conditional':True})
                        a['surface']=w['surface']
                if wanted.predicate=='unresolved_action' and isinstance(w.get('surface'),str) and isinstance(a.get('surface'),str):
                    from .acquisition import surface_relation
                    relation=surface_relation(result['consensus']['working_world'],w['surface'],a['surface'],extended=True)
                    if relation and relation['relation']!='exact_surface':
                        links.append({'query_surface':w['surface'],'source_surface':a['surface'],**relation})
                        a['surface']=w['surface']
                return atom(actual.predicate,**{k:surface_alignment(w[k],v,links,requirements,(*path,'roles',k)) if k in w else v for k,v in a.items()})
            if isinstance(wanted,Form) and isinstance(actual,Form) and wanted.op==actual.op and len(wanted.args)==len(actual.args):
                return Form(actual.op,tuple(surface_alignment(w,a,links,requirements,(*path,'args',i)) for i,(w,a) in enumerate(zip(wanted.args,actual.args))),actual.var,actual.domain)
            return actual
        opposite=Form('past',(negate(node.args[0]),)) if isinstance(node,Form) and node.op=='past' and len(node.args)==1 else negate(node)
        answers={};opposed={};sources=[];path_domains={}
        consensus_rows={row['unit']:row for row in result['consensus']['units']}
        for unit in result['units']:
            reviewed=consensus_rows.get(unit['index'],{})
            if reviewed.get('status')=='type_conflict':continue
            retained=reviewed.get('retained_interpretations')
            items=[item for item in unit['alternatives'] if item['provider']=='native_graph'
                   and (retained is None or any(item['content']==r['meaning'] and item.get('bindings',[])==r['bindings'] for r in retained))]
            # Build identity domains before considering the question. Matching
            # one branch cannot turn a source ambiguity into an identified
            # bearer merely because the other branch does not answer it.
            for item in items:
                if item.get('scope_open') or item.get('occurrence'):continue
                original=decode(item['content'])
                if not item.get('lexical') and not unresolved(original):continue
                for root,path in owned_parts(original):
                    for slot,ref in reference_slots(root):
                        path_domains.setdefault((unit['index'],path,slot),set()).add(ref)
            for item in items:
                if item['provider']!='native_graph' or item.get('scope_open') or item.get('occurrence'):continue
                original=decode(item['content']);source_open=unresolved(original) or bool(free_vars(original))
                if not item.get('lexical') and not unresolved(original):continue
                for root,path in owned_parts(original):
                    requirements=source_scope(original,path)
                    scoped_projection=root!=original and (source_open or requirements or isinstance(root,Form) and root.op=='past')
                    if not unresolved(root) and not free_vars(root) and not scoped_projection:continue
                    content=role_content(root,requirements)
                    for pattern,destination,polarity in ((node,answers,'matching'),(opposite,opposed,'opposing')):
                        lexical_dependencies=[];local_requirements=list(requirements)
                        aligned=surface_alignment(pattern,content,lexical_dependencies,local_requirements)
                        bound=match(pattern,aligned,projection=True)
                        if bound is None or any(free_vars(value) for value in bound.values()):continue
                        values={v.name:encode(value) for v,value in bound.items()}
                        key=tuple(sorted((v.name,semantic_key(value)) for v,value in bound.items()))
                        destination[key]=values
                        evidence={'unit':unit['index'],'source':unit['text'],'meaning':encode(root),
                                  'root':item['content'],'native_path':list(path),'bindings':values,'lexical':item.get('lexical',False),
                                  'interpretation_bindings':item.get('bindings',[]),'deferred':item.get('deferred',()),
                                  'scope_open':item.get('scope_open',False),'lexical_dependencies':lexical_dependencies,
                                  'interpretation_requirements':local_requirements,'description_polarity':polarity}
                        if evidence not in sources:sources.append(evidence)
        if not answers and (not opposed or free_vars(node)):return self._source_example_answer(node,result)
        conflicts=set(answers)&set(opposed)
        used={s['unit'] for s in sources}
        domains=[d for d in result['consensus'].get('semantic_dependencies',{}).get('reference_domains',()) if d['unit'] in used]
        used_paths={(s['unit'],tuple(s['native_path'])) for s in sources}
        for (unit,path,slot),refs in path_domains.items():
            if len(refs)<2 or (unit,path) not in used_paths:continue
            domains.append({'unit':unit,'native_path':list(path),'role_path':list(slot),
                'candidates':[encode(ref) for ref in sorted(refs,key=repr)],'status':'ambiguous',
                'basis':'retained_source_interpretations','asserted':False})
        identity_open=any(d['status']=='ambiguous' for d in domains)
        attachment_open=any(d.get('reason')=='spatial_attachment_ambiguous' for s in sources for d in s['interpretation_requirements'])
        restrictions=[d for s in sources for d in s['interpretation_requirements'] if d.get('conditional')]
        qualifier_open=any(d['reason']=='source_qualifier_comparison_open' for d in restrictions)
        collection_open=any(d['reason']=='collection_operand_membership' for d in restrictions)
        described_participant=any(d['reason']=='source_single_participant' for d in restrictions)
        meaning_open=any(unresolved(decode(s['root'])) or bool(free_vars(decode(s['root']))) for s in sources)
        contested={polarity:{s['unit'] for s in sources if s['description_polarity']==polarity and
                    tuple(sorted((name,semantic_key(decode(value))) for name,value in s['bindings'].items())) in conflicts}
                   for polarity in ('matching','opposing')}
        independent_conflict=bool(conflicts) and not identity_open and contested['matching'].isdisjoint(contested['opposing'])
        reason=('opposed_owned_descriptions' if independent_conflict else 'competing_source_interpretations' if conflicts else 'opposing_owned_description' if not answers
                else 'qualified_source_description' if restrictions
                else 'owned_roles_of_unresolved_meaning' if meaning_open else 'owned_scoped_source_description')
        return {'question':encode(node),'status':'conflict' if independent_conflict else 'partial_description','evidence_level':'source_description',
                'reason':reason,
                'bindings':list(answers.values()),'opposing_bindings':list(opposed.values()),
                'binding_references':result['consensus']['working_world'].describe_bindings(list(answers.values())),
                'source_units':sorted({s['unit'] for s in sources}),'source_interpretations':sources,
                'ambiguous':len(answers)>1 or identity_open or attachment_open or qualifier_open or collection_open or bool(conflicts),'identity_resolved':not (identity_open or described_participant),
                'source_restrictions':restrictions,'answer_scope':'qualified_source' if restrictions else 'owned_source',
                'reference_dependencies':domains,'conditional_on_interpretation':True,'unresolved_meaning':meaning_open,
                'matches_description':None if conflicts or qualifier_open or collection_open else bool(answers),'conflicting_descriptions':bool(conflicts),
                'conflict_conditional_on_interpretation':bool(conflicts) and not independent_conflict,
                'support_verified':False,'committed':False}

    def _ask_meaning(self,node,result,mode):
        view=result['consensus'];envelope={'question':encode(node),'support_verified':False,'committed':False}
        a=view['working_world'].ask(node);b=view['closed_world'].ask(node)
        if a['status']=='conflict':return {**envelope,'status':'conflict','evidence_level':'disputed','native_answer':a}
        if a['status'] in {'supported','denied'} and a.get('proof_verified'):
            from .grounding import digest
            stable=b.get('proof_verified') and a['status']==b['status'] and {digest(x) for x in a.get('bindings',[])}=={digest(x) for x in b.get('bindings',[])}
            return {**envelope,'status':a['status'],'evidence_level':'closed_agreement' if stable else 'partial_agreement','native_answer':b if stable else a}
        baseline={**envelope,'status':'unknown','evidence_level':'open','reason':'no_native_proof','native_answer':a}
        if mode=='conversational':
            preferred=self._ask_probable(node,result,baseline)
            return (self._partial_native_answer(node,result) or preferred) if preferred['status']=='unknown' else preferred
        return baseline

    def _descriptive_query(self,node):
        """Map an anonymous past-role inquiry to narrated native past scope.

        A descriptive reader owns source propositions, not executed events.
        Explicit native event queries are not passed through this projection.
        """
        from .model import Var
        from .reasoning import free_vars
        from .language import unresolved
        def answer_role(value):
            if isinstance(value,Var) and value.name=='answer':return Var(value.name,'any')
            if isinstance(value,Atom):return Atom(value.predicate,tuple((k,answer_role(v)) for k,v in value.roles))
            if isinstance(value,Form):return Form(value.op,tuple(answer_role(v) for v in value.args),value.var,value.domain)
            return value
        if unresolved(node):node=answer_role(node)
        if self.base.chronological or not isinstance(node,Atom) or node.predicate!='situation':return node
        roles=dict(node.roles);content=roles.get('content')
        if (set(roles)=={'content','id','mode'} and roles['mode']=='occurrence'
                and roles['id']==Var('@situation','any') and isinstance(content,Atom)
                and len(free_vars(content))==1 and next(iter(free_vars(content))).name=='answer'):
            return Form('past',(content,))
        if (set(roles)=={'content','id','mode'} and roles['mode']==Var('@mode','text')
                and roles['id']==Var('@situation','any') and isinstance(content,Atom) and unresolved(content)
                and len(free_vars(content))==1 and next(iter(free_vars(content))).name=='answer'):
            return content
        return node

    def _query_inventory(self,trial,view,result):
        """Derive query vocabulary from the same source graph, without facts."""
        from .meaning_graph import query_concepts
        from .model import Number
        trial._query_concepts=query_concepts(trial,view['units'],result['units'])
        slots={}
        for unit in result['units']:
            for item in unit['alternatives']:
                if item['provider']!='native_graph':continue
                for term in atoms(decode(item['content'])):
                    roles=dict(term.roles)
                    if term.predicate in {'state','unresolved_property'} and isinstance(roles.get('value'),Number):
                        label=roles.get('dimension' if term.predicate=='state' else 'surface')
                        if isinstance(label,str):slots.setdefault(label,set()).add(term.predicate)
        trial._query_property_slots=slots
        # The native source decoder explicitly recorded this generic
        # participant in a functional/instructional construction. Reuse that
        # source perspective only for a question with no actual addressee;
        # generic person is never an identity claim about the reader.
        def generic_owner(node,person):
            if isinstance(node,Form):
                if node.op in {'and','contrast','because','means','after','before'}:
                    return any(generic_owner(n,person) for n in node.args)
                if node.op in {'possible','capable','obligatory','request','generic'}:
                    return generic_owner(node.args[0],person)
                if node.op=='purpose':return generic_owner(node.args[0],person)
            if isinstance(node,Atom):
                fields=dict(node.roles)
                if node.predicate=='qualified' and fields.get('occurrence') is False:
                    return generic_owner(fields['content'],person)
                if node.predicate in {'facilitate','function','prerequisite'}:
                    return any(value==person for a in atoms(node) for role,value in a.roles
                               if role in {'subject','owner','recipient'})
            return False
        trial._query_generic_units=[]
        if trial.addressee is None:
            reviews={row['unit']:row for row in view['units']}
            person=Ref('person','kind')
            for unit in result['units']:
                review=reviews.get(unit['index'],{})
                if review.get('status')=='type_conflict':continue
                retained=review.get('retained_interpretations')
                for item in unit['alternatives']:
                    if item['provider']!='native_graph' or item.get('scope_open') or item.get('occurrence'):continue
                    if encode(person) not in item.get('generic_participants',()):continue
                    if retained is not None and not any(item['content']==r['meaning'] and item.get('bindings',[])==r['bindings'] for r in retained):continue
                    if generic_owner(decode(item['content']),person):
                        trial._query_generic_units.append(unit['index']);break
            if trial._query_generic_units:trial.generic_addressee=True

    def _ask_agreed(self,question,result):
        from .grounding import digest, resolve
        from .language import unresolved
        from .meaning_graph import mention_refs
        view=result['consensus'];working=view['working_world'];closed=view['closed_world']
        envelope={'question':question,'support_verified':False,'committed':False}
        def unknown(reason,**detail):return {**envelope,'status':'unknown','evidence_level':'open','reason':reason,**detail}
        tokens=Grounder(working).tokens(question)
        pronouns=[str(t).casefold() for t in tokens if str(t).casefold() in {'it','he','she','him','her','they','them','this','these','those'}]
        trial=working.fork();trial.diagnostics=False;trial.input_id='query:continuous:'+digest(question);trial.holes.clear();trial.interpretation_refs.clear();trial.confirmations={}
        self._query_inventory(trial,view,result)
        if trial._query_generic_units and any(str(t).casefold() in {'you','your'} for t in tokens):
            envelope['query_perspective']={'kind':'generic_source_participant','reference':encode(Ref('person','kind')),
                'source_units':trial._query_generic_units,'identifies_reader':False,'conditional_on_interpretation':True}
        binding_open=False;referent=None
        if pronouns and self.situated and set(pronouns)<={'he','she','him','her'}:
            # Resolve the question's personal reference in the same native
            # domain. Unknown categories remain alternatives; an unrelated
            # unfinished source is not itself a reference ambiguity.
            candidates=working.candidates(expected='living thing')
            if len(candidates)!=1:
                return unknown('clarify_reference',candidates=[encode(r) for r,_,_ in candidates])
            referent=candidates[0][0]
            binding_open=working.entities[referent].provisional or candidates[0][2] is not True
            trial.focus=None
        elif pronouns:
            # Every viable path must own the same antecedent. Do not use
            # recency to choose among alternative referents or cross holes.
            if set(pronouns)!={'it'}:return unknown('reference_form_open')
            graph=result['graph'];paths=graph['ranked']+graph['pending_hypotheses'];count=len(result['units'])
            if graph['exhausted'] or not paths or any(len(p['choices'])!=count for p in paths) or any(u['graph_exhausted'] for u in result['units']):return unknown('reference_continuity_open')
            candidates=[]
            for path in paths:
                refs={r for c in path['choices'] if c.lexical and not c.scope_open for r in mention_refs(c) if working.compatibility(r,'person') is not True}
                candidates.append(refs)
            union=set().union(*candidates)
            if len(union)!=1 or any(refs!=union for refs in candidates):return unknown('clarify_reference',candidates=[encode(r) for r in sorted(union,key=repr)])
            referent=next(iter(union))
            if referent.sort not in ({'kind','entity'} if self.situated else {'kind'}):return unknown('reference_sort_open',candidates=[encode(referent)])
            binding_open=not any(row['closed'] and all(referent in mention_refs(p['choices'][i]) for p in paths) for i,row in enumerate(view['units']))
            trial.focus=referent
        try:
            node,occ=Grounder(trial).decode(question,True);node=resolve(trial,node,occurrence=occ)
            if self.situated:
                from .meaning_graph import situated_query
                node=situated_query(trial,question,node)
            projected=self._descriptive_query(node)
            if projected!=node:envelope['query_interpretation']='narrated_occurrence' if isinstance(projected,Form) and projected.op=='past' else 'source_description'
            node=projected
            if occ or not trial.same_identity_registry(working):return unknown('query_meaning_open')
            if unresolved(node):return unknown('query_meaning_open',query_meaning=encode(node))
            a=working.ask(node);b=closed.ask(node)
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:return unknown('query_meaning_open',detail=str(exc))
        def comparable(answer):return answer['status'],{digest(x) for x in answer.get('bindings',[])}
        if a['status']=='conflict':return {**envelope,'status':'conflict','evidence_level':'disputed','native_answer':a}
        if a['status'] not in {'supported','denied'} or not a.get('proof_verified'):return unknown('no_native_proof',native_answer=a,query_meaning=encode(node))
        stable=not binding_open and b.get('proof_verified') and comparable(a)==comparable(b)
        answer=b if stable else a
        # Native proof traces identify the actual source claims used. Nominal
        # convergence is a separate interpretation dependency: expose the
        # later source units that licensed those claims, not unrelated context.
        used=set()
        prefix='hypothetical:consensus:'
        for tr in answer.get('trace',{}).values():
            source=tr.get('input','')
            if isinstance(source,str) and source.startswith(prefix) and source[len(prefix):].isdigit():
                used.add(int(source[len(prefix):]))
        dependencies=[d for d in view.get('concept_dependencies',()) if d['unit'] in used]
        return {**envelope,'status':a['status'],'evidence_level':'closed_agreement' if stable else 'partial_agreement',
                'referent':encode(referent),'native_answer':answer,
                'source_units':sorted(used),'grounding_dependencies':dependencies}

    def _ask_probable(self,question,result,baseline):
        """Evaluate the same question in separate ranked native worlds.

        Relative weights are a heuristic over retained hypotheses, never
        calibrated probabilities. Unknown alternatives retain their mass.
        No question can supply evidence to the interpretation it tests.
        """
        from .grounding import digest, resolve
        from .language import unresolved
        from .meaning_graph import pragmatic_source_paths, discourse_weights, fork_graph, interpreted_answer, shared_native_term, _owned_open_matrix
        from .reasoning import semantic_key
        base=result.get('scene_base',self.base)
        graph=result['graph'];count=len(result['units'])
        exhausted=graph['exhausted'] or any(u['graph_exhausted'] for u in result['units'])
        consensus=result['consensus']
        paths=[] if exhausted else pragmatic_source_paths(graph,count,consensus,limit=min(16,self.limit))
        def local_source_answer():
            # A hole elsewhere in the passage does not erase an independently
            # owned meaning. Reuse the same source consensus and native query
            # decoder; keep this as a structural readout, not a verified fact.
            if baseline.get('status')!='unknown':return baseline
            from .meaning_graph import local_interpretation,contextual_readout
            if isinstance(question,(Atom,Form)):
                value=contextual_readout(consensus['working_world'],question,consensus,result['units'])
                if value:return {**value,'question':encode(question)}
                return self._partial_native_answer(question,result) or baseline
            from .language import PRONOUN
            working=consensus['working_world'];trial=working.fork();trial.diagnostics=False
            if any(str(t).casefold() in PRONOUN|{'this','these','those','my','your','his','its','our','their'} for t in Grounder(trial).tokens(question)):return baseline
            self._query_inventory(trial,consensus,result)
            try:
                node,occ=Grounder(trial).decode(question,True);node=resolve(trial,node,occurrence=occ)
                if self.situated:
                    from .meaning_graph import situated_query
                    node=situated_query(trial,question,node)
                node=self._descriptive_query(node)
                if occ or not trial.same_identity_registry(working):return baseline
                partial=self._partial_native_answer(node,result)
                value=local_interpretation(working,node,consensus,result['units'])
                if value:return {**value,'question':question,**{key:baseline[key] for key in ('query_perspective',) if key in baseline}}
                # The provisional group is addressable only through an explicit
                # definite source reference, never through a generic kind query.
                words=[str(t).casefold() for t in Grounder(trial).tokens(question)]
                group_refs=set()
                for k,refs in trial._query_concepts.items():
                    if not k.startswith('@definite:') or len(refs)!=1:continue
                    phrase=['the',*k.split(':',1)[1].split()]
                    if any(words[i:i+len(phrase)]==phrase for i in range(len(words))):group_refs.update(refs)
                value=contextual_readout(working,node,consensus,result['units'],source_group=next(iter(group_refs)) if len(group_refs)==1 else None)
                if value:return {**value,'question':question,**{key:baseline[key] for key in ('query_perspective',) if key in baseline}}
                if partial:return {**partial,'question':question,**{key:baseline[key] for key in ('query_perspective',) if key in baseline}}
            except (Gap,WorkLimit,ValueError,TypeError,KeyError):pass
            return baseline
        if not paths:return local_source_answer()
        working=consensus['working_world']
        native_question=isinstance(question,(Atom,Form))
        tokens=[] if native_question else Grounder(working).tokens(question)
        pronouns={str(t).casefold() for t in tokens}&{'it','he','she','him','her','they','them','this','these','those'}
        if pronouns and pronouns!={'it'}:return baseline
        outcomes={};unknown_mass=0.;checks=0;checked_mass=0.;disputed=False
        # All relative weights are fixed before the question is decoded. Never
        # prefer an interpretation because the question happens to be answerable.
        for path,mass in paths:
            # A pending surface sense is not a veto on independently
            # grounded descriptions elsewhere in this same interpretation.
            # Only the descriptive fork may omit unlicensed subtrees.
            open_units=tuple(i for i,c in enumerate(path['choices']) if not c.lexical)
            partial=bool(open_units)
            if (any(c.occurrence or c.scope_open for c in path['choices'])
                    or partial and (base.chronological or not self.situated
                                    or any(not _owned_open_matrix(path['choices'][i]) for i in open_units))):
                unknown_mass+=mass;continue
            refs=discourse_weights(base,path['choices'],attention=path.get('attention')) if pronouns else [(None,1.)]
            if self.situated and pronouns and path['choices']:
                # A follow-up to an already bound pronoun reads the same
                # path-local referent, not a second independent guess.
                owned={r for pron,r in path['choices'][-1].bindings if pron=='it'}
                if len(owned)==1:refs=[(next(iter(owned)),1.)]
            if not refs:unknown_mass+=mass;continue
            try:view=fork_graph(base,path,descriptive_partial=partial)
            except (Gap,WorkLimit,ValueError,TypeError,KeyError):unknown_mass+=mass;continue
            for ref,weight in refs:
                joint=mass*weight
                if checks>=min(32,self.limit):unknown_mass+=joint;continue
                checks+=1
                trial=view.fork();trial.diagnostics=False;trial.input_id='query:continuous:'+digest(question);trial.holes.clear();trial.interpretation_refs.clear();trial.confirmations={}
                if ref is not None:trial.focus=ref
                self._query_inventory(trial,consensus,result)
                try:
                    if native_question:node,occ=question,False
                    else:
                        try:node,occ=Grounder(trial).decode(question,True);node=resolve(trial,node,occurrence=occ)
                        except Gap as exc:
                            # Query inversion is an adapter operation, not a
                            # source interpretation. Reuse the native spatial
                            # composer on the uniquely owned inverted clause.
                            if str(exc)!='question_inversion_unresolved':raise
                            from .spatial_frontier import inverted_question
                            node=inverted_question(view,question,ref,limit=min(8,self.limit));occ=False
                    if self.situated and not native_question:
                        from .meaning_graph import situated_query
                        node=situated_query(trial,question,node)
                    if not native_question:node=self._descriptive_query(node)
                    if occ or unresolved(node) or not trial.same_identity_registry(view):raise Gap('query_meaning_open')
                    answer=view.ask(node)
                except (Gap,WorkLimit,ValueError,TypeError,KeyError):unknown_mass+=joint;continue
                checked_mass+=joint
                interpreted=None
                if answer['status']!='conflict' and any(c.description_parent is not None for c in path['choices']):
                    enriched=interpreted_answer(view,path,node)
                    if enriched and any(len(e.get('source_units',()))>1 for e in enriched.get('evidence',())):
                        interpreted=enriched
                if answer['status']=='conflict':disputed=True
                if answer['status'] not in {'supported','denied'} or not answer.get('proof_verified'):
                    # A typed, source-owned proposition may be understood
                    # before its operands can satisfy the verifier. Never
                    # substitute this readout for a native proof or conflict.
                    if answer['status']=='unknown' and interpreted is None:interpreted=interpreted_answer(view,path,node)
                    if interpreted is None and answer['status']=='unknown' and not pronouns:
                        from .meaning_graph import local_interpretation
                        local=local_interpretation(working,node,consensus,result['units'])
                        if local:
                            interpreted={'status':local['answer_status'],'bindings':local['bindings'],'source_units':local['source_units'],'evidence':local['source_interpretations']}
                    if interpreted is None:unknown_mass+=joint;continue
                status=interpreted['status'] if interpreted else answer['status']
                bindings=interpreted['bindings'] if interpreted else answer.get('bindings',[])
                # Referent and meaning are part of an answer's identity;
                # identical yes/no strings do not merge different questions.
                key=(ref,semantic_key(node),status,tuple(sorted(digest(x) for x in bindings)))
                if key not in outcomes:
                    outcomes[key]={'referent':encode(ref),'query_meaning':encode(node),'native_answer':answer,'answer_status':status,'bindings':bindings,'weight':0.,'proof_weight':0.,'source_units':set(),'source_interpretations':[],'open_units':set()}
                row=outcomes[key];row['weight']+=joint;row['open_units'].update(open_units)
                if interpreted:
                    row['source_units'].update(interpreted['source_units']);row['source_interpretations'].append(interpreted)
                else:
                    row['proof_weight']+=joint;row['native_answer']=answer
                for trace in answer.get('trace',{}).values():
                    source=trace.get('input','');prefix='hypothetical:graph:'
                    if isinstance(source,str) and source.startswith(prefix) and source[len(prefix):].isdigit():row['source_units'].add(int(source[len(prefix):]))
        ranked=sorted(outcomes.values(),key=lambda r:-r['weight'])
        for r in ranked:r['source_units']=sorted(r['source_units']);r['open_units']=sorted(r['open_units'])
        receipt={'weight_model':'relative_native_score_and_continuous_attention_uncalibrated','unknown_weight':unknown_mass,'checks':checks,
                 'alternatives':[{'referent':r['referent'],'query_meaning':r['query_meaning'],'answer_status':r['answer_status'],'bindings':r['bindings'],'weight':r['weight'],'proof_weight':r['proof_weight'],'source_units':r['source_units'],'open_units':r['open_units']} for r in ranked]}
        if not ranked or ranked[0]['weight']<.65 or ranked[0]['weight']-max(unknown_mass,ranked[1]['weight'] if len(ranked)>1 else 0.)<.20:
            # Structural agreement of competing WH bindings, not an
            # assertion of a weaker predicate. Preserve owned restrictions.
            if len(ranked)>1 and all(r['answer_status']=='supported' and len(r['bindings'])==1 for r in ranked):
                keys={semantic_key(decode(r['query_meaning'])) for r in ranked}
                referents={digest(r['referent']) for r in ranked}
                q=decode(ranked[0]['query_meaning'])
                from .model import Var
                from .reasoning import substitute
                spec=base.seed['frames'].get(q.predicate,{}) if isinstance(q,Atom) else {}
                role=dict(q.roles).get('content') if isinstance(q,Atom) else None
                if spec.get('describe_nested') and spec.get('stative') and isinstance(role,Var) and len(keys)==len(referents)==1:
                    values=[decode(r['bindings'][0][role.name]) for r in ranked if set(r['bindings'][0])=={role.name}]
                    mass=sum(r['weight'] for r in ranked)
                    if len(values)==len(ranked) and mass>=.65 and mass-unknown_mass>=.20:
                        common=shared_native_term(base,values,limit=min(128,self.limit))
                        if isinstance(common,(Ref,Atom,Form)):
                            # Compatibility: the prior API exposes the coarse
                            # head; the new native graph retains its modifiers.
                            head=dict(common.roles)['subject'] if isinstance(common,Atom) and common.predicate=='restricted' else common
                            return {**baseline,'status':'partial_description','evidence_level':'interpreted_hypothesis',
                                    'reason':'competing_scoped_operands_share_native_subgraph','shared_description':{role.name:encode(head)},
                                    'shared_subgraph':{role.name:encode(common)},'shared_meaning':encode(substitute(q,{role:common})),
                                    'description_weight':mass,'source_units':sorted({i for r in ranked for i in r['source_units']}),
                                    'interpretation':receipt}
            # A later native question can select a *scoped* subdescription
            # already present in the source-side meet. This is not a yes/no
            # proof of a weakened relation or a new generic fact.
            if not ranked and not disputed and native_question and isinstance(question,Atom) and not unresolved(question):
                from .concept_frontier import positive
                from .reasoning import free_vars
                spec=base.seed['frames'].get(question.predicate,{})
                content=dict(question.roles).get('content')
                if spec.get('stative') and spec.get('describe_nested') and isinstance(content,Atom) and content.predicate=='restricted' and not free_vars(question):
                    negative=semantic_key(Form('not',(question,)))
                    if any(semantic_key(n)==negative for path,_ in paths for c in path['choices'] if c.lexical and not c.scope_open and not c.occurrence for n in positive(c.node)):
                        return {**baseline,'interpretation':receipt}
                    hits=[]
                    for row in consensus.get('shared_description_frontier',()):
                        if checked_mass+1e-12<row['weight']:continue
                        for root in positive(decode(row['meaning'])):
                            if not isinstance(root,Atom) or root.predicate!=question.predicate:continue
                            common=shared_native_term(base,(root,question),limit=min(128,self.limit))
                            if common is not None and semantic_key(common)==semantic_key(question):hits.append(row)
                    if hits:
                        return {**baseline,'status':'partial_description','evidence_level':'interpreted_hypothesis',
                                'reason':'query_matches_shared_scoped_description','shared_meaning':encode(question),
                                'description_weight':max(r['weight'] for r in hits),'source_units':sorted({i for r in hits for i in r.get('source_units',[r['unit']])}),
                                'shared_sources':hits,'interpretation':receipt}
            # A complete *path inventory* is not necessarily a complete
            # interpretation. The same source-owned conditional group
            # readout remains available if every path was scope-open.
            if not disputed and not pronouns and baseline.get('status')=='unknown':
                local=local_source_answer()
                if local.get('status')!='unknown':return local
            return {**baseline,'interpretation':receipt}
        top=ranked[0]
        return {**{key:baseline[key] for key in ('query_interpretation','query_perspective') if key in baseline},'question':encode(question) if native_question else question,'status':'probable','evidence_level':'conditional_hypothesis' if top['proof_weight']>=.65 else 'interpreted_hypothesis','support_verified':False,'committed':False,
                'referent':top['referent'],'answer_status':top['answer_status'],'native_answer':top['native_answer'],'bindings':top['bindings'],
                'source_units':top['source_units'],'open_units':top['open_units'],'source_interpretations':top['source_interpretations'],'interpretation':receipt}

    def inspect(self,*,observed_after=()):
        rebased=self._sync_learning()
        units=split_units(self.text)
        if len(units)>32:raise Gap('continuous_unit_budget')
        base=self.base
        learned=getattr(self,'_approved_reading_frontier',None)
        if self._engine is not None and any(row.get('ordinary_reading') for row in self._engine.support_scopes.values()):
            from .reading_induction import frontier
            learned=frontier(self._engine)
        signature=tuple(m['id'] for m in learned['models']) if learned is not None else ()
        if signature!=getattr(self,'_induction_signature',()):
            self._cache=None;self._frontier.clear();self._induction_signature=signature
        if signature:
            base=base.fork()
            base._reading_observations=tuple({k:m[k] for k in ('id','surface','status','role_requirements')} for m in learned['models'])
        start=0;groups=[];rows=[];pos=0
        if self.incremental and self._cache and units[:len(self._cache['units'])]==self._cache['units']:
            start=len(self._cache['units']);groups=list(self._cache['groups']);rows=deepcopy(self._cache['rows']);pos=self._cache['pos']
            native=self._cache['native'].fork()
            if self.situated:base=self._cache['scene_base'] if start==len(units) else self._cache['scene_base'].fork()
        else:
            if self.situated:
                base=base.fork();base.situated_reading=True; base.reading_source_id=self._source_namespace
            native=base.fork();native.diagnostics=False
            self._frontier.clear()
        index=self._index if self.incremental else None
        if self.vector_hints and index is None:
            index=SurfaceIndex({w:f for w,f in base.forms.items() if w in base.seed['completed_forms']})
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
            if any(r is not None and native.compatibility(r,'person') is not True for r in (native.speaker,native.addressee)):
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
                for token in Grounder(base).tokens(text):
                    surface=str(token).casefold()
                    if surface in base.forms or surface in surface_hints or not surface.isalpha() or len(surface)<4:continue
                    candidates=[(f,s) for f,s in index.retrieve(surface,5) if s>=.35]
                    if candidates:
                        surface_hints[surface]=tuple(f for f,_ in candidates)
                        hints.append({'surface':surface,'neighbors':candidates})
            refs=reference_hints(base,groups,rows if self.relational_composition else ()) if self.contextual else None
            activation=None
            if self.relational_composition and not base.chronological:
                from .meaning_search import activate_source
                from .inspection import lexical_index
                if self._lexical_index is None:self._lexical_index=lexical_index(base)
                activation=activate_source(base,text,self._lexical_index,context=refs,role_limit=min(64,self.limit))
            early_situation=None
            if self.situated and activation is not None:
                from .meaning_graph import compose_source_situation
                group,early_situation=compose_source_situation(base,text,i,activation,rows)
            if early_situation is not None:
                activation['situated_identity']=early_situation
                exhausted=False;diag={'generation':'source_situation','proposed':len(group),'scope_withheld':int(group[0].scope_open)}
            else:
                try:group,exhausted,diag=propose_unit(base,text,surface_hints=surface_hints,references=refs,ordered_lexical=self.unified,category_wrappers=self.progressive,reference_scope=self.convergence,activation=activation)
                except (Gap,WorkLimit):group,exhausted,diag=(),True,{'generation':'budget_or_gap'}
            if self.native_completion and not exhausted and early_situation is None:
                group,completion=complete_native_island(base,text,group,refs,partial=self.unified)
                diag.update(completion);exhausted=bool(completion.get("native_completion_exhausted") or completion.get('native_reference_exhausted'))
            source_owned_network=bool(early_situation and early_situation.get("partial_network"))
            source_review=None
            if self.source_composition and not exhausted and not source_owned_network:
                from .source_review import review
                group,source_review=review(base,text,group,groups,limit=min(self.limit,32))
            operand_evidence=None
            if self.operand_composition and not exhausted and not source_owned_network:
                from .operand_frontier import compose_operands,refine_existing
                if group:group,operand_evidence=refine_existing(base,text,group,limit=min(8,self.limit))
                else:group,operand_evidence=compose_operands(base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(operand_evidence["exhausted"])
            scope_evidence=None
            if self.recursive_scope and not exhausted and not source_owned_network:
                from .scope_frontier import compose_scope
                group,scope_evidence=compose_scope(base,text,group,limit=min(8,self.limit))
                exhausted=bool(scope_evidence["exhausted"])
            directional_evidence=None
            analogy_evidence=None
            if self.analogical and not exhausted and not source_owned_network:
                from .analogy_frontier import compose_analogy
                group,analogy_evidence=compose_analogy(base,text,group,refs,limit=min(8,self.limit))
                if analogy_evidence["status"]!="not_applicable":directional_evidence=analogy_evidence
                exhausted=bool(analogy_evidence["exhausted"])
            if self.spatial and not exhausted and not (directional_evidence and directional_evidence["status"]!="not_applicable") and not source_owned_network:
                from .spatial_frontier import compose_spatial
                group,directional_evidence=compose_spatial(base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(directional_evidence['exhausted'])
            if self.directional and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and not source_owned_network:
                from .directional_frontier import compose_direction
                group,directional_evidence=compose_direction(base,text,group,refs,limit=min(8,self.limit))
                exhausted=bool(directional_evidence['exhausted'])
            open_operation=None;scoped_operation=None
            if self.operations and not base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and not source_owned_network:
                from .operation_frontier import open_candidate
                open_operation=open_candidate(base,text,gaps,group)
                if open_operation is not None:
                    tokens=Grounder(base).tokens(text)
                    # A lexical hole with owned roles is a graph alternative,
                    # not a native lexical sense or a complete event.
                    group=(*group,Choice(open_operation,False,-3.,lexical=False,source=text,
                                         selected=tuple((t.start,t.end) for t in tokens),sense='open_operation'))
            if self.scoped_operations and open_operation is None and not base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and not source_owned_network:
                from .operation_roles import scoped_sources
                scoped_operation=scoped_sources(base,text,gaps,group,limit=min(8,self.limit))
                if scoped_operation['candidates'] and not scoped_operation['exhausted'] and not scoped_operation.get('incomplete'):
                    tokens=Grounder(base).tokens(text)
                    group=(*group,*(Choice(decode(c['meaning']),False,-3.,lexical=False,scope_open=True,source=text,
                                           selected=tuple((t.start,t.end) for t in tokens),sense='scoped_operation') for c in scoped_operation['candidates']))
                elif not scoped_operation['checks']:scoped_operation=None
            fragment_evidence=None
            if self.fragments and not base.chronological and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and (not group or gaps or any(c.deferred or c.scope_open or not c.lexical for c in group)) and not source_owned_network:
                from .fragment_frontier import recover
                try:group,fragment_evidence=recover(base,text,group,refs,limit=min(16,self.limit))
                except (Gap,WorkLimit):fragment_evidence={'candidates':[],'anchors':[],'checks':0,'exhausted':True,'promoted':False}
                if self.source_composition:
                    from .source_review import rank_projection
                    group,rank_receipt=rank_projection(base,text,group,fragment_evidence)
                    if rank_receipt:fragment_evidence["rank_projection"]=rank_receipt
                if self.convergence:
                    from .semantic_convergence import compose_scoped_fragment
                    group=compose_scoped_fragment(base,text,group,fragment_evidence,limit=min(4,self.limit))
            if self.source_composition and not exhausted and group and not (directional_evidence and directional_evidence['status']!='not_applicable') and not (fragment_evidence and fragment_evidence.get('rank_projection')) and not source_owned_network:
                from .source_review import rank_projection
                group,rank_receipt=rank_projection(base,text,group,fragment_evidence or {'candidates':[]})
                if rank_receipt:
                    if fragment_evidence is None:fragment_evidence={'candidates':[],'anchors':[],'checks':0,'exhausted':False,'promoted':False}
                    fragment_evidence['rank_projection']=rank_receipt
            context_composition=None;prevalence=[]
            if self.contextual_composition and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and not source_owned_network:
                from .contextual_composition import compose_context,prevalence_projection
                group,context_composition=compose_context(base,text,group,groups,fragment_evidence or {},limit=min(16,self.limit))
                group,prevalence=prevalence_projection(base,text,group,limit=min(16,self.limit))
            relation_review=None
            if self.relational_composition and not exhausted and not (directional_evidence and directional_evidence['status']!='not_applicable') and not source_owned_network:
                from .relational_frontier import supplement_relation,compose_nominal_description,compose_recursive_operand
                group,relation_review=supplement_relation(base,text,group,limit=min(8,self.limit))
                if not group:
                    group,nominal_review=compose_nominal_description(base,text,group,limit=min(8,self.limit))
                    if nominal_review['checks']:relation_review=nominal_review
                if not group:
                    group,recursive_review=compose_recursive_operand(base,text,group,limit=min(8,self.limit))
                    if recursive_review['checks']:relation_review=recursive_review
                if not group:
                    from .relational_frontier import opaque_state
                    group,state_review=opaque_state(base,text,group)
                    if state_review['checks']:relation_review=state_review
                # Native operand/scope completion has first ownership of a
                # known construction. Only a remaining lexical nominal hole
                # is complemented here; an early extra root must not block
                # those constructors by masquerading as a second reading.
                if group and all(c.deferred and not c.bindings and not c.scope_open for c in group):
                    enriched,pending_review=complete_native_island(base,text,group,refs,partial=True,expand_pending=True)
                    if pending_review.get('native_reused'):
                        group=enriched;diag['pending_native_completion']=pending_review
            context_continuation=None
            if self.relational_composition and not group and not exhausted and groups and not source_owned_network:
                from .meaning_graph import continue_in_context
                group,context_continuation=continue_in_context(base,text,groups,limit=min(64,self.limit))
            if self.relational_composition and not group and not exhausted and activation and not source_owned_network:
                from .meaning_graph import compose_activated
                group,joint=compose_activated(base,text,activation,limit=min(64,self.limit))
                activation['joint']=joint
            # The original native action hole is the owner of its predicted
            # alternatives. Context can generate a meaning before lexical
            # learning, but cannot turn that meaning into an assertion.
            if self.relational_composition and not exhausted and activation and not source_owned_network:
                from .meaning_graph import predict_open_action
                if open_operation is not None:
                    activation['operation_predictions']=predict_open_action(base,open_operation,activation,limit=min(8,self.limit))
                    predictions=activation['operation_predictions']
                    # Keep the unknown reading and every examined alternative.
                    # A truncated prediction domain cannot become a winner.
                    if not predictions['unsearched_frames'] and group and all(not c.lexical for c in group):
                        group=(*group,*(Choice(decode(a['meaning']),False,-3.+min(2.,a['activation']),False,text,
                            selected=tuple((t.start,t.end) for t in Grounder(base).tokens(text)),
                            scope_open=True,sense='attention_predicted_operation') for a in predictions['alternatives']))
                # A withheld source-owned root remains in the native graph as
                # an open scope dependency when no complete provider succeeds.
                if not group and activation.get('open_scope_candidates'):
                    group=tuple(Choice(decode(a['meaning']),False,a['score'],True,text,
                        tuple(a['selected']),tuple(a['deferred']),True,'attention_owned_open_scope') for a in activation['open_scope_candidates'])
            if self.situated and early_situation is None and not exhausted and not base.chronological:
                from .meaning_graph import situate_group,owned_matrix_fragment,bind_source_existentials
                group=owned_matrix_fragment(base,text,group,activation or {})
                group,existential_receipt=bind_source_existentials(base,text,i,group)
                group,situation_receipt=situate_group(base,text,i,group,activation or {})
                if existential_receipt.get('introduced') or existential_receipt.get('resumed'):
                    def unique_addresses(items):
                        rows={}
                        from .grounding import digest
                        for item in items:
                            key=(tuple(item['span']),digest(item['reference']))
                            rows.setdefault(key,item)
                        return list(rows.values())
                    introduced=unique_addresses([*existential_receipt['introduced'],*situation_receipt.get('introduced',[])])
                    resumed=unique_addresses([*existential_receipt.get('resumed',[]),*situation_receipt.get('resumed',[])])
                    resumed=[row for row in resumed if not any(row['span']==prior['span'] and row['reference']==prior['reference'] for prior in introduced)]
                    situation_receipt={**situation_receipt,
                        'introduced':introduced,'resumed':resumed,
                        'role_addresses':[*existential_receipt['role_addresses'],*situation_receipt.get('role_addresses',[])],
                        'source_existentials':existential_receipt}
                activation['situated_identity']=situation_receipt
            if self.situated and not exhausted and not base.chronological and group:
                from .meaning_graph import bind_source_descriptions
                group,situation_receipt=bind_source_descriptions(base,text,i,group,activation.get('situated_identity',{}),groups)
                activation['situated_identity']=situation_receipt
            scoped_continuation=None
            if self.relational_composition and group and not exhausted and groups:
                from .meaning_graph import continue_shared_description
                group,scoped_continuation=continue_shared_description(base,text,group,groups,limit=min(64,self.limit))
            for c in group:records.append(_record(c.node,'native_graph',occurrence=c.occurrence,
                                lexical=c.lexical,score=c.score,selected=c.selected,deferred=c.deferred,scope_open=c.scope_open,bindings=[(pronoun,encode(ref)) for pronoun,ref in c.bindings],
                                **({'binding_spans':encode(c.binding_spans)} if c.binding_spans else {}),
                                **({'reference_dependencies':encode(c.reference_dependencies)} if c.reference_dependencies else {}),
                                **({'reference_domains':[{'variable':encode(d.variable),'surface':d.label,'expected':d.expected,
                                    'candidates':[{'reference':encode(ref),'weight':weight,'compatible':fit} for ref,weight,fit in d.candidates]}
                                    for d in c.reference_domains]} if c.reference_domains else {}),
                                **({'generic_participants':encode(c.generic_participants)} if c.generic_participants else {})))
            groups.append(group)
            rows.append({'index':i,'offset':offset,'text':text,'alternatives':records,
                         'gaps':gaps,'graph_exhausted':exhausted,'graph_diagnostics':diag,
                         'vector_hints':hints,**({'scoped_continuation':scoped_continuation} if scoped_continuation and scoped_continuation['status']=='scoped_continuation' else {}),**({'context_continuation':context_continuation} if context_continuation and context_continuation['status']!='not_applicable' else {}),'status':'open' if gaps or not records or exhausted else 'interpreted_hypothesis',
                         **({'source_review':source_review} if source_review and source_review['attempts'] else {}),
                         **({'relation_review':relation_review} if relation_review and relation_review['checks'] else {}),
                         **({'context_composition':context_composition} if context_composition and context_composition['checks'] else {}),
                         **({'prevalence_projection':prevalence} if prevalence else {}),
                         **({'scope_evidence':scope_evidence} if scope_evidence is not None else {}),
                         **({'directional_evidence':directional_evidence} if directional_evidence and directional_evidence['status']!='not_applicable' else {}),
                         **({'operand_evidence':operand_evidence} if operand_evidence is not None else {}),
                         **({'open_operation':encode(open_operation)} if open_operation is not None else {}),
                         **({'scoped_operation':scoped_operation} if scoped_operation is not None else {}),
                         **({'source_activation':activation} if activation is not None else {}),
                         **({'fragment_evidence':fragment_evidence} if fragment_evidence is not None else {})})
        # Solve the complete graph when possible, retain incomplete hypotheses
        # separately. A missing source unit may invalidate temporal continuity.
        if self.incremental:
            self._cache={'units':list(units),'groups':tuple(groups),'rows':deepcopy(rows),'pos':pos,'native':native.fork(),**({'scene_base':base} if self.situated else {})}
        analogy=None
        if self.analogical and not base.chronological:
            from .analogy_frontier import converge_analogies
            groups,analogy=converge_analogies(base,groups,rows,limit=min(self.limit,128))
            for i,g in enumerate(groups):
                for c in g:
                    if c.sense=="acquired_axis_projection":
                        rows[i]["alternatives"].append(_record(c.node,"native_analogy",occurrence=False,lexical=c.lexical,score=c.score,selected=c.selected,deferred=c.deferred,bindings=[(p,encode(r)) for p,r in c.bindings]))
        identity_review=None
        if self.relational_composition and not base.chronological and not any(r['graph_exhausted'] for r in rows):
            from .relational_frontier import refine_identities
            groups,identity_review=refine_identities(base,groups,rows,limit=min(self.limit,128))
            for receipt in identity_review['hypotheses']:
                i=receipt['unit'];rows[i].setdefault('identity_hypotheses',[]).append(receipt)
                rows[i]['alternatives'].append(_record(decode(receipt['meaning']),'native_inflection',occurrence=False,lexical=False,deferred=(receipt['source_span'],)))
        if self.situated and not base.chronological:
            from .meaning_graph import situation_expectations
            groups=list(groups)
            for u,receipt in situation_expectations(base,groups,rows,limit=min(128,self.limit)).items():
                rows[u]['source_activation']['prior_state_hypotheses' if receipt.get('prior_only') else 'subsequent_state_hypotheses']=receipt
                if not receipt['exhausted']:
                    # Preserve the original unknown root; a later state is
                    # evidence for a candidate sense, not proof of the action.
                    g=groups[u];known={c.node for c in g}
                    extra=tuple(Choice(decode(a['meaning']),False,-3.,False,rows[u]['text'],
                        g[0].selected,g[0].deferred,True,'state_context_hypothesis') for a in receipt['alternatives'] if decode(a['meaning']) not in known)
                    groups[u]=(*g,*extra)
                    for c in extra:rows[u]['alternatives'].append(_record(c.node,'native_graph',occurrence=False,lexical=False,score=c.score,selected=c.selected,deferred=c.deferred,scope_open=True))
        graph=solve(base,groups,observed_after=observed_after,limit=self.limit,_frontier=self._frontier if self.incremental else None,source_rows=rows if self.relational_composition else ())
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
                try:worlds.append(fork_graph(base,winner))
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
                        local=solve(base,groups[start:i],limit=self.limit,source_rows=rows[start:i] if self.relational_composition else ())
                        retain(local,list(range(start,i)))
                    start=i+1
        result={'units':rows,'graph':deepcopy(graph) if self.incremental else graph,'segments':segments,'hypothetical_worlds':worlds,
                'native_world':native,**({'scene_base':base} if self.situated else {}),'native_chronology_unverified':bool(native.chronological and native.gaps),'source_complete':bool(units) and all(r['status']!='open' for r in rows) and graph['winner'] is not None and not any(c.deferred or c.scope_open or not c.lexical for c in graph['winner']['choices']),
                'support_verified':False,'committed':False,'work':{'units_generated':len(units)-generated_start,'units_reused':generated_start,'new_graph_attempts':graph.get('new_attempted',graph['attempted'])}}
        if self._engine is not None:result['work'].update(knowledge_revision=self._engine_revision,knowledge_rebased=rebased)
        if self.unified:
            result['consensus']=consensus_projection(base,groups,graph,exhausted_units=[r['index'] for r in rows if r['graph_exhausted']],limit=self.limit,progressive=self.progressive,convergence=self.convergence,source_rows=rows,recursive_scope=self.recursive_scope)
        if self.relational_composition and not any(r['graph_exhausted'] for r in rows):
            from .meaning_graph import pragmatic_source_paths, scoped_description_frontier, discourse_frontier
            result['consensus']['discourse_frontier']=discourse_frontier(base,groups,graph,limit=min(16,self.limit))
            paths=pragmatic_source_paths(graph,len(units),result['consensus'],limit=min(16,self.limit))
            result['consensus']['shared_description_frontier']=scoped_description_frontier(base,paths,len(units),limit=min(128,self.limit))
        if identity_review is not None:
            result['consensus']['identity_frontier']=identity_review
        if analogy is not None:
            result['consensus']['analogical_frontier']=encode(analogy)
        if self.fragments and not base.chronological:
            result['consensus']['fragment_dependencies']=[{'unit':r['index'],**r['fragment_evidence']} for r in rows if 'fragment_evidence' in r]
        if self.operations and not base.chronological:
            from .operation_frontier import project_operations
            consensus=result['consensus']
            consensus.update(project_operations(rows,consensus,limit=min(self.limit,128),scoped=self.scoped_operations))
            if learned is not None:
                from .reading_induction import project
                consensus['reading_induction']=project(result,learned)
            if self.scoped_operations:
                from .operation_roles import project_scopes
                consensus.update(project_scopes(rows,consensus,limit=min(self.limit,128)))
                for dependency in consensus['scoped_operation_dependencies']:
                    consensus['units'][dependency['unit']]['scope_status']=dependency['status']
            for dependency in consensus['operation_dependencies']:
                # Keep the unknown action's source identity in the same unit
                # view without upgrading it to a closed assertion.
                consensus['units'][dependency['unit']]['operation_status']=dependency['status']
        if self.unified:
            from .meaning_graph import semantic_dependencies
            result['consensus']['semantic_dependencies']=semantic_dependencies(base,groups,rows,limit=self.limit)
        return result
