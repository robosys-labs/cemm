"""Bounded signed inference over immutable meanings and revocable source roots.

The executable fragment is conjunction, explicit atomic negation and safe Horn
implication/universal rules. Modal, causal and narrative scopes retain their
content without silently asserting it. Quantifier witnesses never invent a
named entity. No absence-as-negation, contraposition or explosive conflict.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from .model import Atom, Form, Ref, Var, Number, Root, Proof, Answer, atom, encode


SOURCE_REASONING_WORK = 16000
SOURCE_REASONING_FACTS = 2048


class WorkLimit(RuntimeError):
    pass


def free_vars(node):
    if isinstance(node, Var):
        return frozenset((node,))
    if isinstance(node, Atom):
        return frozenset().union(*(free_vars(v) for _, v in node.roles))
    if isinstance(node, Form):
        found = frozenset().union(*(free_vars(v) for v in node.args), free_vars(node.domain))
        return found - {node.var} if node.var else found
    return frozenset()


def quoted_inquiry(node):
    """A recorded question owns its answer variables; they are not fact variables.

    Only exact source lookup is licensed. Never match an open inquiry as a
    rule witness or bind its internal selection variables to actual facts.
    """
    if not isinstance(node,Atom) or node.predicate!='inquiry':return False
    r=dict(node.roles)
    return (set(r)=={'owner','content'} and isinstance(r['owner'],Ref) and r['owner'].sort=='entity'
            and isinstance(r['content'],(Atom,Form)) and bool(free_vars(r['content']))
            and all(not v.name.startswith('@hole') for v in free_vars(r['content'])))


def semantic_key(node):
    """Alpha-normalize lexical binders; preserve free variables and source AST.

    AND/OR normalize order, association and repetition. An existential nominal
    binder commutes with past existential scope over a fixed kind domain.
    Adjacent independent existential binders commute too. Neither operation
    moves negation, universals, modality or time-dependent restrictors.
    This is semantic equality, not an entity alias or evidence identity. Bounds
    count expanded occurrences.
    """
    visited = 0

    def existential_order(value):
        """Canonicalize a bounded block of independent fixed-kind binders.

        Reindex de Bruijn references rather than renaming AST variables. This
        keeps shadowing, free variables and nested noncommuting scopes intact.
        A tied domain needs bounded permutations; distinct domains sort once.
        """
        from itertools import permutations,product
        from math import factorial
        slots=[];body=value
        while (isinstance(body,tuple) and len(body)==5 and body[:2]==('form','exists')
               and body[3][:2]==('ref','kind') and len(body[4])==1):
            slots.append((body[2],body[3]));body=body[4][0]
        count=len(slots)
        if count<2 or count>8:return value
        groups={}
        for index,slot in enumerate(slots):groups.setdefault(slot,[]).append(index)
        possibilities=1
        for indices in groups.values():possibilities*=factorial(len(indices))
        if possibilities>24:return value

        def reordered(order):
            if order==tuple(range(count)):return value
            positions={old:new for new,old in enumerate(order)}
            def reindex(term,inner=0):
                nonlocal visited
                # Charge every expanded meaning, including atoms and leaf
                # references. Nested tied blocks must not hide factorial
                # work behind the outer block's small permutation bound.
                visited+=1
                if visited>2048:raise WorkLimit('meaning_size')
                if len(term)==3 and term[0]=='bound':
                    distance=term[2]
                    if inner<=distance<inner+count:
                        old=count-1-(distance-inner)
                        return ('bound',term[1],inner+count-1-positions[old])
                    return term
                if len(term)==3 and term[0]=='atom':
                    return ('atom',term[1],tuple((role,reindex(child,inner))
                                                for role,child in term[2]))
                if len(term)==5 and term[0]=='form':
                    nested=(*term[:3],reindex(term[3],inner+1),
                            tuple(reindex(child,inner+1) for child in term[4]))
                    # An inner tied block may have chosen its ordering using
                    # these outer coordinates. Re-canonicalize that choice.
                    return existential_order(nested) if term[1]=='exists' else nested
                if len(term)==3 and term[0]=='form':
                    children=tuple(reindex(child,inner) for child in term[2])
                    if term[1] in {'and','or'}:
                        children=tuple(sorted(set(part for child in children
                            for part in (child[2] if child[:2]==term[:2] else (child,)))))
                    return ('form',term[1],children)
                return term
            rebuilt=reindex(body)
            for old in reversed(order):
                sort,domain=slots[old]
                rebuilt=('form','exists',sort,domain,(rebuilt,))
            return rebuilt
        orders=(tuple(i for group in selection for i in group) for selection in
                product(*(permutations(groups[slot]) for slot in sorted(groups))))
        return min(reordered(order) for order in orders)

    def key(value, binders=(), depth=0):
        nonlocal visited
        visited += 1
        if visited > 2048 or depth > 48:
            raise WorkLimit("meaning_size")
        if isinstance(value, Var):
            for distance, binder in enumerate(reversed(binders)):
                if value == binder:
                    return ("bound", value.sort, distance)
            return ("free", value.sort, value.name)
        if isinstance(value, Ref):
            return ("ref", value.sort, value.name)
        if isinstance(value, Number):
            from .quantities import canonical
            normalized = canonical(value)
            return ("number", normalized.unit, str(normalized.value))
        if isinstance(value, Atom):
            return ("atom", value.predicate, tuple((role, key(term, binders, depth+1)) for role, term in value.roles))
        if isinstance(value, Form):
            if value.op == "not" and isinstance(value.args[0], Form) and value.args[0].op == "not":
                return key(value.args[0].args[0], binders, depth+1)
            if value.var is not None:
                nested = binders + (value.var,)
                domain = key(value.domain, nested, depth+1)
                children = tuple(key(child, nested, depth+1) for child in value.args)
                if (value.op == "exists" and isinstance(value.domain, Ref)
                        and value.domain.sort == "kind" and children[0][:2] == ("form", "past")):
                    # Both orders say that a member of this fixed kind took
                    # part at some past time. Binder order and every inner
                    # scope remain unchanged; no witness is materialized.
                    quantified = existential_order(("form", value.op, value.var.sort, domain, children[0][2]))
                    return ("form", "past", (quantified,))
                result=("form", value.op, value.var.sort, domain, children)
                return existential_order(result) if value.op=='exists' else result
            children = tuple(key(child, binders, depth+1) for child in value.args)
            if value.op in {"and", "or"}:
                children = tuple(sorted(set(part for child in children
                    for part in (child[2] if child[:2] == ("form", value.op) else (child,)))))
            return ("form", value.op, children)
        if value is None:
            return ("none",)
        if type(value) is bool:
            return ("bool", int(value))
        if isinstance(value, str):
            return ("text", value)
        raise TypeError("Unsupported semantic term")

    return key(node)


def quantified_query(node):
    """A factual query whose unresolved truth needs quantified inference.

    Stop at attribution/modality: a quantified proposition retained inside
    those scopes is content, not a request to close its underlying domain.
    """
    if not isinstance(node, Form):
        return False
    if node.op in {"forall", "exists"}:
        return True
    return node.op in {"not", "and", "or", "past"} and any(quantified_query(child) for child in node.args)


def substitute(node, bindings):
    """Capture-safe substitution of grounded terms only; bound slots are local."""
    if any(free_vars(value) for value in bindings.values()):
        raise ValueError("Substitution values must be grounded")

    def visit(value, blocked=frozenset()):
        if isinstance(value, Var):
            if value in blocked:
                return value
            result = bindings.get(value, bindings.get(value.name, value))
            if result != value and not _compatible_sort(value.sort, result):
                raise TypeError("Substitution changes the slot's declared type")
            return result
        if isinstance(value, Atom):
            return Atom(value.predicate, tuple((role, visit(term, blocked)) for role, term in value.roles))
        if isinstance(value, Form):
            inner = blocked | {value.var} if value.var else blocked
            return Form(value.op, tuple(visit(child, inner) for child in value.args), value.var,
                        visit(value.domain, inner) if value.domain is not None else None)
        return value

    return visit(node)


def instantiate_quantifier(node, member):
    """Remove one binder, then substitute its grounded witness in body/domain."""
    if not isinstance(node, Form) or node.op not in {"forall", "exists"}:
        raise TypeError("Expected a quantified meaning")
    binding = {node.var: member}
    return substitute(node.args[0], binding), substitute(domain_of(node), binding)


def negate(node):
    return node.args[0] if isinstance(node, Form) and node.op == "not" else Form("not", (node,))


def domain_of(node):
    if isinstance(node.domain, Ref):
        return atom("isa", subject=node.var, kind=node.domain)
    return node.domain


def _compatible_sort(sort, value):
    if sort == "any":
        return True
    if isinstance(value, Ref):
        return sort == value.sort
    if isinstance(value, Number):
        return sort in {"number", "quantity", "value"}
    if isinstance(value, (Atom, Form)):
        return sort in {"proposition", "meaning"}
    if type(value) is bool:
        return sort in {"boolean", "value"}
    if isinstance(value, str):
        return sort in {"text", "literal"}
    return False


def match(pattern, actual, bindings=None, *, projection=False):
    """Typed structural unification; optional projection is not an entailment."""
    result = {} if bindings is None else dict(bindings)

    def bind(left, right):
        if isinstance(left, Var):
            if free_vars(right):
                return False
            if not _compatible_sort(left.sort, right):
                return False
            if left in result:
                return semantic_key(result[left]) == semantic_key(right)
            result[left] = right
            return True
        if isinstance(left, Atom):
            if not isinstance(right, Atom) or left.predicate != right.predicate:
                return False
            wanted, observed = dict(left.roles), dict(right.roles)
            if (not set(wanted) <= set(observed) if projection else set(wanted) != set(observed)):
                return False
            return all(bind(value, observed[role]) for role, value in wanted.items())
        # A quantified subtree is closed semantic content, not a free-variable pattern.
        if isinstance(left, Form) and left.var is not None:
            return semantic_key(left) == semantic_key(right)
        if isinstance(left, Form):
            return (isinstance(right, Form) and left.op == right.op and len(left.args) == len(right.args)
                    and all(bind(a, b) for a, b in zip(left.args, right.args)))
        return semantic_key(left) == semantic_key(right)

    return result if bind(pattern, actual) else None


def _literal(node):
    positive = True
    while isinstance(node, Form) and node.op == "not":
        node, positive = node.args[0], not positive
    return (node, positive) if isinstance(node, Atom) else None


def _condition(node):
    """A signed atom or an intact native observer scope, never its content."""
    literal=_literal(node)
    if literal is not None:return literal
    from .cognition import OBSERVATION_FORMS
    positive=True
    while isinstance(node,Form) and node.op=='not':node,positive=node.args[0],not positive
    return (node,positive) if isinstance(node,Form) and node.op in OBSERVATION_FORMS else None


def boolean_parts(node, charge=None):
    """Bounded structural guarantees: union through AND, intersection through OR.

    Other constructors are opaque; this never traverses a modal, temporal,
    negated or quantified operand. Include whole subexpressions so that a
    shared scoped proposition can survive without unwrapping its force.
    """
    remaining=2048
    def visit(n,depth):
        nonlocal remaining
        remaining-=1
        if remaining<0 or depth>48:raise WorkLimit('projection_budget')
        if charge:charge()
        key=semantic_key(n);out={key:n}
        if isinstance(n,Form) and n.op in {'and','or'}:
            children=iter(n.args);first=visit(next(children),depth+1)
            for child in children:
                other=visit(child,depth+1)
                if n.op=='and':first.update(other)
                else:first={k:v for k,v in first.items() if k in other}
            out.update(first)
        return out
    return visit(node,0)


def boolean_entails_part(parent,target):
    """Independent check of a structural guarantee, without the projection map."""
    key=semantic_key(target);remaining=2048
    def visit(n,depth):
        nonlocal remaining
        remaining-=1
        if remaining<0 or depth>48:raise WorkLimit('projection_budget')
        if semantic_key(n)==key:return True
        if isinstance(n,Form) and n.op=='and':return any(visit(c,depth+1) for c in n.args)
        if isinstance(n,Form) and n.op=='or':return all(visit(c,depth+1) for c in n.args)
        return False
    return visit(parent,0)


def _conjuncts(node):
    if isinstance(node, Form) and node.op == "and":
        return tuple(part for child in node.args for part in _conjuncts(child))
    return (node,)


def _match_literal(pattern, actual, bindings):
    left, right = _condition(pattern), _condition(actual)
    if left is None or right is None or left[1] != right[1]:
        return None
    return match(left[0], right[0], bindings)


def _fresh_binders(node):
    """Give each lexical binder a distinct rule slot without changing meaning."""
    reserved = {variable.name for variable in free_vars(node)}
    serial = 0

    def visit(value, environment=()):
        nonlocal serial
        if isinstance(value, Var):
            return next((new for old, new in reversed(environment) if old == value), value)
        if isinstance(value, Atom):
            return Atom(value.predicate, tuple((role, visit(term, environment)) for role, term in value.roles))
        if isinstance(value, Form):
            variable, inner = value.var, environment
            if variable:
                while f"_bound_{serial}" in reserved:
                    serial += 1
                renamed = Var(f"_bound_{serial}", variable.sort)
                serial += 1
                inner = environment + ((variable, renamed),)
                variable = renamed
            return Form(value.op, tuple(visit(child, inner) for child in value.args), variable,
                        visit(value.domain, inner) if value.domain is not None else None)
        return value

    return visit(node)


def _root_ids(proofs):
    return tuple(sorted({root for proof in proofs for root in proof.roots}))


def _references(node):
    """References occurring in a meaning, including all retained scopes."""
    found, pending, visited = set(), [node], 0
    while pending:
        value = pending.pop(); visited += 1
        if visited > 4096:
            raise WorkLimit('meaning_size')
        if isinstance(value, Ref):
            found.add(value)
        elif isinstance(value, Atom):
            pending.extend(term for _, term in value.roles)
        elif isinstance(value, Form):
            pending.extend(value.args)
            if value.domain is not None: pending.append(value.domain)
    return found


def _binder_signatures(node):
    """Conservative dependency signatures, never projections of scoped facts."""
    literal = _literal(node)
    if literal:
        return {(literal[0].predicate, literal[1])}
    if isinstance(node, Form) and node.op in {'and', 'or', 'exists'}:
        found = set().union(*(_binder_signatures(child) for child in node.args))
        if node.op == 'exists' and node.domain is not None:
            found.update(_binder_signatures(domain_of(node)))
        return found
    return set()


def _description_parts(node):
    if not isinstance(node,Atom) or node.predicate!='described_part':return None
    roles=dict(node.roles)
    if set(roles)!={'content','context'} or any(not isinstance(value,(Atom,Form)) for value in roles.values()):return None
    return roles


def _uses_description(proof, context, charge):
    """An inner closed derivation must actually depend on this local context."""
    pending=[proof]
    while pending:
        charge();item=pending.pop()
        if item.rule=='description_lift':continue
        if item.rule=='description_body' and len(item.premises)==1:
            parts=_description_parts(item.premises[0].conclusion)
            if parts is not None and semantic_key(parts['context'])==semantic_key(context):return True
        pending.extend(item.premises)
    return False


def _selection_proof(node, witnesses):
    """Preserve the query's conjunction tree while attaching each matched leaf."""
    leaves = iter(witnesses)

    def compose(part):
        if isinstance(part, Form) and part.op == "and":
            premises = tuple(compose(child) for child in part.args)
            return Proof(part, "and_intro", premises, _root_ids(premises))
        return next(leaves)

    return compose(node)


