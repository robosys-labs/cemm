"""Construct relational questions without inspecting answer values."""
from itertools import product
from .situation import key,singular

def relatives(parser,w):
    """A referent may be constrained by its role or a property in another clause.

    Every trigger is a curriculum tag or declared role read through the
    view's language: person/animate/placeholder heads, relative and
    instrumental links, possessive ``of``-links, and the declared
    relation-noun vocabulary.  No surface spelling is named here.
    """
    from .questions import phrase
    lang=getattr(parser.v,'language',None)
    def _tag(word,*tags):
        return bool(lang and lang.lexicon.word(word).has(*tags))
    def _role(word):
        fn=getattr(parser,'_wrole',None)
        return fn(word) if fn else ''
    def _has(op,*tags):
        return bool(lang and lang.has(op,*tags))
    if len(w)<3:return
    if (_tag(w[0],'person','animate','unknown_person','placeholder','wildcard')
            and (_tag(w[1],'relative') or _role(w[1])=='with')):
        if _role(w[1])=='with':
            for item in parser.ids(phrase(w[2:])):
                yield '?link',(('state','custody',item,'?link'),)
            return
        op=parser.lex(w[2])
        fields=parser._args(w[3:],op)
        if ((_has(op,'own_state','own_verb','contain')
                or (_has(op,'own') and not _has(op,'move_item')))
                and 'item' in fields):
            for obj in parser.ids(fields['item']):
                yield '?link',(('state','owner' if _has(op,'own_verb') else 'custody',obj,'?link'),)
            return
        actor='actor'
        if _has(op,'receive') and not _has(op,'give'):
            op,actor='give','to'
            if 'origin' in fields:fields['actor']=fields.pop('origin')
        for values in product(*(parser.ids(x) for x in fields.values())):
            yield '?link',(('event','?relative',op),('role','?relative',actor,'?link'),
                           *(('role','?relative',r,v) for r,v in zip(fields,values)))
        return
    _rel_nouns=(lang.lexicon.data.get('relation_nouns',{}) if lang else {})
    if w[0] in _rel_nouns and _role(w[1])=='possessor':
        for x in parser.ids(phrase(w[2:])):
            yield '?link',(('state',_rel_nouns[w[0]],x,'?link'),)
        return
    _rel_at=next((i for i,x in enumerate(w) if _tag(x,'relative')),None)
    if _rel_at is not None:
        i=_rel_at
        noun=phrase(w[:i])
        body=w[i+1:]
        if len(body)<2:return
        for person in parser.ids(phrase(body[:-1])):
            op=parser.lex(body[-1])
            _nw=noun.split()
            _generic=bool(_nw and (_tag(_nw[-1],'wildcard','placeholder','object_ref','thing')
                                   or _nw[-1] in ('item',)))
            ids=('?link',) if _generic else parser.ids(noun)
            for ident in ids:
                if _has(op,'own_state','own'):
                    yield ident,(('state','owner' if _has(op,'own_verb') else 'custody',ident,person),)
                else:
                    yield ident,(('event','?relative',op),('role','?relative','actor',person),('role','?relative','item',ident))
