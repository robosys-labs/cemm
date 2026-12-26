"""Language-neutral acquisition and execution plans for compositional meaning.

The algebra stores role-relative atoms rather than surface strings.  Every
observation remains source-owned, alternatives share one exposure budget, and
an incomplete binding produces a projection with explicit missing ports and
residual mass.  Nothing in this module decides that a parse is simply on or
off, and nothing here promotes a prediction to testimony.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import fsum


FAMILIES = frozenset((
    'attribute', 'cause', 'intention', 'perspective',
    'path', 'quantity', 'ordinal', 'result',
))


@dataclass(frozen=True, slots=True)
class SchemaTerm:
    kind: str
    value: object

    def __post_init__(self):
        if self.kind not in ('port', 'literal') or self.value in (None, ''):
            raise ValueError('schema term must be a named port or a literal')

    def resolve(self, roles):
        if self.kind == 'literal':
            return self.value, None
        value = roles.get(str(self.value))
        return value, None if value is not None else str(self.value)


def port(name):
    return SchemaTerm('port', str(name))


def literal(value):
    return SchemaTerm('literal', value)


@dataclass(frozen=True, slots=True)
class SchemaProjection:
    family: str
    predicate: object
    arguments: tuple
    polarity: int
    probability: float
    residual: float
    missing: tuple[str, ...]
    sources: tuple[str, ...]
    occurrences: tuple[str, ...]
    template: object = None


@dataclass(frozen=True, slots=True)
class SchemaAtom:
    family: str
    predicate: SchemaTerm
    arguments: tuple[SchemaTerm, ...]
    polarity: int = 1

    def __post_init__(self):
        if self.family not in FAMILIES:
            raise ValueError('unknown compositional family')
        if not isinstance(self.predicate, SchemaTerm) or not self.arguments:
            raise ValueError('schema atom needs a predicate and arguments')
        if any(not isinstance(x, SchemaTerm) for x in self.arguments):
            raise ValueError('schema arguments must be typed terms')
        if self.polarity not in (-1, 1):
            raise ValueError('schema polarity must be signed')

    @property
    def ports(self):
        return tuple(dict.fromkeys(str(x.value) for x in
            (self.predicate, *self.arguments) if x.kind == 'port'))

    def bind(self, roles, probability, residual, sources=(), occurrences=()):
        roles = dict(roles)
        predicate, missing = self.predicate.resolve(roles)
        gaps = [] if missing is None else [missing]
        arguments = []
        for term in self.arguments:
            value, missing = term.resolve(roles)
            arguments.append(value)
            if missing is not None:
                gaps.append(missing)
        gaps = tuple(dict.fromkeys(gaps))
        required = max(1, len(self.ports))
        completion = (required - len(gaps)) / required
        mass = max(0., min(1., float(probability) * completion))
        # Unbound material remains part of the same interpretation.  It is
        # not silently redistributed among the ports that happened to bind.
        open_mass = max(float(residual), 1. - mass)
        return SchemaProjection(
            self.family, predicate, tuple(arguments), self.polarity,
            mass, min(1., open_mass), gaps, tuple(dict.fromkeys(sources)),
            tuple(dict.fromkeys(occurrences)), self,
        )


@dataclass(frozen=True, slots=True)
class SchemaTrial:
    operator: str
    roles: tuple[str, ...]
    atoms: tuple[SchemaAtom, ...]
    source: str
    occurrence: str
    binding: tuple[tuple[str, object], ...]
    probability: float = 1.
    residual: float = 0.
    opposed: tuple[SchemaAtom, ...] = ()
    interpretation: str = ''
    records: tuple[str, ...] = ()
    supports: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.operator or not self.source or not self.occurrence or not self.roles:
            raise ValueError('schema trial needs operator, roles and source identity')
        if not self.atoms and not self.opposed:
            raise ValueError('schema trial has no semantic observation')
        if any(not isinstance(x, SchemaAtom) for x in (*self.atoms, *self.opposed)):
            raise ValueError('schema trial contains an invalid atom')
        if not 0. <= self.probability <= 1. or not 0. <= self.residual <= 1.:
            raise ValueError('schema trial has invalid probability mass')
        if self.probability + self.residual > 1.000000001:
            raise ValueError('schema trial exceeds one exposure')


@dataclass(frozen=True, slots=True)
class SchemaEstimate:
    operator: str
    atom: SchemaAtom
    yes: float
    no: float
    unresolved: float
    sources: tuple[str, ...]
    occurrences: tuple[str, ...]
    units: tuple

    @property
    def posterior(self):
        return (self.yes + 1.) / (self.yes + self.no + 2.)

    @property
    def support(self):
        # Conditional reliability and evidence that the template exists are
        # different quantities.  One fractional reading cannot contribute a
        # whole existence vote.
        return self.posterior * min(1., self.yes)

    @property
    def residual(self):
        return max(0., 1. - self.support)


class SchemaAlgebra:
    """Rebuildable sufficient statistics for role-relative semantic atoms."""

    revision = 1

    def __init__(self, trials=()):
        self._trials = {}
        for trial in trials:
            self.observe(trial)

    @property
    def trials(self):
        return tuple(self._trials.values())

    @staticmethod
    def _key(trial):
        return trial.source, trial.occurrence, trial.interpretation

    def observe(self, trial):
        if not isinstance(trial, SchemaTrial):
            raise TypeError('expected SchemaTrial')
        key = self._key(trial)
        changed = self._trials.get(key) != trial
        self._trials[key] = trial
        return changed

    def retract(self, source):
        doomed = [key for key, row in self._trials.items()
                  if row.source == source or row.source.startswith(str(source) + '/')]
        for key in doomed:
            del self._trials[key]
        return bool(doomed)

    def invalidate(self, records):
        hidden = set(records)
        doomed = [key for key, row in self._trials.items()
                  if hidden.intersection(row.records or (row.occurrence.split('.')[0],))]
        for key in doomed:
            del self._trials[key]
        return bool(doomed)

    def estimates(self, operator):
        rows = [x for x in self._trials.values() if x.operator == str(operator)]
        exposures = defaultdict(list)
        for row in rows:
            exposures[row.source, row.occurrence].append(row)
        atoms = {atom for row in rows for atom in (*row.atoms, *row.opposed)}
        out = []
        for atom in sorted(atoms, key=repr):
            yes = no = unresolved = 0.
            units = []
            sources = set()
            occurrences = set()
            for exposure, branches in exposures.items():
                # Interpretations of one occurrence compete inside one unit;
                # repeated derivations cannot become independent votes.
                positive = min(1., fsum(row.probability for row in branches
                                        if atom in row.atoms and atom not in row.opposed))
                opposed = min(1. - positive, fsum(row.probability for row in branches
                                                  if atom in row.opposed))
                explicit_open = max((row.residual for row in branches), default=0.)
                open_mass = max(explicit_open, 1. - positive - opposed)
                if not positive and not opposed:
                    continue
                yes += positive
                no += opposed
                unresolved += open_mass
                sources.update(source for row in branches for source in
                               (row.supports or (row.source,)))
                occurrences.update(row.occurrence for row in branches)
                units.append((exposure, positive, opposed, open_mass,
                              tuple(sorted({tuple(row.binding) for row in branches}, key=repr))))
            if yes:
                out.append(SchemaEstimate(str(operator), atom, yes, no, unresolved,
                    tuple(sorted(sources)), tuple(sorted(occurrences)), tuple(units)))
        return tuple(out)

    def project(self, operator, roles):
        return tuple(estimate.atom.bind(
            roles, estimate.support, estimate.residual,
            estimate.sources, estimate.occurrences,
        ) for estimate in self.estimates(operator))

    @staticmethod
    def _term(term):
        return {'kind': term.kind, 'value': term.value}

    @classmethod
    def _atom(cls, atom):
        return dict(family=atom.family, predicate=cls._term(atom.predicate),
                    arguments=[cls._term(x) for x in atom.arguments],
                    polarity=atom.polarity)

    @staticmethod
    def _decode_term(row):
        return SchemaTerm(str(row['kind']), row['value'])

    @classmethod
    def _decode_atom(cls, row):
        return SchemaAtom(str(row['family']), cls._decode_term(row['predicate']),
                          tuple(cls._decode_term(x) for x in row['arguments']),
                          int(row.get('polarity', 1)))

    def export(self):
        return {'revision': self.revision, 'trials': [dict(
            operator=row.operator, roles=list(row.roles),
            atoms=[self._atom(x) for x in row.atoms], source=row.source,
            occurrence=row.occurrence, binding=[list(x) for x in row.binding],
            probability=row.probability, residual=row.residual,
            opposed=[self._atom(x) for x in row.opposed],
            interpretation=row.interpretation, records=list(row.records),
            supports=list(row.supports),
        ) for row in self.trials]}

    @classmethod
    def load(cls, data):
        if not data:
            return cls()
        if data.get('revision') != cls.revision:
            raise ValueError('incompatible schema memory')
        trials = []
        for raw in data.get('trials', ()):
            trials.append(SchemaTrial(
                str(raw['operator']), tuple(raw['roles']),
                tuple(cls._decode_atom(x) for x in raw.get('atoms', ())),
                str(raw['source']), str(raw['occurrence']),
                tuple(tuple(x) for x in raw.get('binding', ())),
                float(raw.get('probability', 1.)), float(raw.get('residual', 0.)),
                tuple(cls._decode_atom(x) for x in raw.get('opposed', ())),
                str(raw.get('interpretation', '')), tuple(raw.get('records', ())),
                tuple(raw.get('supports', ())),
            ))
        return cls(trials)