@dataclass(frozen=True)
class Clause:
    body: tuple
    head: object
    proof: Proof


def clause_key(clause):
    return tuple(semantic_key(part) for part in clause.body),semantic_key(clause.head)


def _clauses(node, proof):
    """Use owned nested implications without dropping any earlier premise.

    A consequent IF/forall is also retained as a closed conclusion when its
    outer variables are bound. Other native scoped heads stay intact; only
    the existing local existential elimination may use quantified witnesses.
    """
    node = _fresh_binders(node)
    conditions = [];clauses=[]
    while isinstance(node,Form) and node.op in {'forall','if'}:
        implication=node.op=='if'
        if implication:
            conditions.extend(_conjuncts(node.args[0]));node=node.args[1]
        else:
            domain=domain_of(node)
            if domain is not None:conditions.extend(_conjuncts(domain))
            node=node.args[0]
        if len(conditions)>32 or any(_condition(part) is None for part in conditions):return tuple(clauses)
        bound=frozenset().union(*(free_vars(part) for part in conditions))
        if isinstance(node,Form) and node.op in {'if','forall'}:
            if implication and conditions and free_vars(node)<=bound:
                clauses.append(Clause(tuple(conditions),node,proof))
            continue
        if not conditions:return tuple(clauses)
        heads=_conjuncts(node)
        if any(not free_vars(head)<=bound for head in heads):return tuple(clauses)
        clauses.extend(Clause(tuple(conditions),head,proof) for head in heads)
    return tuple(clauses)


