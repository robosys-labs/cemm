"""Discourse constraints on person references. Never infer pronouns from names.

Every lexical question here -- whether a form is a third-person pronoun,
which gender class it carries, whether a referent is a named person, and
which event classes make a recipient/patient/location salient -- is
answered from the loaded language's curriculum tags.  No spelling of any
one language appears in this module.
"""
from .situation import key,unique
from .nucleus import Evidence

_GENDER=('male','female')

def _lexicon(view):
    lang=getattr(view,'language',None)
    return lang.lexicon if lang else None

def _word_tags(view,form):
    lex=_lexicon(view)
    return lex.word(form).tags if lex else frozenset()

def person_form(label,language=None):
    """The curriculum gender class a label's head noun declares, or ''.

    Names and occupations supply no evidence: only a form carrying an
    exclusive ``male``/``female`` curriculum tag classifies.
    """
    if not label or not language:return ''
    words=key(str(label)).split()
    if not words:return ''
    tags=language.tags(words[-1])
    return next((g for g in _GENDER if g in tags and
                 not any(o in tags for o in _GENDER if o!=g)),'')

def entity_form(view,ident):
    """Return only explicitly grounded person-form evidence for an entity."""
    direct=person_form(view.display(ident),getattr(view,'language',None))
    if direct:return direct
    forms=set()
    for claim in view.claims:
        roles=dict(claim.roles)
        if claim.op!='state' or roles.get('actor')!=ident:continue
        if key(view.display(roles.get('relation')))!='kind':continue
        form=person_form(view.display(roles.get('value')),getattr(view,'language',None))
        if form:forms.add(form)
    return next(iter(forms)) if len(forms)==1 else ''

def _proper_display(view,text):
    lex=_lexicon(view)
    return bool(lex and lex.proper_surface(str(text)))

def location(proof,role,label):
    if not proof or not proof[0].detail:return ''
    rid,index=proof[0].detail[:2]
    return f'{rid}.{index}/{role}/{key(label)}'

def bind(view,raw,role,proof):
    lex=_lexicon(view)
    if not lex or role!='actor' or not view.last:return None
    token=lex.word(raw)
    # A third-person pronoun: person/plural reference without first- or
    # second-person marking, exactly as the curriculum tags it.
    if not (token.has('person_ref','plural_ref')
            and not token.has('first_person','second_person')):
        return None
    gender=next((g for g in _GENDER if token.has(g)),'')
    gendered=bool(gender)
    plural_nonfirst=token.has('plural_ref') and not token.has('first_person')
    last=view.last[-1]
    actor=dict(last.roles).get('actor')
    if not actor:return None
    if view._has(last.op,'cause'):
        patient=dict(last.roles).get('item')
        if patient and patient in view.k.entities and 'event' not in view.k.entities[patient].types:
            proof.extend(last.proof)
            return patient
    if actor in view.k.collections and plural_nonfirst:
        proof.extend(last.proof)
        return actor
    options={}
    def add(ident,claim):
        if ident in view.k.entities:
            if 'event' not in view.k.entities[ident].types:
                if gendered:
                    words=key(view.display(ident)).split()
                    tags=set().union(*(view.language.tags(w) for w in words))
                    if (tags & {'thing','food','place','container','object_ref'} and
                            not tags & {'person','animate','person_ref','pron_person'}):
                        return
                if (gendered and 'animate' in tags
                    and 'person' not in tags and actor in view.k.entities
                    and 'person' in view.k.entities[actor].types and ident!=actor
                    and key(view.display(ident)) not in view.knowledge.pronouns):
                    return
                options.setdefault(ident,claim)
        elif ident in view.k.mentions:
            for i,_ in view.k.binding_options(ident):options.setdefault(i,claim)
        elif ident in view.k.collections:
            for i,_ in view.k.collections[ident].members:options.setdefault(i,claim)
    add(actor,last)
    # A transfer or speech event makes its recipient/addressee a second
    # salient antecedent for a following pronoun.
    if view._has(last.op,'transfer','communication','speaker'):
        add(dict(last.roles).get('to'),last)
    # An event whose patient is a person (met, saw, thanked, found...)
    # introduces that person as a salient antecedent; a person-like or
    # properly named patient qualifies, whatever the verb's spelling.
    ident=dict(last.roles).get('item')
    if ident and (person_form(view.display(ident),view.language)
                  or _proper_display(view,view.display(ident))):add(ident,last)
    # A directed gesture/expression toward a person likewise leaves
    # that person salient through its location port.
    target=dict(last.roles).get('location')
    if target and person_form(view.display(target),view.language):add(target,last)
    for prior in reversed(view.last[:-1]):
        if prior.context!=last.context:break
        if prior.op!=last.op:
            # A pronoun continuation still has the preceding alternatives in
            # scope, even when its own antecedent was uniquely constrained.
            if not any(e.channel=='report' and e.detail and e.detail[0]!=last.uid.split('.')[0] for e in last.proof):break
            if not any(e.channel=='report' and e.detail and e.detail[0]==prior.uid.split('.')[0] for e in last.proof):break
        add(dict(prior.roles).get('actor'),prior)
    known=view.knowledge.pronouns
    compatible=[]
    for ident,claim in options.items():
        name=key(view.display(ident))
        if name in known:
            proof.extend(Evidence(s,'lesson') for s in view.knowledge.evidence['pronoun',name])
            if raw not in known[name]:continue
        elif not plural_nonfirst:
            form=entity_form(view,ident)
            if form:
                for c in view.claims:
                    r=dict(c.roles)
                    if (c.op=='state' and r.get('actor')==ident and
                        key(view.display(r.get('relation')))=='kind' and
                        person_form(view.display(r.get('value')),view.language)):
                        proof.extend(c.proof)
                if form!=gender:continue
        compatible.append(ident)
    if not compatible and options:return False
    if len(options)<2:return None
    for x in options:proof.extend(options[x].proof)
    if len(compatible)==1:return compatible[0]
    if actor in view.k.mentions and view.k.mentions[actor].label==raw and set(compatible)=={i for i,_ in view.k.binding_options(actor)}:
        return actor
    address=location(proof,role,raw)
    # An explicit pronoun lesson is positive evidence for its referent
    # without excluding untaught alternatives (open world): weight it
    # above unbacked candidates so the taught referent leads the
    # distribution while the mention stays honestly unresolved.
    mention=view.k.mention(address,raw,[(x,2. if key(view.display(x)) in known
                                          and raw in known[key(view.display(x))] else 1.)
                                         for x in compatible],
                           features=(('address',address),),evidence=unique(proof))
    view.labels[mention]=raw
    return mention
