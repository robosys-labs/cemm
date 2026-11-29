"""Compile and interpret small pure arithmetic functions as native term trees.

Public API:
    program = compile_program('def double(x):\n    return x * 2')
    value = evaluate(program, 'double', [3])  # Fraction(6)

The source is parsed into immutable Term and Function values, never executed as
Python. Only simple named functions, local assignments, arithmetic and calls to
other functions in the same Program are supported. No imports, I/O, attributes,
indexing, conditionals, loops, mutation of caller state, or host eval/exec.
"""
import ast
from dataclasses import dataclass
from fractions import Fraction
import re


class ProgramError(ValueError):
    """An unsupported, ambiguous, unsafe or bounded computation."""


@dataclass(frozen=True)
class Term:
    op: str
    value: object = None
    args: tuple['Term', ...] = ()


@dataclass(frozen=True)
class Function:
    name: str
    parameters: tuple[str, ...]
    assignments: tuple[tuple[str, Term], ...]
    result: Term


@dataclass(frozen=True)
class Program:
    functions: tuple[Function, ...]

    def call(self, name, *args):
        return evaluate(self, name, args)


_LITERAL = re.compile(r'^[0-9]+(?:\.[0-9]+)?$')
_ARGUMENT = re.compile(r'^[+-]?(?:[0-9]+(?:/[0-9]+)?|[0-9]+\.[0-9]+)$')
_OPERATORS = {ast.Add: 'add', ast.Sub: 'subtract', ast.Mult: 'multiply', ast.Div: 'divide'}
_UNARY = {ast.UAdd: 'positive', ast.USub: 'negative'}


def _bounded(n):
    if not isinstance(n, Fraction):
        n = Fraction(n)
    if n.numerator.bit_length() > 4096 or n.denominator.bit_length() > 4096:
        raise ProgramError('number_budget')
    return n


def _argument(value):
    if isinstance(value, bool):
        raise ProgramError('invalid_argument')
    if isinstance(value, (int, Fraction)):
        return _bounded(value)
    if isinstance(value, str) and len(value) <= 256 and _ARGUMENT.fullmatch(value):
        try:
            return _bounded(Fraction(value))
        except (ValueError, ZeroDivisionError):
            pass
    raise ProgramError('invalid_argument')


def compile_program(source):
    """Produce a portable immutable term tree from bounded pure source text."""
    if not isinstance(source, str) or not source or len(source) > 16000:
        raise ProgramError('invalid_source')
    try:
        module = ast.parse(source, mode='exec')
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ProgramError('invalid_syntax') from error
    if sum(1 for _ in ast.walk(module)) > 1024:
        raise ProgramError('syntax_budget')
    if not module.body or len(module.body) > 64 or any(not isinstance(n, ast.FunctionDef) for n in module.body):
        raise ProgramError('expected_function_definitions')
    names = [node.name for node in module.body]
    if len(set(names)) != len(names):
        raise ProgramError('duplicate_function')
    known = set(names)

    def expression(node, variables, depth=0):
        if depth > 64:
            raise ProgramError('expression_depth')
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id not in variables:
                raise ProgramError('unbound_variable:' + node.id)
            return Term('variable', node.id)
        if isinstance(node, ast.Constant) and not isinstance(node.value, bool) and isinstance(node.value, (int, float)):
            text = ast.get_source_segment(source, node)
            if text is None or len(text) > 256 or not _LITERAL.fullmatch(text):
                raise ProgramError('invalid_number_literal')
            return Term('number', _bounded(Fraction(text)))
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            return Term(_OPERATORS[type(node.op)], args=(expression(node.left, variables, depth+1), expression(node.right, variables, depth+1)))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return Term(_UNARY[type(node.op)], args=(expression(node.operand, variables, depth+1),))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in known and not node.keywords:
            return Term('call', node.func.id, tuple(expression(arg, variables, depth+1) for arg in node.args))
        raise ProgramError('unsupported_expression')

    functions = []
    for node in module.body:
        a = node.args
        if (node.decorator_list or node.returns or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or a.defaults or a.kw_defaults
                or any(p.annotation for p in a.args) or node.type_comment):
            raise ProgramError('unsupported_function_signature')
        params = tuple(p.arg for p in a.args)
        if len(params) > 32 or len(set(params)) != len(params):
            raise ProgramError('invalid_parameters')
        if not node.body or not isinstance(node.body[-1], ast.Return) or node.body[-1].value is None:
            raise ProgramError('missing_return')
        assigned = []
        variables = set(params)
        for stmt in node.body[:-1]:
            if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1 or not isinstance(stmt.targets[0], ast.Name):
                raise ProgramError('unsupported_statement')
            term = expression(stmt.value, variables)
            target = stmt.targets[0].id
            assigned.append((target, term))
            variables.add(target)
        result = expression(node.body[-1].value, variables)
        functions.append(Function(node.name, params, tuple(assigned), result))
    return Program(tuple(functions))


def evaluate(program, name, args):
    """Evaluate one named compiled function with exact arguments and bounds."""
    if not isinstance(program, Program) or not isinstance(name, str):
        raise ProgramError('invalid_program_or_name')
    if not isinstance(args, (tuple, list)) or len(args) > 32:
        raise ProgramError('invalid_arguments')
    functions = {f.name: f for f in program.functions}
    if len(functions) != len(program.functions):
        raise ProgramError('duplicate_function')
    work = [0]

    def invoke(label, values, stack):
        fn = functions.get(label)
        if fn is None:
            raise ProgramError('unknown_function:' + label)
        if label in stack or len(stack) >= 32:
            raise ProgramError('recursive_call')
        if len(values) != len(fn.parameters):
            raise ProgramError('wrong_arity:' + label)
        environment = dict(zip(fn.parameters, values))
        for target, term in fn.assignments:
            environment[target] = visit(term, environment, stack + (label,))
        return visit(fn.result, environment, stack + (label,))

    def visit(term, environment, stack):
        work[0] += 1
        if work[0] > 4096:
            raise ProgramError('evaluation_budget')
        if not isinstance(term, Term):
            raise ProgramError('invalid_term')
        if term.op == 'number' and isinstance(term.value, Fraction):
            return _bounded(term.value)
        if term.op == 'variable' and term.value in environment:
            return environment[term.value]
        if term.op == 'call' and isinstance(term.value, str):
            return invoke(term.value, [visit(t, environment, stack) for t in term.args], stack)
        if term.op in ('positive', 'negative') and len(term.args) == 1:
            value = visit(term.args[0], environment, stack)
            return value if term.op == 'positive' else _bounded(-value)
        if term.op in ('add', 'subtract', 'multiply', 'divide') and len(term.args) == 2:
            left, right = (visit(t, environment, stack) for t in term.args)
            if term.op == 'add': result = left + right
            elif term.op == 'subtract': result = left - right
            elif term.op == 'multiply': result = left * right
            else:
                if right == 0: raise ProgramError('division_by_zero')
                result = left / right
            return _bounded(result)
        raise ProgramError('invalid_term')

    return invoke(name, tuple(_argument(value) for value in args), ())