class Reasoner:
    """One bounded source view. Rebuild with active roots after any revision."""

    def __init__(self, roots, max_work=4096, *, hypothetical=False, max_facts=1024,
                 runtime_self=Ref('cemm:self', 'agent'), native_observations=None,
                 runtime_epistemic=(),deferred_clauses=()):
        if type(max_work) is not int or max_work < 1:
            raise ValueError("max_work must be a positive integer")
        if type(max_facts) is not int or max_facts < 1:
            raise ValueError("max_facts must be a positive integer")
        self.max_facts=max_facts
        self.runtime_self=runtime_self
        self.runtime_epistemic=frozenset(runtime_epistemic)
        # Query-local observations have a separate proof rule. Merely choosing
        # the source authority string "observation" cannot create one.
        self.native_observations=dict(native_observations or {})
        self.deferred_clauses=frozenset(deferred_clauses)|frozenset(
            key for observation in self.native_observations.values()
            for key in observation.deferred_clauses)
        self.max_work, self.work, self.complete = max_work, 0, True
        self.hypothetical = hypothetical is True
        self.roots = {}
        self.facts, self.index, self.rules = {}, defaultdict(list), []
        self.scope_index=defaultdict(list)
        self.observer_index=defaultdict(list)
        self.role_index=defaultdict(list)
        self._opened_existentials = frozenset()
        self._binder_depth = 0
        self._binder_forbidden_names = frozenset()
        self._opened_contexts = frozenset()
        self._context_depth = 0
        self._query_limits = []
        self.reasons = []
        try:
            for root in roots:
                self._charge()
                if root.id in self.roots:
                    raise ValueError("Evidence root IDs must be unique")
                self.roots[root.id] = root
                if root.authority not in {"source", "definition", "reviewed", "observation"} and not (self.hypothetical and root.authority=="assumption"):
                    continue
                semantic_key(root.node)
                observation=self.native_observations.get(root.id)
                rule=('native_observation' if observation is not None and
                      observation.conclusion==root.node else 'source')
                proof = Proof(root.node, rule, (), (root.id,))
                if not free_vars(root.node) or quoted_inquiry(root.node):
                    self._add(proof)
                self.rules.extend(_clauses(root.node, proof))
            self._close()
        except WorkLimit as exc:
            self.complete = False
            self.reasons.append(str(exc))
        self.build_work = self.work

    @classmethod
    def relevant(cls, roots, queries, *, max_work=SOURCE_REASONING_WORK,
                 max_facts=SOURCE_REASONING_FACTS, hypothetical=False,
                 runtime_self=Ref('cemm:self', 'agent'),runtime_epistemic=()):
        """Conservative goal slice for closed source queries.

        Scan all roots before claiming completeness. Include both signs,
        Boolean source projections and transitive predicate dependencies of
        Horn rules. Opaque scopes stay opaque. Open/quantified queries fall
        back to full closure. This is selection, not additional inference.
        """
        if type(max_work) is not int or max_work < 1 or type(max_facts) is not int or max_facts < 1:
            raise ValueError('positive integer reasoning budgets required')
        queries=tuple(queries)
        wanted=set();work=0;scanned=0;included=set();root_rows=[];reference_names=set()
        producers=defaultdict(list);rule_producers=defaultdict(list);dependencies=defaultdict(set)
        def charge():
            nonlocal work
            if work>=max_work:raise WorkLimit('relevance_budget_exhausted')
            work+=1
        def signature(node):
            literal=_literal(node)
            if literal:
                return ('predicate',literal[0].predicate) if free_vars(literal[0]) else ('literal',semantic_key(literal[0]))
            condition=_condition(node)
            if condition is not None and free_vars(node):return ('observer_scope',condition[0].op)
            return ('term',semantic_key(node))
        def demand(node):
            if free_vars(node):return False
            # Inner dependencies can include quantified bodies and rules with
            # another predicate. A scoped query needs the bounded full source
            # view; selecting only described_part literals would erase them.
            if _description_parts(node) is not None:return False
            wanted.add(signature(node));wanted.add(signature(negate(node)))
            if isinstance(node,Form):
                if node.op in {'and','or','not'}:return all(demand(c) for c in node.args)
                # A scoped consequent may contain bound outer slots. Its
                # exact instantiated key cannot select the unbound source
                # rule, so retain the existing bounded full-source view.
                return False
            return True
        try:closed=all(demand(q) for q in queries)
        except WorkLimit:closed=False
        if not closed:
            return cls(roots,max_work=max_work,max_facts=max_facts,hypothetical=hypothetical,
                       runtime_self=runtime_self,runtime_epistemic=runtime_epistemic)
        def outputs(node):
            # Exact grounded literals need not import every fact bearing the
            # same predicate. Wildcard rule-body roles still select by predicate.
            # Union over OR is conservative; closure decides entailment.
            charge();yield signature(node)
            literal=_literal(node)
            if literal:yield ('predicate',literal[0].predicate)
            condition=_condition(node)
            if condition is not None and isinstance(condition[0],Form):yield ('observer_scope',condition[0].op)
            if isinstance(node,Form):
                if node.op in {'and','or'}:
                    for child in node.args:yield from outputs(child)
                elif node.op=='not' and isinstance(node.args[0],Form) and node.args[0].op=='not':
                    yield from outputs(node.args[0].args[0])
                elif node.op=='exists':
                    # Index possible dependencies without asserting a witness
                    # or stripping the existential from the retained source.
                    for predicate, _ in _binder_signatures(node):
                        yield ('predicate', predicate)
        failed=None;seen=set()
        try:
            for root in roots:
                charge()
                if root.id in seen:raise ValueError('Evidence root IDs must be unique')
                seen.add(root.id);scanned+=1
                reference_names.update(ref.name for ref in _references(root.node))
                if root.authority not in {'source','definition','reviewed','observation'} and not (hypothetical and root.authority=='assumption'):continue
                row=len(root_rows);root_rows.append(root)
                keys=set(outputs(root.node))
                if isinstance(root.node,Form) and root.node.op in {'if','forall'}:
                    proof=Proof(root.node,'source',(),(root.id,))
                    for rule in _clauses(root.node,proof):
                        charge()
                        literal=_literal(rule.head)
                        heads=(('predicate',literal[0].predicate),) if literal is not None else outputs(rule.head)
                        for head in heads:
                            rule_producers[head].append(row)
                            dependencies[head].update(signature(part) for part in rule.body)
                for key in keys:producers[key].append(row)
            pending=sorted(wanted,key=repr);visited=set()
            while pending:
                charge();key=pending.pop()
                if key in visited:continue
                visited.add(key)
                for row in producers.get(key,()):charge();included.add(row)
                rule_key=('predicate',key[1][1]) if key[0]=='literal' else key
                for row in rule_producers.get(rule_key,()):charge();included.add(row)
                for dep in sorted(dependencies.get(rule_key,()),key=repr):
                    if dep not in visited:pending.append(dep)
        except WorkLimit as exc:failed=str(exc)
        remaining=max_work-work
        chosen=[root for i,root in enumerate(root_rows) if i in included]
        reasoner=cls(chosen if remaining>0 else (),max_work=max(1,remaining),
                     max_facts=max_facts,hypothetical=hypothetical,runtime_self=runtime_self,
                     runtime_epistemic=runtime_epistemic)
        if failed or remaining<=0:
            reasoner.complete=False;reasoner.reasons.append(failed or 'relevance_budget_exhausted')
        reasoner.build_work+=work
        reasoner.max_work=max_work # separate bounded query/proof allowance
        reasoner.relevance={'roots_scanned':scanned,'roots_selected':len(chosen),
                            'scan_work':work,'scan_complete':failed is None and remaining>0,
                            'fact_limit':max_facts,'work_limit':max_work}
        reasoner.relevant_queries={semantic_key(q) for q in queries}
        reasoner._binder_forbidden_names=frozenset(reference_names)
        return reasoner

    def _charge(self, count=1):
        self.work += count
        if self.work > self.max_work:
            raise WorkLimit("work_budget_exhausted")

    def _add(self, proof):
        self._charge()
        from .cognition import reserved_runtime_literal
        if (reserved_runtime_literal(proof.conclusion, self.runtime_self,self.runtime_epistemic) and
                not (proof.rule=='native_observation' and len(proof.roots)==1 and
                     proof.roots[0] in self.native_observations and
                     self.native_observations[proof.roots[0]].conclusion==proof.conclusion)):
            return False
        key = semantic_key(proof.conclusion)
        if key in self.facts:
            return False
        if len(self.facts) >= self.max_facts:
            raise WorkLimit("fact_budget_exhausted")
        self.facts[key] = proof
        literal = _literal(proof.conclusion)
        if literal and not quoted_inquiry(proof.conclusion):
            self.index[literal[0].predicate, literal[1]].append(proof)
            for role, value in literal[0].roles:
                self.role_index[literal[0].predicate,literal[1],role,semantic_key(value)].append(proof)
        elif isinstance(proof.conclusion,Form):
            self.scope_index[proof.conclusion.op].append(proof)
            condition=_condition(proof.conclusion)
            if condition is not None:
                self.observer_index[condition[0].op,condition[1]].append(proof)
        node = proof.conclusion
        if isinstance(node, Form) and node.op == "and":
            for child in node.args:
                self._add(Proof(child, "and_elim", (proof,), proof.roots))
        elif isinstance(node, Form) and node.op == "or":
            for part_key,part in boolean_parts(node,self._charge).items():
                if part_key!=key:self._add(Proof(part,"boolean_common",(proof,),proof.roots))
        elif isinstance(node, Form) and node.op == "not" and isinstance(node.args[0], Form) and node.args[0].op == "not":
            self._add(Proof(node.args[0].args[0], "double_neg", (proof,), proof.roots))
        return True

    def _solutions(self, patterns, bindings=None, proofs=(), *, structural=False):
        if len(patterns) > 32:
            raise WorkLimit("join_depth_exhausted")
        if not patterns:
            yield ({} if bindings is None else bindings), proofs
            return
        literal=_literal(patterns[0])
        if literal:
            pattern,positive=literal
            rows=self.index.get((pattern.predicate,positive),())
            # A grounded role is a lossless selector, not a semantic score.
            # Reuse the same canonical equality as match(). The smallest
            # bucket preserves insertion order and avoids scanning unrelated
            # taxonomy/relationship facts for each recursive join.
            for role,value in pattern.roles:
                self._charge()
                term=(bindings or {}).get(value,value) if isinstance(value,Var) else value
                if not free_vars(term):
                    bucket=self.role_index.get((pattern.predicate,positive,role,semantic_key(term)),())
                    if len(bucket)<len(rows):rows=bucket
                    if not rows:break
        elif _condition(patterns[0]) is not None:
            pattern,positive=_condition(patterns[0])
            rows=self.observer_index.get((pattern.op,positive),())
        elif structural and isinstance(patterns[0],Form):
            pattern=patterns[0];rows=self.scope_index.get(pattern.op,())
        else:return
        for proof in tuple(rows):
            self._charge()
            selected=(_match_literal(patterns[0],proof.conclusion,bindings)
                      if _condition(patterns[0]) is not None else match(pattern,proof.conclusion,bindings))
            if selected is not None:
                yield from self._solutions(patterns[1:], selected, proofs + (proof,),structural=structural)

    def _close(self):
        changed = True
        while changed:
            changed = False
            for clause in self.rules:
                self._charge()
                if clause_key(clause) in self.deferred_clauses:continue
                for bindings, witnesses in self._solutions(clause.body):
                    conclusion = substitute(clause.head, bindings)
                    if free_vars(conclusion):
                        continue
                    premises = (clause.proof,) + witnesses
                    changed |= self._add(Proof(conclusion, "rule", premises, _root_ids(premises)))

    def _lookup(self, node, positive=True):
        target = node if positive else negate(node)
        # Roles can encode constraints, not merely existential participants.
        # Dropping count=0, a temporal condition or a bound can change meaning.
        # A reviewed rule must explicitly license any role abstraction.
        return self.facts.get(semantic_key(target))

    def _existential_consequences(self, target, yes=None, no=None):
        """Discharge local eigenconstants after computing a closed consequence.

        The local branch borrows already valid native proofs and relevant Horn
        rules. Neither its witness nor its assumptions enter this reasoner's
        roots/fact cache. Independent existential sources get distinct local
        witnesses, and all returned derivations retain their original roots.
        """
        candidates = tuple(self.scope_index.get('exists', ()))
        if not candidates or free_vars(target):
            return yes, no
        if getattr(self,'relevance',{}).get('scan_complete') is False:
            # A truncated relevance scan cannot establish freshness against
            # omitted real evidence. Existing independent support stays usable.
            self._query_limits.append('binder_freshness_unavailable')
            return yes, no
        wanted = (_binder_signatures(target) if yes is None else set())
        if no is None: wanted |= _binder_signatures(negate(target))
        if not wanted: return yes, no
        selected_rules = []
        pending = set(wanted)
        while pending:
            goal = pending.pop()
            for rule in self.rules:
                self._charge()
                if goal not in _binder_signatures(rule.head):
                    continue
                if rule not in selected_rules: selected_rules.append(rule)
                for part in rule.body:
                    literal = _literal(part)
                    key = (literal[0].predicate, literal[1])
                    if key not in wanted: wanted.add(key); pending.add(key)
        relevant_sources = []
        for proof in candidates:
            self._charge()
            key = semantic_key(proof.conclusion)
            if key not in self._opened_existentials and _binder_signatures(proof.conclusion) & wanted:
                relevant_sources.append(proof)
        if not relevant_sources: return yes, no
        if self._binder_depth >= 8:
            self._query_limits.append('binder_depth_exhausted')
            return yes, no
        names = set(self._binder_forbidden_names) | {ref.name for ref in _references(target)}
        for root in self.roots.values():
            self._charge()
            names.update(ref.name for ref in _references(root.node))
        borrowed = {}
        for rule in selected_rules:
            borrowed.setdefault(semantic_key(rule.proof.conclusion), rule.proof)
        for signature in sorted(wanted):
            for proof in self.index.get(signature, ()):
                self._charge()
                borrowed.setdefault(semantic_key(proof.conclusion), proof)
        # Nested existentials remain closed source facts until their own local
        # scope is opened; they are never merged by a shared variable spelling.
        for proof in candidates:
            if _binder_signatures(proof.conclusion) & wanted:
                borrowed.setdefault(semantic_key(proof.conclusion), proof)
        for source in relevant_sources:
            self._charge()
            quantified = source.conclusion
            serial = 0
            while f'@bound:{self._binder_depth}:{serial}' in names: serial += 1
            witness = Ref(f'@bound:{self._binder_depth}:{serial}', quantified.var.sort)
            names.add(witness.name)
            body, domain = instantiate_quantifier(quantified, witness)
            scope = Proof(atom('bound_assumption', witness=witness, content=quantified),
                          'exists_scope', (source,), source.roots)
            local_proofs = list(borrowed.values())
            local_proofs.append(Proof(body, 'exists_body', (scope,), scope.roots))
            if domain is not None:
                local_proofs.append(Proof(domain, 'exists_domain', (scope,), scope.roots))
            forbidden_ids = set(self.roots) | set(_root_ids(local_proofs))
            local_roots = []
            for i, proof in enumerate(local_proofs):
                identifier = f'@binder-local:{self._binder_depth}:{i}'
                while identifier in forbidden_ids: identifier += ':'
                forbidden_ids.add(identifier)
                authority='observation' if proof.rule=='native_observation' else 'assumption'
                local_roots.append(Root(identifier, 'binder-local inference', '', proof.conclusion, authority))
            mapping = {root.id: proof for root, proof in zip(local_roots, local_proofs)}
            observations={identifier:self.native_observations[proof.roots[0]]
                          for identifier,proof in mapping.items()
                          if proof.rule=='native_observation' and proof.roots[0] in self.native_observations}
            remaining = self.max_work - self.work
            if remaining < 1: raise WorkLimit('work_budget_exhausted')
            branch = Reasoner(local_roots, max_work=remaining, max_facts=self.max_facts,
                              hypothetical=True, runtime_self=self.runtime_self,
                              native_observations=observations,runtime_epistemic=self.runtime_epistemic,
                              deferred_clauses=self.deferred_clauses)
            self._charge(branch.build_work)
            branch._opened_existentials = self._opened_existentials | {semantic_key(quantified)}
            branch._binder_depth = self._binder_depth + 1
            branch._binder_forbidden_names = frozenset(names)
            branch._opened_contexts = self._opened_contexts
            branch._context_depth = self._context_depth
            remaining = self.max_work - self.work
            if remaining < 1: raise WorkLimit('work_budget_exhausted')
            branch.max_work = remaining
            answer = branch.query(target)
            self._charge(branch.work)
            if not branch.complete:
                self._query_limits.extend(branch.reasons)
            self._query_limits.extend(reason for reason in answer.reasons
                                      if 'exhausted' in reason or reason == 'meaning_size')
            memo = {}
            def restore(proof):
                marker = id(proof)
                if marker in memo: return memo[marker]
                if proof.rule in {'source','native_observation'} and len(proof.roots) == 1 and proof.roots[0] in mapping:
                    result = mapping[proof.roots[0]]
                else:
                    premises = tuple(restore(p) for p in proof.premises)
                    result = Proof(proof.conclusion, proof.rule, premises, _root_ids(premises))
                memo[marker] = result
                return result
            for proof in answer.proof:
                restored = restore(proof)
                # A local name may occur inside the discharged derivation, but
                # never in the returned conclusion or an open selection row.
                if witness in _references(restored.conclusion): continue
                result = Proof(restored.conclusion, 'exists_elim', (scope, restored),
                               _root_ids((scope, restored)))
                if semantic_key(result.conclusion) == semantic_key(target): yes = yes or result
                elif semantic_key(result.conclusion) == semantic_key(negate(target)): no = no or result
            if yes is not None and no is not None: break
        return yes, no

    def _described_consequences(self, target, yes=None, no=None):
        """Compute under one exact retained context and discharge it intact.

        Only positive owned descriptions with that context become local
        premises. All native rules and binder inference run in a disposable
        reasoner. No body, witness, hypothesis or new source enters this view.
        """
        parts=_description_parts(target)
        if parts is None or yes is not None or free_vars(target):return yes,no
        context,content=parts['context'],parts['content'];key=semantic_key(context)
        if key in self._opened_contexts:return yes,no
        if self._context_depth>=8:
            self._query_limits.append('description_depth_exhausted');return yes,no
        if getattr(self,'relevance',{}).get('scan_complete') is False:
            self._query_limits.append('description_sources_unavailable');return yes,no
        names=set(self._binder_forbidden_names)
        # Unadmitted/irrelevant roots cannot become premises, but their names
        # still constrain every local eigenconstant's independent freshness.
        for root in self.roots.values():
            self._charge();names.update(ref.name for ref in _references(root.node))
        local={}
        for proof in self.index.get(('described_part',True),()):
            self._charge();owned=_description_parts(proof.conclusion)
            if owned is not None and semantic_key(owned['context'])==key:
                body=owned['content']
                local.setdefault(semantic_key(body),Proof(body,'description_body',(proof,),proof.roots))
        if not local:return yes,no
        for proof in self.facts.values():
            self._charge();local.setdefault(semantic_key(proof.conclusion),proof)
        for rule in self.rules:
            self._charge();local.setdefault(semantic_key(rule.proof.conclusion),rule.proof)
        forbidden=set(self.roots)|set(_root_ids(local.values()));roots=[];mapping={}
        for i,proof in enumerate(local.values()):
            self._charge();identifier=f'@description-local:{self._context_depth}:{i}'
            while identifier in forbidden:identifier+=':'
            forbidden.add(identifier)
            authority='observation' if proof.rule=='native_observation' else 'assumption'
            roots.append(Root(identifier,'description-local inference','',proof.conclusion,authority))
            mapping[identifier]=proof
        observations={identifier:self.native_observations[proof.roots[0]]
                      for identifier,proof in mapping.items()
                      if proof.rule=='native_observation' and proof.roots[0] in self.native_observations}
        remaining=self.max_work-self.work
        if remaining<1:raise WorkLimit('work_budget_exhausted')
        branch=Reasoner(roots,max_work=remaining,max_facts=self.max_facts,hypothetical=True,
                        runtime_self=self.runtime_self,native_observations=observations,
                        runtime_epistemic=self.runtime_epistemic,deferred_clauses=self.deferred_clauses)
        self._charge(branch.build_work)
        branch._opened_contexts=self._opened_contexts|{key}
        branch._context_depth=self._context_depth+1
        branch._opened_existentials=self._opened_existentials
        branch._binder_depth=self._binder_depth
        branch._binder_forbidden_names=frozenset(names)
        remaining=self.max_work-self.work
        if remaining<1:raise WorkLimit('work_budget_exhausted')
        branch.max_work=remaining
        answer=branch.query(content);self._charge(branch.work)
        if not branch.complete:self._query_limits.extend(branch.reasons)
        self._query_limits.extend(reason for reason in answer.reasons
                                  if 'exhausted' in reason or reason=='meaning_size')
        memo={}
        def restore(proof):
            marker=id(proof)
            if marker in memo:return memo[marker]
            self._charge()
            if proof.rule in {'source','native_observation'} and len(proof.roots)==1 and proof.roots[0] in mapping:
                result=mapping[proof.roots[0]]
            else:
                premises=tuple(restore(child) for child in proof.premises)
                result=Proof(proof.conclusion,proof.rule,premises,_root_ids(premises))
            memo[marker]=result;return result
        for proof in answer.proof:
            if semantic_key(proof.conclusion)!=semantic_key(content):continue
            restored=restore(proof)
            if _uses_description(restored,context,self._charge):
                yes=Proof(target,'description_lift',(restored,),restored.roots);break
        # A denial *inside* the description is not a denial of its ownership
        # wrapper. Signed inner content remains an explicitly scoped query.
        return yes,no

    def _evaluate(self, node, depth=0):
        self._charge()
        if depth > 32:
            raise WorkLimit("query_depth_exhausted")
        yes, no = self._lookup(node), self._lookup(node, False)
        if isinstance(node, Atom):
            yes,no=self._existential_consequences(node, yes, no)
            return self._described_consequences(node,yes,no)
        if node.op == "not":
            child_yes, child_no = self._evaluate(node.args[0], depth+1)
            return yes or child_no, no or child_yes
        if node.op in {"and", "or"}:
            parts = [self._evaluate(child, depth+1) for child in node.args]
            if node.op == "and":
                if yes is None and all(pair[0] for pair in parts):
                    premises = tuple(pair[0] for pair in parts)
                    yes = Proof(node, "and_intro", premises, _root_ids(premises))
                if no is None and any(pair[1] for pair in parts):
                    premise = next(pair[1] for pair in parts if pair[1])
                    no = Proof(negate(node), "and_refute", (premise,), premise.roots)
            else:
                if yes is None and any(pair[0] for pair in parts):
                    premise = next(pair[0] for pair in parts if pair[0])
                    yes = Proof(node, "or_intro", (premise,), premise.roots)
                if no is None and all(pair[1] for pair in parts):
                    premises = tuple(pair[1] for pair in parts)
                    no = Proof(negate(node), "or_refute", premises, _root_ids(premises))
        elif node.op in {"forall", "exists"}:
            restrictor = domain_of(node)
            if restrictor is None:
                if node.op == 'exists':
                    # A body witness suffices for an unrestricted existential;
                    # no implicit class membership is introduced.
                    for bindings, witnesses in self._solutions(_conjuncts(node.args[0]), structural=True):
                        if node.var not in bindings: continue
                        body, _ = instantiate_quantifier(node, bindings[node.var])
                        support = _selection_proof(body, witnesses)
                        yes = yes or Proof(node, 'exists_intro', (support,), support.roots)
                    return self._existential_consequences(node, yes, no)
                return yes, no
            conditions = _conjuncts(restrictor)
            if any(_literal(part) is None for part in conditions):
                return yes, no
            for bindings, domain_proofs in self._solutions(conditions):
                if node.var not in bindings:
                    continue
                body, _ = instantiate_quantifier(node, bindings[node.var])
                support, denial = self._evaluate(body, depth+1)
                if node.op == "exists" and support is not None and yes is None:
                    premises = domain_proofs + (support,)
                    yes = Proof(node, "exists_intro", premises, _root_ids(premises))
                if node.op == "forall" and denial is not None and no is None:
                    premises = domain_proofs + (denial,)
                    no = Proof(negate(node), "forall_refute", premises, _root_ids(premises))
        return self._existential_consequences(node, yes, no)

    def query(self, node):
        self.work = 0
        self._query_limits = []
        reasons, bindings = list(self.reasons), []
        selections, disputed_selections, binding_results = [], [], []
        yes = no = None
        complete = self.complete
        try:
            semantic_key(node)
            if hasattr(self,'relevant_queries') and semantic_key(node) not in self.relevant_queries:
                complete=False;reasons.append('outside_relevance_slice')
            if isinstance(node, Form) and node.op == "question":
                node = node.args[0]
            if quoted_inquiry(node) and self._lookup(node) is not None:
                yes=self._lookup(node)
            elif free_vars(node):
                variables = free_vars(node)
                if len({variable.name for variable in variables}) != len(variables):
                    return Answer("unknown", False, node, reasons=["free_variable_names_must_be_distinct"])
                literals = _conjuncts(node)
                def open_quantifier(value,bound=frozenset()):
                    if isinstance(value,Atom):return any(open_quantifier(v,bound) for _,v in value.roles)
                    if isinstance(value,Form):
                        # A nested binder can refer to an enclosing binder.
                        # Those slots remain closed semantic content; only a
                        # genuinely free selection inside the quantifier is
                        # outside the supported structural matching fragment.
                        if value.var and free_vars(value)-bound:return True
                        inner=bound|{value.var} if value.var else bound
                        return any(open_quantifier(v,inner) for v in value.args)
                    return False
                if any(open_quantifier(part) for part in literals):
                    reasons.append("unsupported_open_query")
                    complete = False
                else:
                    # Select an explicitly retained scoped meaning by its full
                    # structure. Its wrapper remains in the query and proof;
                    # capability, report and purpose never promote children.
                    seen_bindings=set()
                    for found, proofs in self._solutions(literals,structural=True):
                        row = {variable.name: encode(value) for variable, value in found.items()}
                        key=tuple(sorted((variable.name,semantic_key(value)) for variable,value in found.items()))
                        if key in seen_bindings:continue
                        seen_bindings.add(key)
                        concrete=substitute(node,found)
                        witness=_selection_proof(concrete,proofs)
                        # A selection is a concrete proposition. Inspect its
                        # opposite under the same scope and the same work
                        # allowance; a disputed value is not a clean binding.
                        # Independent clean alternatives remain available.
                        opposite=self._lookup(concrete,False)
                        checked=complete;limits=len(self._query_limits)
                        try:
                            _,negative=self._evaluate(concrete)
                            opposite=negative or opposite
                        except WorkLimit as exc:
                            reasons.append(str(exc));complete=False;checked=False
                        checked=checked and len(self._query_limits)==limits
                        state='conflict' if opposite is not None else 'supported'
                        binding_results.append({'binding':row,'query':encode(concrete),'status':state,
                            'opposite_check_complete':checked,'positive_roots':list(witness.roots),
                            'negative_roots':list(opposite.roots) if opposite is not None else []})
                        if opposite is not None:
                            disputed_selections.extend((witness,opposite))
                            if 'conflicting_bindings' not in reasons:reasons.append('conflicting_bindings')
                        else:
                            bindings.append(row);selections.append(witness);yes=yes or witness
                        if not checked and self.work>=self.max_work:break
            else:
                # Keep an already available exact proof if later hypothetical
                # exploration exhausts its allowance while checking the other sign.
                yes, no = self._lookup(node), self._lookup(node, False)
                yes, no = self._evaluate(node)
                if yes is None and no is None and quantified_query(node):
                    # Known members never exhaust an open domain. Exact
                    # scoped evidence, an existential witness or a universal
                    # counterexample can settle the supported fragment.
                    reasons.append("quantifier_closure_unavailable")
                    complete = False
        except WorkLimit as exc:
            reasons.append(str(exc))
            complete = False
        if self._query_limits:
            complete = False
            reasons.extend(reason for reason in self._query_limits if reason not in reasons)
        proofs = selections or disputed_selections or [proof for proof in (yes, no) if proof is not None]
        evidence = [encode(self.roots[key]) for key in _root_ids(proofs)]
        status = ("supported" if bindings else "conflict") if binding_results else (
            "conflict" if yes and no else "supported" if yes else "denied" if no else "unknown")
        return Answer(status, complete, node, evidence, proofs, reasons, bindings,binding_results=binding_results)

    def verify(self, proof):
        return verify(proof, self.roots.values(), max_work=self.max_work,
                      hypothetical=self.hypothetical, runtime_self=self.runtime_self,
                      native_observations=self.native_observations,
                      runtime_epistemic=self.runtime_epistemic,deferred_clauses=self.deferred_clauses)


