"""Relational analogy, figurative meaning and constraint problems.

This module operates only on the native belief substrate.  It never reads an
episode's source text and never receives closed-choice alternatives.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import re

from .nucleus import BeliefKernel, Epistemic, Evidence, QueryPlan


@dataclass(frozen=True, slots=True)
class RelationSignature:
    owner: str
    kind: str
    predicate: str
    self_role: str
    roles: tuple[tuple[str,tuple[str,...]],...]
    source_row: str
    confidence: float
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class AnalogyHypothesis:
    source: str
    target: str
    shared: tuple[tuple[str,str,str],...]
    correspondences: tuple[tuple[str,str],...]
    score: float
    confidence: float
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class FigurativeHypothesis:
    subject: str | None
    vehicle: str | None
    status: str
    literal_compatible: bool
    projected: tuple[str,...]
    blocked: tuple[str,...]
    analogy: AnalogyHypothesis | None=None


@dataclass(frozen=True, slots=True)
class Constraint:
    polarity: int
    relation: str
    value: str
    explicit_negative: bool=False


@dataclass(frozen=True, slots=True)
class ConstraintProblem:
    constraints: tuple[Constraint,...]
    expected_type: str | None=None
    source: str='riddle'


@dataclass(frozen=True, slots=True)
class ConstraintSolution:
    value: str | None
    status: str
    confidence: float
    alternatives: tuple[tuple[str,float],...]
    satisfied: tuple[tuple[str,tuple[Constraint,...]],...]
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class SimulationBranch:
    kernel: BeliefKernel
    additions: tuple
    removals: tuple
    substitutions: tuple
    source_episode: int


class RelationalCognition:
    """Structure-first reasoning over one :class:`BeliefKernel`."""

    functional={'function','capability','protect','cover','contain','support',
                'carry','flow','connect','open','close','move','warm','guide',
                'signal','measure','show','hold','produce','prevent','enable'}

    def __init__(self,kernel):
        if not isinstance(kernel,BeliefKernel):
            raise TypeError('relational cognition needs a BeliefKernel')
        self.k=kernel

    def _labels(self,identity):
        out=set()
        entity=self.k.entities.get(identity)
        if entity: out.update(entity.aliases)
        mention=self.k.mentions.get(identity)
        if mention: out.add(mention.label.casefold())
        for candidate,_ in self.k.binding_options(identity):
            entity=self.k.entities.get(candidate)
            if entity: out.update(entity.aliases)
        return out

    def _types(self,identity):
        out=set()
        for candidate,_ in self.k.binding_options(identity) or ((identity,1.),):
            entity=self.k.entities.get(candidate)
            if entity: out.update(k for k,v in entity.types.items() if v>=.5)
        return tuple(sorted(out))

    def resolve(self,label):
        candidates=self.k.candidates(str(label).casefold())
        return candidates[0][0] if candidates else None

    def teach_concept(self,label,*,types=(),parts=(),properties=(),
                      capabilities=(),functions=(),source='concept-teaching'):
        """Teach grounded concept structure with explicit negative capability.

        Capabilities may be strings (supported), ``("not", value)`` tuples, or
        ``(value, False)`` pairs.  Functions may be strings or
        ``(predicate, target_label)`` pairs.
        """
        evidence=(Evidence(source,'concept_teaching'),)
        found=self.k.candidates(label)
        identity=(found[0][0] if found else self.k.new_entity(label,(),evidence))
        if found:self.k.alias(identity,label,evidence=evidence)
        for kind in types:self.k.add_type(identity,kind,evidence=evidence)
        for part in parts:
            target=self.resolve(part) or self.k.new_entity(str(part),('part',),evidence)
            self.k.add_state('part',identity,target,epistemic=Epistemic.REPORTED,
                             evidence=evidence)
        for relation,value in properties:
            target=self.resolve(value) or str(value)
            self.k.add_state(str(relation),identity,target,
                             epistemic=Epistemic.REPORTED,evidence=evidence)
        for raw in capabilities:
            negative=(isinstance(raw,(tuple,list)) and len(raw)==2 and
                      (raw[0]=='not' or raw[1] is False))
            value=(raw[1] if isinstance(raw,(tuple,list)) and raw[0]=='not' else
                   raw[0] if isinstance(raw,(tuple,list)) else raw)
            self.k.add_state('capability',identity,str(value),
                epistemic=Epistemic.DENIED if negative else Epistemic.REPORTED,
                evidence=evidence)
        for raw in functions:
            if isinstance(raw,(tuple,list)):
                predicate,target_label=raw
                target=self.resolve(target_label) or self.k.new_entity(
                    str(target_label),(),evidence)
                self.k.add_frame(str(predicate),{'subject':identity,'object':target},
                                 modality=Epistemic.REPORTED,evidence=evidence)
            else:
                self.k.add_state('function',identity,str(raw),
                                 epistemic=Epistemic.REPORTED,evidence=evidence)
        return identity

    def signatures(self,identity):
        """Extract role-abstracted structure without copying target properties."""
        identities={x for x,_ in self.k.binding_options(identity)} or {identity}
        rows=[]
        for subject in identities:
            plan=QueryPlan(('?relation','?value'),(('state','?relation',subject,'?value',self.k.now),))
            for result in self.k.solve(plan):
                if result.status!='supported':continue
                relation,target=result.value
                if self.k.classify(relation,subject,target) in ('disputed','contradicted','unresolved'):
                    continue
                target_types=self._types(target) if target in self.k.entities else ()
                value=target_types or (str(target).casefold(),)
                predicate=(str(target).casefold() if relation in {'function','capability'}
                           and target not in self.k.entities else relation)
                rows.append(RelationSignature(identity,relation,predicate,'subject',
                    (('value',tuple(value)),),f'state:{relation}:{subject}:{target}',
                    result.probability,result.evidence))
        frame_plan=QueryPlan(('?frame',),(('frame','?frame','*'),))
        for result in self.k.solve(frame_plan):
            if result.status!='supported':continue
            frame=self.k.frames[result.value]
            if frame.time>self.k.now or (frame.end is not None and frame.end<self.k.now):continue
            roles=dict(frame.roles)
            self_roles=[role for role,value in roles.items()
                        if set(x for x,_ in self.k.binding_options(value) or ((value,1.),))&identities]
            for self_role in self_roles:
                others=[]
                for role,value in frame.roles:
                    if role==self_role: continue
                    kinds=self._types(value)
                    others.append((role,kinds or tuple(sorted(self._labels(value))) or ('entity',)))
                rows.append(RelationSignature(identity,'frame',frame.predicate,self_role,
                    tuple(sorted(others)),frame.identity,frame.confidence,frame.evidence))
        return tuple(rows)

    @staticmethod
    def _compatible_roles(left,right):
        if left.self_role!=right.self_role: return 0.,()
        a=dict(left.roles); b=dict(right.roles)
        common=set(a)&set(b); mappings=[]; score=0.
        for role in sorted(common):
            overlap=set(a[role])&set(b[role])
            score+=1. if overlap else .35
            mappings.append((role,role))
        return score,tuple(mappings)

    def analogy(self,source,target):
        """Return the best one-to-one structural mapping between two concepts."""
        if source not in self.k.entities or target not in self.k.entities:
            return AnalogyHypothesis(source,target,(),(),0.,0.)
        left=self.signatures(source); right=self.signatures(target)
        matches=[]; used=set(); evidence=[]
        for a in left:
            candidates=[]
            for b in right:
                if b.source_row in used: continue
                if a.predicate!=b.predicate or a.self_role!=b.self_role:continue
                role_score,mapping=self._compatible_roles(a,b)
                functional=1.5 if a.predicate in self.functional else 1.
                candidates.append((functional+role_score,b,mapping))
            if not candidates: continue
            score,b,mapping=max(candidates,key=lambda x:x[0]); used.add(b.source_row)
            matches.append((a.predicate,a.self_role,b.self_role,score,mapping))
            evidence.extend((*a.evidence,*b.evidence))
        shared=tuple((p,a,b) for p,a,b,_,_ in matches)
        raw=sum(x[3] for x in matches)
        denominator=max(1.,min(len(left),len(right))*2.)
        confidence=min(1.,raw/denominator)
        correspondences=tuple(dict.fromkeys(
            (role_a,role_b) for *_,mapping in matches for role_a,role_b in mapping))
        return AnalogyHypothesis(source,target,shared,correspondences,raw,confidence,
                                 tuple(dict.fromkeys(evidence)))

    def interpret_metaphor(self,text):
        match=re.fullmatch(r'\s*(.+?)\s+(?:is|are|was|were)\s+(?:an?\s+|the\s+)?(.+?)\s*[.!?]?\s*',
                           str(text),re.I)
        if not match:
            return FigurativeHypothesis(None,None,'unparsed',False,(),())
        subject_label,vehicle_label=(x.strip().casefold() for x in match.groups())
        subject_label=re.sub(r'^(?:an?|the)\s+','',subject_label)
        vehicle_label=re.split(r'\s+for\s+',vehicle_label,1)[0].strip()
        subject=self.resolve(subject_label); vehicle=self.resolve(vehicle_label)
        if subject is None or vehicle is None:
            return FigurativeHypothesis(subject,vehicle,'unresolved',False,(),())
        literal=(subject==vehicle or bool(set(self._types(subject))&set(self._types(vehicle))))
        mapping=self.analogy(subject,vehicle)
        projected=tuple(dict.fromkeys(x[0] for x in mapping.shared
                                     if x[0] in self.functional))
        # Projection is deliberately restricted to mapped relations.  Vehicle
        # appearance/material properties are blocked unless independently mapped.
        vehicle_relations={x.predicate for x in self.signatures(vehicle)}
        blocked=tuple(sorted(vehicle_relations-set(projected)))
        status=('literal' if literal else 'figurative' if projected and mapping.confidence>=.3
                else 'unresolved')
        return FigurativeHypothesis(subject,vehicle,status,literal,projected,blocked,mapping)

    def parse_riddle(self,text):
        value=str(text).casefold().replace('?', ' ').strip()
        constraints=[]
        has=re.search(r'\bhas\s+(?:an?\s+|the\s+)?([\w -]+?)(?=\s+but\b|\s+and\b|$)',value)
        if has:
            constraints.append(Constraint(1,'part',has.group(1).strip().rstrip('s')))
        for negative in re.finditer(
                r'\b(?:cannot|can not|never|does not|doesn.t)\s+([\w]+)(?:\s+(?:an?\s+|the\s+)?([\w -]+?))?(?=\s+but\b|\s+and\b|$)',value):
            predicate=negative.group(1); obj=(negative.group(2) or '').strip().rstrip('s')
            capability=' '.join(x for x in (predicate,obj) if x)
            constraints.append(Constraint(-1,'capability',capability,True))
        return ConstraintProblem(tuple(constraints),source=str(text))

    @staticmethod
    def _words(value):
        return set(re.findall(r"[\w']+",str(value).casefold()))

    def _state_support(self,identity,constraint):
        """Execute the complete conjunction in one interpretation.

        Negative capabilities require an explicit denial. Distinct aliases may
        identify the same value, but a shared word alone cannot prove a role.
        """
        constraints=(constraint,) if isinstance(constraint,Constraint) else constraint
        fields=tuple('?v'+str(i) for i in range(len(constraints)))
        goals=[]
        for c,field in zip(constraints,fields):
            atom=('state',c.relation,identity,field,self.k.now)
            goals.append(('not',atom) if c.polarity<0 else atom)
        for result in self.k.solve(QueryPlan(fields,tuple(goals))):
            if result.status!='supported':continue
            values=(result.value,) if len(fields)==1 else result.value
            for c,value in zip(constraints,values):
                if self.k.classify(c.relation,identity,value)=='disputed':break
                labels=self._labels(value) if value in self.k.entities else {str(value)}
                wanted=self._words(c.value)
                if not wanted or not any(wanted==self._words(x) for x in labels):break
            else:return True,result.evidence
        return False,()

    def solve(self,problem):
        if not isinstance(problem,ConstraintProblem):
            problem=self.parse_riddle(problem)
        if not problem.constraints:
            return ConstraintSolution(None,'unparsed',0.,(),())
        candidates=[]; proofs={}; satisfied={}
        for identity,entity in self.k.entities.items():
            if problem.expected_type and entity.types.get(problem.expected_type,0.)<.5:
                continue
            rows=problem.constraints
            ok,evidence=self._state_support(identity,rows)
            if ok:
                specificity=len(rows)+sum(1 for x in rows if x.explicit_negative)*.25
                candidates.append((identity,specificity)); proofs[identity]=tuple(dict.fromkeys(evidence))
                satisfied[identity]=tuple(rows)
        if not candidates:
            return ConstraintSolution(None,'unknown',0.,(),())
        peak=max(score for _,score in candidates)
        winners=[identity for identity,score in candidates if score==peak]
        alternatives=tuple((identity,score/peak if peak else 0.) for identity,score in candidates)
        if len(winners)!=1:
            return ConstraintSolution(None,'ambiguous',1./len(winners),alternatives,
                tuple((x,satisfied[x]) for x in winners),
                tuple(e for x in winners for e in proofs[x]))
        identity=winners[0]
        label=next(iter(self.k.entities[identity].aliases),identity)
        return ConstraintSolution(label,'solved',1.,alternatives,
            ((identity,satisfied[identity]),),proofs[identity])

    def simulate(self,*,add=(),remove=(),substitute=(),source='simulation'):
        """Fork memory and apply an explicit minimal delta.

        Unmentioned facts remain fixed in the branch; the source kernel is
        never mutated.  Deltas use native operations: ``('state', relation,
        subject, value)`` or ``('frame', predicate, roles, phase)``.
        """
        branch=deepcopy(self.k); evidence=(Evidence(source,'simulation'),)
        for old in remove:
            if old and old[0]=='state':
                _,relation,subject,value=old
                branch.add_state(relation,subject,value,epistemic=Epistemic.DENIED,
                                 evidence=evidence)
        for left,right in substitute:
            if left and left[0]=='state':
                _,relation,subject,value=left
                branch.add_state(relation,subject,value,epistemic=Epistemic.DENIED,
                                 evidence=evidence)
            if right and right[0]=='state':
                _,relation,subject,value=right
                branch.add_state(relation,subject,value,epistemic=Epistemic.COUNTERFACTUAL,
                                 evidence=evidence)
        for row in add:
            if row[0]=='state':
                _,relation,subject,value=row
                branch.add_state(relation,subject,value,epistemic=Epistemic.COUNTERFACTUAL,
                                 evidence=evidence)
            elif row[0]=='frame':
                _,predicate,roles,*phase=row
                branch.add_frame(predicate,dict(roles),phase=phase[0] if phase else 'hypothetical',
                                 modality=Epistemic.COUNTERFACTUAL,evidence=evidence)
        return SimulationBranch(branch,tuple(add),tuple(remove),tuple(substitute),self.k.episode)

