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
    binder commutes with past existential scope over a fixed kind domain. This
    does not move negation, universals, modality or time-dependent restrictors.
    This is semantic equality, not an entity alias or evidence identity. Bounds
    count expanded occurrences.
    """
    visited = 0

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
                    quantified = ("form", value.op, value.var.sort, domain, children[0][2])
                    return ("form", "past", (quantified,))
                return ("form", value.op, value.var.sort, domain, children)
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
    left, right = _literal(pattern), _literal(actual)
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


def _selection_proof(node, witnesses):
    """Preserve the query's conjunction tree while attaching each matched leaf."""
    leaves = iter(witnesses)

    def compose(part):
        if isinstance(part, Form) and part.op == "and":
            premises = tuple(compose(child) for child in part.args)
            return Proof(part, "and_intro", premises, _root_ids(premises))
        return next(leaves)

    return compose(node)


def _open_quantifier(node):
    if isinstance(node, Atom):
        return any(_open_quantifier(value) for _, value in node.roles)
    if isinstance(node, Form):
        return bool(node.var and free_vars(node)) or any(_open_quantifier(value) for value in node.args)
    return False


def _existential_selection_supported(node):
    """Selection may introduce positive existentials from observed witnesses.

    Do not lift binders through a modal, attribution, negation or universal.
    A scoped leaf without an open quantifier is still matched as a whole.
    Restrictors use the same signed atomic conjunction fragment as the native
    existential proof rule; no domain enumeration or invented member is added.
    """
    if not _open_quantifier(node):
        return True
    if isinstance(node, Form) and node.op == 'and':
        return all(_existential_selection_supported(child) for child in node.args)
    if isinstance(node, Form) and node.op == 'exists':
        domain = domain_of(node)
        return (domain is not None and all(_literal(part) is not None for part in _conjuncts(domain))
                and _existential_selection_supported(node.args[0]))
    return False


@dataclass(frozen=True)
class Clause:
    body: tuple
    head: object
    proof: Proof


def _clauses(node, proof):
    node = _fresh_binders(node)
    conditions = []
    while isinstance(node, Form) and node.op == "forall":
        domain = domain_of(node)
        if domain is not None:
            conditions.extend(_conjuncts(domain))
        node = node.args[0]
    if isinstance(node, Form) and node.op == "if":
        conditions.extend(_conjuncts(node.args[0]))
        node = node.args[1]
    elif not conditions:
        return ()
    if not conditions or len(conditions) > 32 or any(_literal(part) is None for part in conditions):
        return ()
    bound = frozenset().union(*(free_vars(part) for part in conditions))
    heads = _conjuncts(node)
    if any(_literal(head) is None or not free_vars(head) <= bound for head in heads):
        return ()
    return tuple(Clause(tuple(conditions), head, proof) for head in heads)