def proof_dependency_status(reasoner, proofs, *, cache=None, limit=64):
    """Inspect a returned derivation without certifying or suppressing it.

    Disputed intermediate literals remain explicit; unrelated incomplete search
    is not a refutation. This inspects the retained proof, not all alternative
    justifications for the same result.
    """
    cache={} if cache is None else cache
    stack=[(proof,()) for proof in proofs];seen=set();conflicts=[];incomplete=False
    context_cache={};work=0
    def charge():
        nonlocal work
        work+=1
        if work>limit*64:raise WorkLimit('dependency_context_budget')
    def contextual(proof,contexts):
        term=proof.conclusion
        for context in contexts:
            key=(id(proof),semantic_key(context))
            if key not in context_cache:context_cache[key]=_uses_description(proof,context,charge)
            if context_cache[key]:term=atom('described_part',content=term,context=context)
        return term
    def owned_opposite(term):
        parts=_description_parts(term)
        if parts is None:return negate(term)
        return atom('described_part',content=owned_opposite(parts['content']),context=parts['context'])
    while stack:
        proof,contexts=stack.pop()
        try:charge();term=contextual(proof,contexts)
        except WorkLimit:incomplete=True;break
        # A discharge and its inner proof can describe the same contextual
        # conclusion. Inspect the inner premises even when that conclusion
        # has already been checked in the outer view.
        parts=_description_parts(proof.conclusion) if proof.rule=='description_lift' else None
        nested=(parts['context'],*contexts) if parts is not None else contexts
        stack.extend((child,nested) for child in proof.premises)
        key=semantic_key(term)
        if key in seen:continue
        if len(seen)>=limit:incomplete=True;break
        seen.add(key)
        if free_vars(term) or not (isinstance(term,Atom) or isinstance(term,Form) and term.op=='not' and isinstance(term.args[0],Atom)):continue
        if key not in cache:
            a=reasoner.query(term);status,complete=a.status,a.complete
            if _description_parts(term) is not None:
                # Opposing content inside C is not NOT(ownership-in-C).
                # Compare both inner signs while preserving every exact
                # context; never ask about the local premise as a bare fact.
                opposite=reasoner.query(owned_opposite(term))
                if status in {'supported','conflict'} and opposite.status in {'supported','conflict'}:status='conflict'
                complete=complete and opposite.complete
            cache[key]=(status,complete)
        status,complete=cache[key]
        if status=='conflict':conflicts.append(encode(term))
        if not complete:incomplete=True
    return conflicts,not incomplete


