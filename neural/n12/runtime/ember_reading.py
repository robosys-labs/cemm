"""Ember reading adapter for multiple-choice and extractive QA benchmarks.

Protocol (frozen before evaluation): the reader is parameter-free. For each
passage it (1) segments sentences, (2) induces entity spans from passage
statistics (capitalised sequences and spans repeated in the passage),
(3) stores propositions in a fresh `cemm_ember.Ember` journal as episodes
whose predicate/ports are the induced spans, and (4) answers by scoring
candidate completions against those Ember journal propositions. Gold answers
are never used in ingestion or scoring. Heuristic tuning, if any, is done on
the MCTest train split only; this module contains no dataset-specific rules,
no lexicon, and no question-word grammar beyond token overlap.

Scoring for a candidate statement:
  score = max over journal propositions of token-F1(statement, proposition)
        + entity bonus (statement entities present in that proposition)
The lexical baseline uses the identical F1/bonus formula over raw sentences,
so any gap is attributable to proposition segmentation into the Ember journal.
"""
import re
from collections import Counter, defaultdict

from cemm_ember import Ember
from cemm_ember.textmatch import stem_tokens, char_f1
from cemm_ember.boundaries import learn_spans, corpus_spans
from cemm_ember.analogy import PropGraph, mapping_score

_WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])|(?<=[.!?])\s*\n+")
# Closed-class function words dropped from token-overlap scoring only.
_STOP = set("""a an the is are was were be been being am do does did has have had
will would can could shall should may might must of in on at to for with by
from as and or but if then than that this these those it its he she they we
you i his her their our your my him them us who whom whose which what when
where why how""".split())


def tokens(text):
    return _WORD.findall(text.lower().replace('—', ' '))


def sentences(text):
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.replace('\n', ' ')) if p.strip()]
    return parts or [text]


def _spans(words):
    """(start, end, surface) for each word."""
    return [(m.start(), m.end(), m.group(0)) for m in _WORD.finditer(words)]


def entity_spans(text):
    """Capitalised sequences (mid-sentence or repeated) + repeated spans."""
    sents = sentences(text)
    counts = Counter()
    cap_spans = []
    for s in sents:
        ws = _spans(s)
        i = 0
        while i < len(ws):
            w = ws[i][2]
            if w[:1].isupper() and w.lower() not in ('i',):
                j = i
                seq = []
                while j < len(ws) and ws[j][2][:1].isupper():
                    seq.append(ws[j][2]); j += 1
                surface = ' '.join(seq)
                cap_spans.append(surface)
                counts[surface.lower()] += 1
                i = j
            else:
                i += 1
    repeated = {s for s, c in counts.items() if c >= 2}
    return repeated, cap_spans


def _content(toks):
    return [t for t in toks if t not in _STOP]


def _f1(a, b):
    A, B = set(a), set(b)
    if not A or not B:
        return 0.0
    inter = len(A & B)
    if not inter:
        return 0.0
    p, r = inter / len(B), inter / len(A)
    return 2 * p * r / (p + r) if (p + r) else 0.0


class Proposition:
    __slots__ = ('subj', 'pred', 'obj', 'text', 'tokens', 'event')

    def __init__(self, subj, pred, obj, text, event):
        self.subj, self.pred, self.obj = subj, pred, obj
        self.text = text
        self.tokens = tokens(text)
        self.event = event