class Reasoner:
    """One bounded source view. Rebuild with active roots after any revision."""

    def __init__(self, roots, max_work=4096, *, hypothetical=False, max_facts=1024):
        if type(max_work) is not int or max_work < 1:
            raise ValueError("max_work must be a positive integer")
        if type(max_facts) is not int or max_facts < 1:
            raise ValueError("max_facts must be a positive integer")
        self.max_facts=max_facts
        self.max_work, self.work, self.complete = max_work, 0, True
        self.hypothetical = hypothetical is True
        self.roots = {}
        self.facts, self.index, self.rules = {}, defaultdict(list), []
        self.scope_index=defaultdict(list)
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
                proof = Proof(root.node, "source", (), (root.id,))
                if not free_vars(root.node) or quoted_inquiry(root.node):
                    self._add(proof)
                self.rules.extend(_clauses(root.node, proof))
            self._close()
        except WorkLimit as exc:
            self.complete = False
            self.reasons.append(str(exc))
        self.build_work = self.work

    def _charge(self, count=1):
        self.work += count
        if self.work > self.max_work:
            raise WorkLimit("work_budget_exhausted")

    def _add(self, proof):
        self._charge()
        key = semantic_key(proof.conclusion)
        if key in self.facts:
            return False
        if len(self.facts) >= self.max_facts:
            raise WorkLimit("fact_budget_exhausted")
        self.facts[key] = proof
        literal = _literal(proof.conclusion)
        if literal and not quoted_inquiry(proof.conclusion):
            self.index[literal[0].predicate, literal[1]].append(proof)
        elif isinstance(proof.conclusion,Form):
            self.scope_index[proof.conclusion.op].append(proof)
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
        elif structural and isinstance(patterns[0],Form):
            pattern=patterns[0];rows=self.scope_index.get(pattern.op,())
        else:return
        for proof in tuple(rows):
            self._charge()
            observed=_literal(proof.conclusion)[0] if literal else proof.conclusion
            selected = match(pattern, observed, bindings)
            if selected is not None:
                yield from self._solutions(patterns[1:], selected, proofs + (proof,),structural=structural)

    def _close(self):
        changed = True
        while changed:
            changed = False
            for clause in self.rules:
                self._charge()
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

    def _evaluate(self, node, depth=0):
        self._charge()
        if depth > 32:
            raise WorkLimit("query_depth_exhausted")
        yes, no = self._lookup(node), self._lookup(node, False)
        if isinstance(node, Atom):
            return yes, no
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
        return yes, no

    def _select_existentials(self, node, bindings=None, depth=0):
        """Return grounded free answers with ordinary independently checked proofs.

        Local binders are freshened once by the caller. Each existential uses
        an explicitly supported domain member, joins its body in the same
        binding environment, and hides only that local witness from the answer.
        Nothing is admitted to the fact store while selecting.
        """
        self._charge()
        if depth > 32:
            raise WorkLimit('query_depth_exhausted')
        bindings = {} if bindings is None else bindings
        grounded = substitute(node, bindings)
        if not free_vars(grounded):
            proof, _ = self._evaluate(grounded, depth)
            if proof is not None:
                yield bindings, proof
            return
        if isinstance(node, Form) and node.op == 'exists':
            domain = domain_of(node)
            if domain is None:
                return
            conditions = _conjuncts(domain)
            for found, domain_proofs in self._solutions(conditions, bindings):
                if node.var not in found:
                    continue
                body, _ = instantiate_quantifier(node, found[node.var])
                outer = {key: value for key, value in found.items() if key != node.var}
                for selected, body_proof in self._select_existentials(body, outer, depth+1):
                    target = substitute(node, selected)
                    if free_vars(target):
                        continue
                    premises = domain_proofs + (body_proof,)
                    yield selected, Proof(target, 'exists_intro', premises, _root_ids(premises))
            return
        if isinstance(node, Form) and node.op == 'and':
            if len(node.args) > 32:
                raise WorkLimit('join_depth_exhausted')
            def join(index, selected, proofs):
                if index == len(node.args):
                    yield selected, Proof(substitute(node, selected), 'and_intro', proofs, _root_ids(proofs))
                    return
                for found, proof in self._select_existentials(node.args[index], selected, depth+1):
                    yield from join(index+1, found, proofs + (proof,))
            yield from join(0, bindings, ())
            return
        # This leaf keeps its full signed/modal/narrative structure. Native
        # projections, when licensed, already exist as separate proof roots.
        for found, proofs in self._solutions((node,), bindings, structural=True):
            yield found, proofs[0]

    def query(self, node):
        self.work = 0
        reasons, bindings = list(self.reasons), []
        selections = []
        yes = no = None
        complete = self.complete
        try:
            semantic_key(node)
            if isinstance(node, Form) and node.op == "question":
                node = node.args[0]
            if quoted_inquiry(node) and self._lookup(node) is not None:
                yes=self._lookup(node)
            elif free_vars(node):
                variables = free_vars(node)
                if len({variable.name for variable in variables}) != len(variables):
                    return Answer("unknown", False, node, reasons=["free_variable_names_must_be_distinct"])
                literals = _conjuncts(node)
                if _open_quantifier(node):
                    if not _existential_selection_supported(node):
                        reasons.append("unsupported_open_query")
                        complete = False
                    else:
                        for found, witness in self._select_existentials(_fresh_binders(node)):
                            if not variables <= found.keys():
                                continue
                            row = {variable.name: encode(found[variable]) for variable in sorted(variables, key=lambda v: (v.name, v.sort))}
                            if row not in bindings:
                                bindings.append(row)
                                selections.append(witness)
                                yes = yes or witness
                else:
                    # Select an explicitly retained scoped meaning by its full
                    # structure. Its wrapper remains in the query and proof;
                    # capability, report and purpose never promote children.
                    for found, proofs in self._solutions(literals,structural=True):
                        row = {variable.name: encode(value) for variable, value in found.items()}
                        if row not in bindings:
                            witness = _selection_proof(substitute(node, found), proofs)
                            bindings.append(row)
                            selections.append(witness)
                            yes = yes or witness
            else:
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
        proofs = selections or [proof for proof in (yes, no) if proof is not None]
        evidence = [encode(self.roots[key]) for key in _root_ids(proofs)]
        status = "conflict" if yes and no else "supported" if yes else "denied" if no else "unknown"
        return Answer(status, complete, node, evidence, proofs, reasons, bindings)

    def verify(self, proof):
        return verify(proof, self.roots.values(), max_work=self.max_work, hypothetical=self.hypothetical)


def verify(proof, roots, max_work=4096, *, hypothetical=False):
    """Independently check an emitted derivation, rather than its membership in a cache."""
    sources = {root.id: root for root in roots}
    count = 0

    def equal(a, b):
        return semantic_key(a) == semantic_key(b)

    def checked(item, depth=0):
        nonlocal count
        count += 1
        if count > max_work or depth > 64 or not isinstance(item, Proof):
            return False
        if item.rule == "source":
            if item.premises or len(item.roots) != 1 or item.roots[0] not in sources:
                return False
            root = sources[item.roots[0]]
            return (root.authority in {"source", "definition", "reviewed", "observation"} or hypothetical is True and root.authority=="assumption") and equal(item.conclusion, root.node)
        if not item.premises or tuple(sorted(set(item.roots))) != _root_ids(item.premises):
            return False
        if not all(checked(child, depth+1) for child in item.premises):
            return False
        node, premises = item.conclusion, item.premises
        parent = premises[0].conclusion
        if item.rule == "and_elim":
            return len(premises) == 1 and isinstance(parent, Form) and parent.op == "and" and any(equal(node, x) for x in parent.args)
        if item.rule == "boolean_common":
            return (len(premises)==1 and isinstance(parent,Form) and parent.op=='or'
                    and boolean_entails_part(parent,node))
        if item.rule == "double_neg":
            return len(premises) == 1 and equal(node, parent)
        if item.rule == "rule":
            for clause in _clauses(parent, premises[0]):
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
                return False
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