def verify(proof, roots, max_work=4096, *, hypothetical=False,
           runtime_self=Ref('cemm:self', 'agent'), native_observations=None,
           runtime_epistemic=(),deferred_clauses=()):
    """Independently check an emitted derivation, rather than its membership in a cache."""
    sources = {root.id: root for root in roots}
    observations={} if native_observations is None else native_observations
    deferred=frozenset(deferred_clauses)|frozenset(
        key for observation in observations.values() for key in observation.deferred_clauses)
    count = 0

    def equal(a, b):
        return semantic_key(a) == semantic_key(b)

    def checked(item, depth=0, scopes=()):
        nonlocal count
        count += 1
        if count > max_work or depth > 64 or not isinstance(item, Proof):
            return False
        from .cognition import reserved_runtime_literal
        if item.rule=='native_observation':
            if item.premises or len(item.roots)!=1:return False
            identifier=item.roots[0]
            source=sources.get(identifier);observation=observations.get(identifier)
            return (source is not None and observation is not None and
                    source.authority=='observation' and
                    equal(item.conclusion,source.node) and
                    equal(item.conclusion,observation.conclusion) and
                    observation.verify())
        if reserved_runtime_literal(item.conclusion, runtime_self,runtime_epistemic):
            return False
        if item.rule == "source":
            if item.premises or len(item.roots) != 1 or item.roots[0] not in sources:
                return False
            root = sources[item.roots[0]]
            return (root.authority in {"source", "definition", "reviewed", "observation"} or hypothetical is True and root.authority=="assumption") and equal(item.conclusion, root.node)
        if not item.premises or tuple(sorted(set(item.roots))) != _root_ids(item.premises):
            return False
        if item.rule=='description_lift':
            parts=_description_parts(item.conclusion)
            if (parts is None or free_vars(item.conclusion) or len(item.premises)!=1
                    or not equal(parts['content'],item.premises[0].conclusion)):
                return False
            def charge_context():
                nonlocal count
                count+=1
                if count>max_work:raise WorkLimit('proof_budget_exhausted')
            if not _uses_description(item.premises[0],parts['context'],charge_context):return False
            return checked(item.premises[0],depth+1,scopes+(item,))
        if item.rule == 'exists_elim':
            if len(item.premises) != 2: return False
            scope, result = item.premises
            if (scope.rule != 'exists_scope' or len(scope.premises) != 1
                    or not isinstance(scope.conclusion, Atom)
                    or scope.conclusion.predicate != 'bound_assumption'):
                return False
            roles = dict(scope.conclusion.roles)
            if set(roles) != {'witness', 'content'}: return False
            witness, quantified = roles['witness'], roles['content']
            if (not isinstance(quantified, Form) or quantified.op != 'exists'
                    or not isinstance(witness, Ref) or witness.sort != quantified.var.sort
                    or not equal(scope.premises[0].conclusion, quantified)
                    or scope.roots != scope.premises[0].roots
                    or witness in _references(item.conclusion)
                    or not equal(item.conclusion, result.conclusion)):
                return False
            # Freshness is checked against all real evidence and outer local
            # scopes, independently of the generation algorithm's chosen name.
            if any(witness in _references(root.node) for root in sources.values()): return False
            if any(witness in _references(parent.conclusion) for parent in scopes): return False
            if not checked(scope.premises[0], depth+1, scopes): return False
            return checked(result, depth+1, scopes + (scope,))
        if item.rule == 'exists_scope':
            return any(item == scope for scope in scopes)
        if not all(checked(child, depth+1, scopes) for child in item.premises):
            return False
        node, premises = item.conclusion, item.premises
        parent = premises[0].conclusion
        if item.rule=='description_body':
            parts=_description_parts(parent)
            return (len(premises)==1 and parts is not None and equal(node,parts['content'])
                    and any(scope.rule=='description_lift' and
                            equal(_description_parts(scope.conclusion)['context'],parts['context'])
                            for scope in scopes))
        if item.rule in {'exists_body', 'exists_domain'}:
            if len(premises) != 1 or premises[0].rule != 'exists_scope': return False
            roles = dict(parent.roles)
            body, domain = instantiate_quantifier(roles['content'], roles['witness'])
            expected = body if item.rule == 'exists_body' else domain
            return expected is not None and equal(node, expected)
        if item.rule == "and_elim":
            return len(premises) == 1 and isinstance(parent, Form) and parent.op == "and" and any(equal(node, x) for x in parent.args)
        if item.rule == "boolean_common":
            return (len(premises)==1 and isinstance(parent,Form) and parent.op=='or'
                    and boolean_entails_part(parent,node))
        if item.rule == "double_neg":
            return len(premises) == 1 and equal(node, parent)
        if item.rule == "rule":
            for clause in _clauses(parent, premises[0]):
                if clause_key(clause) in deferred:continue
                if len(clause.body) != len(premises)-1:
                    continue
                binding = {}
                for wanted, actual in zip(clause.body, premises[1:]):
                    binding = _match_literal(wanted, actual.conclusion, binding)
                    if binding is None:
                        break
                if binding is not None and equal(substitute(clause.head, binding), node):
                    return True
            return False
        if item.rule == "and_intro":
            return isinstance(node, Form) and node.op == "and" and len(node.args) == len(premises) and all(equal(a, b.conclusion) for a, b in zip(node.args, premises))
        if item.rule == "or_intro":
            return len(premises) == 1 and isinstance(node, Form) and node.op == "or" and any(equal(parent, child) for child in node.args)
        if item.rule in {"and_refute", "or_refute"}:
            if not isinstance(node, Form) or node.op != "not" or not isinstance(node.args[0], Form):
                return False
            inner = node.args[0]
            if item.rule == "and_refute":
                return inner.op == "and" and len(premises) == 1 and any(equal(parent, negate(child)) for child in inner.args)
            return inner.op == "or" and len(inner.args) == len(premises) and all(equal(negate(a), b.conclusion) for a, b in zip(inner.args, premises))
        if item.rule in {"exists_intro", "forall_refute"}:
            quantified = node if item.rule == "exists_intro" else node.args[0] if isinstance(node, Form) and node.op == "not" else None
            if not isinstance(quantified, Form) or quantified.op != ("exists" if item.rule == "exists_intro" else "forall"):
                return False
            domain = domain_of(quantified)
            if domain is None:
                if item.rule != 'exists_intro' or len(premises) != 1: return False
                binding = match(quantified.args[0], premises[0].conclusion)
                if binding is None or quantified.var not in binding: return False
                body, _ = instantiate_quantifier(quantified, binding[quantified.var])
                return equal(body, premises[0].conclusion)
            patterns = _conjuncts(domain)
            if len(premises) != len(patterns)+1:
                return False
            binding = {}
            for wanted, actual in zip(patterns, premises[:-1]):
                binding = _match_literal(wanted, actual.conclusion, binding)
                if binding is None:
                    return False
            if quantified.var not in binding:
                return False
            body, _ = instantiate_quantifier(quantified, binding[quantified.var])
            return equal(premises[-1].conclusion, body if item.rule == "exists_intro" else negate(body))
        return False

    try:
        return checked(proof)
    except (ValueError, TypeError, WorkLimit, RecursionError):
        return False
