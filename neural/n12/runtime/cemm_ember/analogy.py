"""Structural analogy over Ember journal propositions.

The substrate technique (after the old nucleus's analogy frontier): a
candidate meaning is understood by *simulating its relational structure*
against stored propositions under a mapping of entities to entities, not by
surface token similarity. A learned correspondence licenses projection only
where relational structure is preserved; surface predicates may differ
(metaphorical vehicles) while roles align.

`relational_score` computes, for a candidate option entity, how strongly it
is structurally tied to question anchor entities in the proposition graph:
direct edges, shared predicates (same predicate, different filler), and
shared neighbours — each counted from the journal, with multiplicity. It is
deliberately a *structural* score: token overlap of the option text itself
is not used here (that is the lexical baseline's job).
"""
from collections import Counter, defaultdict


class PropGraph:
    def __init__(self, props):
        # props: objects with .subj/.pred/.obj strings (reader propositions)
        self.props = list(props)
        self.edges = Counter()          # (subj, obj) -> multiplicity
        self.by_subj = defaultdict(list)
        self.by_obj = defaultdict(list)
        self.entities = set()
        for p in self.props:
            if p.subj:
                self.entities.add(p.subj)
                self.by_subj[p.subj].append(p)
            if p.obj:
                self.entities.add(p.obj)
                self.by_obj[p.obj].append(p)
            if p.subj and p.obj:
                self.edges[(p.subj, p.obj)] += 1

    def _pred_key(self, pred):
        return pred.split()[0] if pred else ''

    def relational_score(self, anchors, option_entities):
        """anchors/option_entities: entity strings (learned spans)."""
        if not anchors or not option_entities:
            return 0.0
        total = 0.0
        for oe in option_entities:
            for ae in anchors:
                s = 0.0
                s += 2.0 * self.edges.get((ae, oe), 0)
                s += 2.0 * self.edges.get((oe, ae), 0)
                # Shared predicate: both subjects (or both objects) of the
                # same predicate head.
                pa = {self._pred_key(p.pred) for p in self.by_subj.get(ae, [])}
                po = {self._pred_key(p.pred) for p in self.by_subj.get(oe, [])}
                s += 1.0 * len(pa & po)
                oa = {self._pred_key(p.pred) for p in self.by_obj.get(ae, [])}
                oo = {self._pred_key(p.pred) for p in self.by_obj.get(oe, [])}
                s += 1.0 * len(oa & oo)
                # Shared neighbours (structural analogy: same relational role).
                na = {p.obj for p in self.by_subj.get(ae, []) if p.obj} | \
                     {p.subj for p in self.by_obj.get(ae, []) if p.subj}
                no = {p.obj for p in self.by_subj.get(oe, []) if p.obj} | \
                     {p.subj for p in self.by_obj.get(oe, []) if p.subj}
                s += 0.5 * len(na & no)
                total += s
        return total / (len(anchors) * len(option_entities))


def mapping_score(stmt, props, *, cap_maps=400):
    """Structure-mapping score for one statement triple (subj, pred, obj).

    Searches entity mappings (statement entities -> passage entities, by
    token identity) maximising preserved relational structure: a passage
    edge between the mapped entities scores 1.0 regardless of its predicate
    (the metaphorical vehicle may differ); predicate token overlap adds 0.5;
    further passage edges incident to the mapped entities whose predicates
    overlap the statement predicate add 0.25 each (max 1.0). The result is
    the best mapping's score, capped at 1.0 — structure preservation, not
    surface overlap of the statement text itself.
    """
    subj, pred, obj = stmt
    if not subj or not obj:
        return 0.0
    graph = PropGraph(props)
    pred_toks = set(pred.split())

    def candidates(ent):
        et = set(ent.split())
        return sorted(e for e in graph.entities
                      if e == ent or set(e.split()) & et)[:20]

    best = 0.0
    tried = 0
    for ms in candidates(subj):
        for mo in candidates(obj):
            if ms == mo:
                continue
            tried += 1
            if tried > cap_maps:
                return best
            score = 0.0
            direct = [p for p in props if p.subj == ms and p.obj == mo]
            direct += [p for p in props if p.subj == mo and p.obj == ms]
            if direct:
                score += 1.0
                if any(set(p.pred.split()) & pred_toks for p in direct):
                    score += 0.5
            ctx = 0
            for p in props:
                if p.subj in (ms, mo) or p.obj in (ms, mo):
                    if set(p.pred.split()) & pred_toks:
                        ctx += 1
            score += 0.25 * min(ctx, 4)
            best = max(best, min(score, 1.5) / 1.5)
    return best
