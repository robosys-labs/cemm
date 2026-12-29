"""Construction learning. Utterances are data. A new instance has no rules."""
from collections import defaultdict
from hashlib import sha256
from itertools import product
from math import exp,log
import json
import re
import unicodedata

from .chart import Chart
from .world import freeze,instantiate

def units(text):
    return tuple(re.findall(r"\w+(?:['’\-]\w+)*|[^\s\w]",
                            unicodedata.normalize("NFC",text).casefold()))


def leaves(expr):
    if isinstance(expr,tuple):
        for item in expr:
            yield from leaves(item)
    else:
        yield expr


def replace(expr,old,new):
    if expr==old:
        return new
    return tuple(replace(t,old,new) for t in expr) if isinstance(expr,tuple) else expr


class Language:
    """One reversible construction store per community or interaction context."""

    def __init__(self):
        self.chart=Chart()
        self.breaks=set()
        self.ignore=set()
        self.samples={}
        self.contrasts={}
        self.truth={}
        self.roles={}
        self.key={}
        self.default_role=''
        self.words=set()

    def chunks(self,text):
        out=[]
        for word in units(text):
            if word in self.breaks:
                if out:
                    yield tuple(out)
                    out=[]
            elif word not in self.ignore:
                out.append(word)
        if out:
            yield tuple(out)

    def tokens(self,text):
        return tuple(w for chunk in self.chunks(text) for w in chunk)

    def add(self,category,rhs,meaning,weight,origin):
        self.chart.add(category,rhs,meaning,weight,origin)
        self.words.update(w.casefold() for w in rhs if not w.startswith('$'))

    def point(self,form,entity,source,weight=1.):
        self.add('E',self.tokens(form),entity,weight,source)

    def teach(self,text,tree,anchors,source,weight=1.,goal='S',*,keep_names=True):
        """Induce slots from correspondence between spans and a demonstration.

        Anchors are optional alignments from joint attention. An existing
        unambiguous referential mapping can supply the alignment instead.
        """
        tokens=self.tokens(text)
        tree=freeze(tree)
        symbols=set(leaves(tree))
        supplied={self.tokens(k):v for k,v in anchors.items()}
        if any(not k or v not in symbols for k,v in supplied.items()):
            raise ValueError("invalid alignment")
        # Prefer longer spans. Ambiguous or unaligned symbols stay in the
        # construction as constants instead of becoming accidental roles.
        i=0
        rhs=[]
        bindings={}
        used=set()
        while i<len(tokens):
            for j in range(len(tokens),i,-1):
                phrase=tokens[i:j]
                ref=supplied.get(phrase)
                if ref is None and not anchors:
                    readings=self.chart.parse(phrase,goal='E')
                    if readings and not self.chart.truncated:
                        best=readings[0]
                        # Require a uniquely preferred correspondence. Do not
                        # turn a tie into a role through iteration order.
                        mass=sum(exp(p.score-best.score) for p in readings)
                        if best.meaning in symbols and 1/mass>.5:
                            ref=best.meaning
                if ref and ref not in bindings:
                    if phrase in supplied:
                        used.add(phrase)
                    bindings[ref]=f'${len(rhs)}'
                    rhs.append('$E')
                    i=j
                    break
            else:
                rhs.append(tokens[i])
                i+=1
        if used!=set(supplied):
            raise ValueError("missing or repeated alignment")
        template=instantiate(tree,bindings)
        if not rhs:
            raise ValueError("empty demonstration")
        if keep_names:
            for phrase,entity in supplied.items():
                self.add('E',phrase,entity,weight,source)
        # Infer lexical variables by contrast with a previously aligned
        # demonstration. A variable must predict BOTH surface and tree edits.
        item=(tuple(rhs),template,goal)
        sample=self.samples.setdefault(source,{})
        if item in sample:
            return
        sample[item]=weight
        self.add(goal,rhs,template,weight,source)
        for other,examples in self.samples.items():
            for (r,t,g),w in examples.items():
                if g!=goal or len(r)!=len(rhs):
                    continue
                diff=[k for k,x in enumerate(r) if x!=rhs[k]]
                if len(diff)!=1:
                    continue
                k=diff[0]
                if rhs[k].startswith('$') or r[k].startswith('$'):
                    continue
                # Find a unique leaf substitution. Avoid the trivial rule
                # which replaces the entire meaning or a control position.
                old=set(leaves(t))-set(leaves(template))
                new=set(leaves(template))-set(leaves(t))
                if len(old)!=1 or len(new)!=1:
                    continue
                a,b=next(iter(old)),next(iter(new))
                if (a.startswith(('$','?')) or b.startswith(('$','?')) or
                    replace(t,a,b)!=template or a==t[0] or b==template[0]):
                    continue
                category='L'+sha256(repr(sorted(((a,r[k]),(b,rhs[k])))).encode()).hexdigest()[:20]
                new_rhs=list(rhs)
                new_rhs[k]='$'+category
                pair=(other,source)
                self.add(category,[r[k]],a,1.,pair)
                self.add(category,[rhs[k]],b,1.,pair)
                self.add(goal,new_rhs,replace(t,a,f'${k}'),min(weight,w),pair)
                # Save the contrast, including the constructor and role
                # paths where substitution was observed. Reuse it across
                # changes of surrounding syntax in either teaching order.
                self.contrasts[category]=(pair, ((r[k],a),(rhs[k],b)),t,a,g)
        for category,(pair,entries,original,marker,g) in self.contrasts.items():
            for producer,examples in self.samples.items():
                if source not in pair and producer!=source:
                    continue
                for (seq,semantic,kind),w in examples.items():
                    if kind!=g:
                        continue
                    for token,symbol in entries:
                        if seq.count(token)!=1 or symbol not in set(leaves(semantic)):
                            continue
                        # Only license changes that preserve the demonstrated
                        # meanings up to a renumbering of aligned child slots.
                        def skeleton(node,slot):
                            if isinstance(node,tuple):
                                return tuple(skeleton(x,slot) for x in node)
                            return None if node.startswith('$') else (0 if node==slot else node)
                        if skeleton(semantic,symbol)!=skeleton(original,marker):
                            continue
                        at=seq.index(token)
                        pattern=seq[:at]+('$'+category,)+seq[at+1:]
                        self.add(kind,pattern,replace(semantic,symbol,f'${at}'),w,
                                 tuple(dict.fromkeys((*pair,producer))))

    def teach_template(self,text,template,anchors,source,weight=1.,goal='T'):
        """Teach a native template construction from an utterance correspondence.

        Anchors map surface spans to native template leaves (operators, values,
        holes). Slot categories are derived from tree positions by the chart;
        no lexical tag lists are required. Unanchored tokens stay literal.
        Sentence-final punctuation is orthography, not grammar: it is stripped
        here exactly as parse_template strips it.
        """
        _text=str(text).strip()
        while _text and _text[-1] in '.?!':
            _text=_text[:-1].rstrip()
        return self.teach(_text,template,anchors,source,weight,goal=goal,keep_names=False)

    def parse_template(self,text,goal='T',limit=8,max_span_tokens=6,familiar=(),closed=()):
        """Parse text into native template trees (complete coverings only)."""
        return tuple(m for m, _s, _src in self.parse_template_scored(
            text,goal=goal,limit=limit,max_span_tokens=max_span_tokens,familiar=familiar,closed=closed))

    def parse_template_scored(self,text,goal='T',limit=8,max_span_tokens=6,familiar=(),closed=()):
        """Parse into (tree, score, sources) ranked by chart score, then specificity."""
        return tuple((p.meaning, float(p.score), tuple(p.sources)) for p in self._parse_template_parses(
            text,goal=goal,limit=limit,max_span_tokens=max_span_tokens,familiar=familiar,closed=closed))

    def _parse_template_parses(self,text,goal='T',limit=8,max_span_tokens=6,familiar=(),closed=()):
        tokens=self.tokens(text)
        while tokens and not any(ch.isalnum() for ch in tokens[0]):
            tokens=tokens[1:]
        while tokens and not any(ch.isalnum() for ch in tokens[-1]):
            tokens=tokens[:-1]
        if not tokens:
            return ()
        temporary='@surface:'+sha256(text.encode()).hexdigest()[:16]
        edge_closed=set(self.ignore)|set(self.breaks)
        try:
            for start in range(len(tokens)):
                for stop in range(start+1,min(len(tokens),start+max_span_tokens)+1):
                    span=tokens[start:stop]
                    if any(x in edge_closed for x in span):
                        continue
                    if any(not any(ch.isalnum() for ch in tok) for tok in span):
                        continue
                    # NOTE: function words may legitimately appear *inside* a
                    # participant span (``the Amazon``, ``carry to Tomas``);
                    # the closed-class guard is applied at rule level below
                    # (unary closed lexical rules are never slot fillers).
                    # Per-token penalty: literal-anchored parses (fewer slotted
                    # tokens) outrank all-slot parses covering the same tokens.
                    # Familiar session words (known/encountered vocabulary)
                    # get a creation bonus, mirroring recall-before-composition.
                    _w=.04**len(span)
                    if familiar and all(tok in familiar for tok in span):
                        _w*=4.0
                    self.add('E',span,' '.join(span),_w,temporary)
            _prefer_cache={}
            # NOTE: Chart.pack `prefer` hook was tried for familiarity-aware beam
            # retention and reverted: walking meaning trees per pack operation
            # slowed parsing ~5x with no measurable gain (temporary-span weights
            # above already bias toward familiar=familiar spans). The hook
            # remains available on Chart.parse for future cheap predictors.
            _rule_filter=None
            if closed:
                _is_closed = closed if callable(closed) else (lambda tok: tok in closed)
                # A unary lexical rule for a closed-class form is grammar, never
                # a slot filler (e.g. an induced L -> 'did'); reject it here
                # without mutating learned rules. Tag-free languages declare no
                # closed class, so their span grammar is unrestricted.
                _rule_filter = lambda rule: not (len(rule.rhs) == 1 and _is_closed(rule.rhs[0]))
            parses=self.chart.parse(tokens,goal=goal,limit=limit,rule_filter=_rule_filter)
        finally:
            self.chart.retract(temporary)
        def _specificity(tree):
            if isinstance(tree,tuple):
                return sum(_specificity(x) for x in tree)
            return 1 if isinstance(tree,str) and tree else 0
        # Chart score first (literal-heavier productions beat all-slot ones);
        # specificity breaks score ties (e.g. intended/future vs plain).
        return tuple(sorted(parses,key=lambda p:(-p.score,-_specificity(p.meaning))))

    def rules_export(self):
        """Exact construction memory for checkpoint round-trips."""
        out = []
        for (lhs, rhs, template), evidence in sorted(
                self.chart._memory.items(), key=lambda item: repr(item[0])):
            out.append((lhs, tuple(rhs), template,
                        tuple(sorted((str(src), float(w)) for src, w in evidence.items()
                                     if src is not None))))
        return tuple(out)

    def rules_load(self, rows):
        """Restore construction memory produced by :meth:`rules_export`."""
        for row in rows or ():
            if not row:
                continue
            lhs, rhs, template, *rest = row
            for src, weight in (rest[0] if rest else ()):
                self.chart.add(str(lhs), tuple(rhs), template, float(weight), str(src))

    def infer_leaf(self,text,tree,source,weight=1.):
        """Fill a missing lexical item through inverse execution of known rules."""
        tokens=self.tokens(text)
        target=freeze(tree)
        by_cat=defaultdict(list)
        for rule in self.chart.rules():
            if (rule.lhs not in ('S','E') and len(rule.rhs)==1
                and not rule.rhs[0].startswith('$') and isinstance(rule.meaning,str)
                and not rule.meaning.startswith('$')):
                by_cat[rule.lhs].append(rule)
        hypotheses=set()
        for i,w in enumerate(tokens):
            if w in self.words:
                continue
            for cat,entries in by_cat.items():
                for rule in entries[:2]:
                    substitute=tokens[:i]+rule.rhs+tokens[i+1:]
                    for parse in self.chart.parse(substitute):
                        for v in set(leaves(target))-set(leaves(parse.meaning)):
                            if (not v.startswith(('$','?')) and
                                replace(parse.meaning,rule.meaning,v)==target):
                                hypotheses.add((cat,w,v))
        for cat,w,v in sorted(hypotheses):
            self.add(cat,[w],v,weight/len(hypotheses),source)
        return tuple(sorted(hypotheses))

    def retract(self,source):
        self.samples.pop(source,None)
        remove={s for rule in self.chart.rules() for s in rule.sources
                if s==source or isinstance(s,tuple) and source in s}
        for s in remove:
            self.chart.retract(s)
        self.words={t for r in self.chart.rules() for t in r.rhs if not t.startswith('$')}

    def load(self,data,source):
        self.breaks.update(data.get('breaks',()))
        self.chart.closed.update(data.get('closed',()))
        self.ignore.update(data.get('ignore',()))
        self.truth.update(data.get('truth',{}))
        self.roles.update(data.get('roles',{}))
        self.key.update({k:tuple(v) for k,v in data.get('keys',{}).items()})
        self.default_role=data.get('default_role',self.default_role)
        for cat,groups in data.get('lexicon',{}).items():
            for sym,forms in groups.items():
                for form in forms:
                    self.add(cat,self.tokens(form),sym,1.,source)
        for lhs,seq,tree,*weight in data.get('constructions',()):
            self.add(lhs,seq,tree,weight[0] if weight else 1.,source)
        for item in data.get('demonstrations',()):
            self.teach(item[0],item[1],item[2],source)