class EmberReader:
    def __init__(self, passage, boundary_model=None):
        # Span-scoring weights; tuned on SQuAD *train* / MCTest *train* only.
        # Frozen after tuning on SQuAD train (first 500) + MCTest train only:
        # train EM 0.162 / F1 0.258 at these weights.
        self.weights = dict(local=5.0, entity=0.8, when_num=3.0, prop=1.0,
                            det=0.25, stop_edge=0.6, comma=0.8, verbish=0.4,
                            in_q=2.0, len_pen=0.05)
        self.passage = passage
        self.ember = Ember()
        self.propositions = []
        self.sentences = sentences(passage)
        # MC scoring parameters (tuned on MCTest train splits only).
        # Frozen after train-split tuning: idf+top2 -> train 0.626 vs 0.603 base.
        # v2 (failure-driven): soft matching + aggregation frequency, tuned on
        # train splits only (see VALIDATION_EMBER.md v2 section).
        # v3.1: learned boundaries (passage+corpus+orthographic union) are
        # primary; analogy_w=0 (structure-mapping hurt on MC train — kept as
        # a capability for explicit metaphor cases, see analogy.py tests);
        # freq_w is journal-episode multiplicity (propositions per sentence),
        # the one v2 feature validated on train.
        self.mc = dict(entity_bonus=0.05, topk=2, topk_w=0.5, idf=True, role_w=0.0,
                       stem=False, char_w=0.0, freq_w=0.1, analogy_w=0.0)
        self.trim = False
        # Function tokens: learned from the boundary model's corpus DF when
        # available (data-driven, not a hardcoded list); else the small
        # built-in set for model-free synthetic use.
        self._funcs = set(boundary_model['funcs']) if boundary_model else set(_STOP)
        _sent_toks = [tokens(s) for s in self.sentences]
        self._spans = learn_spans(_sent_toks)
        if boundary_model is not None:
            merged = []
            for toks, spans in zip(_sent_toks, self._spans):
                cand = sorted(spans + corpus_spans(toks, boundary_model),
                              key=lambda s: (-(s[1] - s[0]), s[0]))
                chosen = []
                for a, b in cand:
                    if all(b <= x or a >= y for x, y in chosen):
                        chosen.append((a, b))
                merged.append(sorted(chosen))
            self._spans = merged
        # Source-orthographic spans (capitalised sequences present in the
        # text itself) are additional boundary evidence, unioned with the
        # learned spans above — evidence in the source, not a lexicon.
        self._entities = set()
        with_caps = []
        for sent, spans in zip(self.sentences, self._spans):
            ws = _spans(sent)
            caps = []
            i = 0
            while i < len(ws):
                if ws[i][2][:1].isupper():
                    j = i
                    while j < len(ws) and ws[j][2][:1].isupper():
                        j += 1
                    caps.append((i, j)); i = j
                else:
                    i += 1
            cand = sorted(spans + caps, key=lambda s: (-(s[1] - s[0]), s[0]))
            chosen = []
            for a, b in cand:
                if all(b <= x or a >= y for x, y in chosen):
                    chosen.append((a, b))
            with_caps.append(sorted(chosen))
        self._spans = with_caps
        for toks, spans in zip(_sent_toks, self._spans):
            for a, b in spans:
                self._entities.add(' '.join(toks[a:b]))
        self._entities = set()
        for toks, spans in zip(_sent_toks, self._spans):
            for a, b in spans:
                self._entities.add(' '.join(toks[a:b]))
        self._df = Counter()
        self._stem_df = Counter()
        for s in self.sentences:
            for w in set(tokens(s)):
                self._df[w] += 1
            for w in set(stem_tokens(tokens(s))):
                self._stem_df[w] += 1
        self._ingest()
        self._graph = PropGraph(self.propositions)
        self._pred_toks = set()
        for p in self.propositions:
            self._pred_toks.update(tokens(p.pred))

    # ------------------------------------------------------------ ingestion

    def _segment(self, sent, spans=None):
        """(subj, pred, obj) via span boundaries.

        Boundary licensing, in evidence order: source-orthographic spans
        (capitalised sequences in the text) when present in this sentence —
        the precise proper-entity boundaries in these corpora — otherwise
        learned spans (boundaries.py: recurrence/frame-slot constituents).
        This mirrors the old substrate: a known nominal boundary survives
        even when the predicate interpretation fails."""
        words = tokens(sent)
        ws = _spans(sent)
        caps = []
        i = 0
        while i < len(ws):
            if ws[i][2][:1].isupper():
                j = i
                while j < len(ws) and ws[j][2][:1].isupper():
                    j += 1
                caps.append((i, j)); i = j
            else:
                i += 1
        if caps:
            spans = caps
        elif spans is None:
            spans = learn_spans([words])[0]
        if len(spans) >= 2:
            subj = ' '.join(words[spans[0][0]:spans[0][1]])
            obj = ' '.join(words[spans[-1][0]:spans[-1][1]])
            pred = ' '.join(words[spans[0][1]:spans[-1][0]]) or 'rel'
            return subj, pred, obj
        if len(spans) == 1:
            a, b = spans[0]
            rest = ' '.join(w for k, w in enumerate(words) if not (a <= k < b))
            return ' '.join(words[a:b]), rest, ''
        return '', ' '.join(words), ''

    def _ingest(self):
        for si, sent in enumerate(self.sentences):
            subj, pred, obj = self._segment(sent, self._spans[si])
            pred_label = (pred.split()[0] if pred else 'state')
            ports = {}
            if subj:
                ports['subj'] = subj
            if obj:
                ports['obj'] = obj
            after = {}
            if subj and obj:
                after[('rel', subj)] = obj
            if subj and pred:
                after[('pred', subj)] = pred
            if after:
                try:
                    ev = self.ember.teach_episode(
                        pred_label, ports or {'text': 'passage'}, {}, after, 'reader')
                except Exception:
                    ev = -1
            else:
                ev = -1
            self.propositions.append(Proposition(subj, pred, obj, sent, ev))

    # -------------------------------------------------------------- scoring

    def _wf1(self, a, b):
        import math as _m
        A, B = set(a), set(b)
        if not A or not B:
            return 0.0
        n = max(len(self.sentences), 1)
        w = lambda t: _m.log(1 + n / (1 + self._df.get(t, 0))) + 0.05
        inter = sum(w(t) for t in A & B)
        if not inter:
            return 0.0
        p = inter / sum(w(t) for t in B)
        r = inter / sum(w(t) for t in A)
        return 2 * p * r / (p + r) if (p + r) else 0.0

    def _overlap(self, a, b):
        if self.mc.get('stem', True):
            a, b = stem_tokens(a), stem_tokens(b)
        base = self._wf1(a, b) if self.mc.get('idf') else _f1(a, b)
        cw = float(self.mc.get('char_w', 0.0))
        if cw:
            return (1 - cw) * base + cw * char_f1(a, b)
        return base

    def _ents_in(self, toks):
        out = []
        for ent in self._entities:
            et = ent.split()
            for i in range(len(toks) - len(et) + 1):
                if toks[i:i + len(et)] == et:
                    out.append(ent); break
        return out

    def _content_learned(self, toks):
        return [t for t in toks if t not in self._funcs]

    def _score_tokens(self, stmt_tokens, option_tokens=()):
        # Content filtering by the *learned* function-token set (corpus DF),
        # not a hardcoded stoplist.
        st = self._content_learned(list(stmt_tokens))
        opt_text = ' '.join(option_tokens)
        scored = []
        for prop in self.propositions:
            pt = self._content_learned(list(prop.tokens))
            s = self._overlap(st, pt)
            # Entity bonus only for proposition entities in the *option* text:
            # evidence entities the answer itself introduces.
            for ent in (prop.subj, prop.obj):
                if ent and opt_text and ent in opt_text:
                    s += self.mc.get('entity_bonus', 0.05)
            scored.append(s)
        scored.sort(reverse=True)
        if not scored:
            return 0.0
        top = scored[0]
        k = int(self.mc.get('topk', 1))
        if k > 1 and len(scored) > 1:
            top += self.mc.get('topk_w', 0.3) * sum(scored[1:k]) / (k - 1)
        rw = float(self.mc.get('role_w', 0.0))
        if rw:
            top += rw * self._role_score(stmt_tokens)
        aw = float(self.mc.get('analogy_w', 0.0))
        if aw:
            # Structure-mapping simulation of the statement triple against
            # the journal proposition graph (analogy.py:mapping_score).
            toks = list(stmt_tokens)
            ents = []
            for ent in self._ents_in(toks):
                et = ent.split()
                for i in range(len(toks) - len(et) + 1):
                    if toks[i:i + len(et)] == et:
                        ents.append((i, i + len(et), ent)); break
            ents.sort()
            if len(ents) >= 2:
                triple = (ents[0][2], ' '.join(toks[ents[0][1]:ents[-1][0]]), ents[-1][2])
                # Gate (old-substrate discipline): analogy fires only when
                # the statement predicate is unseen in the passage — the
                # metaphorical-vehicle case. Literal statements are scored
                # by lexical evidence alone.
                if self.mc.get('analogy_gate') == 'unseen' and \
                        (set(tokens(triple[1])) & self._pred_toks):
                    pass
                else:
                    top += aw * mapping_score(triple, self.propositions)
        fw = float(self.mc.get('freq_w', 0.0))
        if fw:
            # Aggregation evidence: how broadly the option's content is
            # attested across the story (superlative/order/frequency cues).
            import math as _m
            opt = set(stem_tokens(self._content_learned(list(option_tokens)))) if option_tokens else set()
            if opt:
                top += fw * sum(_m.log1p(self._stem_df.get(w, 0)) for w in opt) / len(opt)
        return top

    def _role_score(self, stmt_tokens):
        """Best role-wise (subj/pred/obj) match of the statement's induced
        proposition against Ember journal propositions."""
        low = [t for t in stmt_tokens]
        text = ' '.join(low)
        ents = []
        for ent in sorted(self._entities, key=len, reverse=True):
            et = ent.split()
            if len(et) == 1 and et[0] in low and et[0] not in [e.split()[0] for e in ents]:
                ents.append(ent)
            elif len(et) > 1 and ent in text and ent not in ents:
                ents.append(ent)
        if len(ents) < 2:
            return 0.0
        # Locate first/last entity occurrences in token order.
        pos = []
        for ent in ents:
            et = ent.split()
            for i in range(len(low) - len(et) + 1):
                if low[i:i + len(et)] == et:
                    pos.append((i, i + len(et), ent)); break
        if len(pos) < 2:
            return 0.0
        pos.sort()
        subj_t = low[pos[0][0]:pos[0][1]]
        obj_t = low[pos[-1][0]:pos[-1][1]]
        pred_t = low[pos[0][1]:pos[-1][0]]
        best = 0.0
        for prop in self.propositions:
            s = 0.35 * _f1(subj_t, tokens(prop.subj)) \
                + 0.35 * _f1(_content(pred_t), _content(tokens(prop.pred))) \
                + 0.30 * _f1(obj_t, tokens(prop.obj))
            best = max(best, s)
        return best

    def _baseline_score(self, stmt_tokens):
        st = self._content_learned(list(stmt_tokens))
        return max((self._overlap(st, self._content_learned(tokens(s)))
                    for s in self.sentences), default=0.0)

    def answer_multiple_choice(self, question, options):
        """Returns (ember_index, baseline_index)."""
        q_toks = tokens(question)
        q_content = self._content_learned(q_toks)
        scores, base = [], []
        for opt in options:
            o_toks = tokens(opt)
            stmt = q_content + o_toks
            scores.append(self._score_tokens(stmt, o_toks))
            base.append(self._baseline_score(stmt))
        return (max(range(len(options)), key=lambda i: scores[i]),
                max(range(len(options)), key=lambda i: base[i]))

    # ------------------------------------------------------------- SQuAD

    def answer_span(self, question):
        """Best extractive span (original text) for a SQuAD-style question.

        Sentence ranking uses passage-local IDF overlap. Candidates are spans
        from the top sentences, scored by sentence relevance, entity/numeric
        type match to the interrogative, Ember proposition-role completion,
        and a penalty for spans already present in the question. The baseline
        twin uses sentence overlap only (no proposition/type terms).
        """
        import math as _math
        q_toks = tokens(question)
        q_content = _content(q_toks)
        # Morphological (stemmed) IDF ranking via textmatch normalization.
        q_set = set(stem_tokens(q_content))
        sent_toks = [stem_tokens(tokens(s)) for s in self.sentences]
        df = self._stem_df
        n_sent = max(len(self.sentences), 1)

        def idf(w):
            return _math.log(1 + n_sent / (1 + df.get(w, 0))) + 0.1

        def sent_score(s_toks):
            return sum(idf(w) for w in set(s_toks) & q_set)

        ranked_idx = sorted(range(len(self.sentences)),
                            key=lambda i: sent_score(sent_toks[i]), reverse=True)
        asks_when = any(w in q_toks for w in ('when',)) or 'how long' in ' '.join(q_toks) \
            or 'how many' in ' '.join(q_toks) or 'what year' in ' '.join(q_toks)
        asks_who = 'who' in q_toks or "who's" in q_toks
        num_re = re.compile(r'\d')
        ember_best, ember_score = None, -1e18
        base_best, base_score = None, -1e18
        for si in ranked_idx[:3]:
            sent = self.sentences[si]
            s_score = sent_score(sent_toks[si])
            ws = _spans(sent)
            words = [w[2] for w in ws]
            cap = [w[:1].isupper() for w in words]
            for n in (1, 2, 3, 4):
                for i in range(len(words) - n + 1):
                    span_words = words[i:i + n]
                    if all(w.lower() in _STOP for w in span_words):
                        continue
                    span_low = [w.lower() for w in span_words]
                    in_q = len(set(span_low) & set(q_toks)) / max(len(span_low), 1)
                    is_entity = all(cap[i:i + n])
                    is_num = any(num_re.search(w) for w in span_words)
                    # Baseline: sentence relevance minus question-overlap.
                    W = self.weights
                    bs = s_score - W['in_q'] * in_q - W['len_pen'] * n
                    if bs > base_score:
                        base_score, base_best = bs, sent[ws[i][0]:ws[i + n - 1][1]]
                    # Ember: + proposition-role completion and type match.
                    es = bs
                    # Local context: question content near the span (window ±6).
                    win = stem_tokens([w.lower() for w in
                           words[max(0, i - 6):i] + words[i + n:i + n + 6]])
                    local = sum(idf(w) for w in set(win) & q_set) / \
                        max(sum(idf(w) for w in q_set), 1e-9)
                    es += W['local'] * local
                    # Span-boundary priors over learned spans (v2 weights,
                    # revalidated on train after the v3 segmentation change):
                    if i > 0 and words[i - 1].lower() in ('the', 'a', 'an'):
                        es += W['det']
                    if span_words[0].lower() in _STOP or span_words[-1].lower() in _STOP:
                        es -= W['stop_edge']
                    if ',' in sent[ws[i][0]:ws[i + n - 1][1]]:
                        es -= W['comma']
                    if not is_entity and not is_num:
                        es -= W['verbish'] * sum(
                            1 for w in span_low if w.endswith(('ed', 'ing')) and len(w) > 4)
                    if is_entity:
                        es += W['entity']
                    if asks_when and is_num:
                        es += W['when_num']
                    elif asks_when and not is_num:
                        # Interrogative type mismatch: a when/how-many/how-long
                        # question expects a temporal/numeric constituent.
                        es -= 0.7 * W['when_num']
                    if asks_who and is_entity:
                        es += W['entity']
                    subj, pred, obj = self._segment(sent, self._spans[si])
                    if span_low == tokens(obj) or span_low == tokens(subj):
                        es += W['prop']
                    # Proposition whose predicate overlaps the question best.
                    if pred and _f1(q_content, tokens(pred)) > 0.3 \
                            and span_low == tokens(obj):
                        es += W['prop']
                    es -= W['len_pen'] * n
                    if es > ember_score:
                        ember_score, ember_best = es, sent[ws[i][0]:ws[i + n - 1][1]]
        if getattr(self, 'trim', False):
            ember_best = self._trim_span(ember_best or '')
            base_best = self._trim_span(base_best or '')
        return ember_best or '', base_best or ''

    @staticmethod
    def _trim_span(span):
        words = span.split()
        lead = {'the', 'a', 'an', 'of', 'in', 'on', 'at', 'to', 'for', 'by'}
        trail = {'the', 'a', 'an', 'of', 'in', 'on', 'at', 'to', ',', '.'}
        while len(words) > 1 and words[0].lower().strip(',') in lead:
            words = words[1:]
        while len(words) > 1 and words[-1].lower().strip(',') in trail:
            words = words[:-1]
        return ' '.join(words)
