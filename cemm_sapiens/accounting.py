"""Map raw journal positions to executed semantic witnesses without rewriting the input."""
import unicodedata
from .obligations import inventory,report,link,snapshot,seal
from .reconstruction import realizations

def norm(x):
    return unicodedata.normalize('NFC',str(x)).casefold().replace('’',"'")

def prepare(language,text):
    book=inventory(text)
    for i,u in enumerate(book['units']):
        form=norm(u['surface'])
        if all(unicodedata.category(x).startswith('P') for x in form):
            link(book,[i],'syntax','punctuation')
        elif language:
            t=language.lexicon.word(form)
            if t.has('drop') and t.has('definite','indefinite') and not t.has(
                    'person_ref','poss_ref','possessive','number','quantifier','negative','neg',
                    'relative','demonstrative'):
                link(book,[i],'syntax','determiner')
            elif t.has('aux','cop') and not t.has('neg','negative','modal'):
                link(book,[i],'syntax','auxiliary')
    return book

def spans(forms,phrase):
    parts=norm(phrase).split()
    if not parts:return []
    return [list(range(i,i+len(parts))) for i,w in enumerate(forms)
            if w==parts[0] and forms[i:i+len(parts)]==parts]

def attach(view):
    """Index even empty records, unknown words and derived claims. No requirement
    is silently discharged merely because a parser produced no span for it.
    """
    k=view.k
    for rid,book in k.accounts.items():
        forms=[norm(u['surface']) for u in book['units']]
        byroot={}
        for i,f in enumerate(forms):byroot.setdefault(view._lemma(f),[]).append(i)
        for c,surfaces in view.inputs.get(rid,()):
            tag=view._relation(c.op,c.context)
            entry=snapshot(tag,c.roles,-1 if c.phase=='prevented' else c.sign,c.phase)
            book['claims'][c.uid]=entry
            head=view.derivations.get(c.uid,c.op)
            heads=byroot.get(head,())
            # Separate repeated occurrences of a lexical root in source order.
            if len(heads)==1:
                link(book,heads,'predicate',c.uid,tag)
            elif len(heads)>1:
                siblings=[z.uid for z,_ in view.inputs[rid] if z.op==c.op
                          and z.interpretation==c.interpretation]
                if len(siblings)==len(heads):
                    link(book,[heads[siblings.index(c.uid)]],'predicate',c.uid,tag)
            for port,ident in c.roles:
                raw=surfaces.get(port)
                if not raw:continue
                name=norm(raw)
                options=spans(forms,name)
                if len(options)!=1:continue
                pos=options[0]
                if ident in k.collections and raw==surfaces.get(port):
                    for member,_ in k.collection_members(ident):
                        for alias in realizations(k,member):
                            hits=[p for p in spans(forms,alias) if set(p)<=set(pos)]
                            if len(hits)==1:link(book,hits[0],'member',c.uid,port,member)
                    if len(pos)>1:
                        for j in pos:
                            if view.language and view.language.has(forms[j],'together'):
                                link(book,[j],'coordination',c.uid,port,ident)
                        continue
                if name in realizations(k,ident):
                    link(book,pos,'role',c.uid,port,ident)
                elif view.language and port=='amount' and view.language.scalar(name) is not None:
                    if k.scalars.get(ident)==view.language.scalar(name):
                        link(book,pos,'quantity',c.uid,port,ident,k.scalars[ident])
                elif view.language and view.language.has(name,'subject_ref','object_ref','person_ref','plural_ref'):
                    deps=[f'{e.detail[0]}.{e.detail[1]}' for e in c.proof
                          if e.channel=='report' and e.detail and f'{e.detail[0]}.{e.detail[1]}'!=c.uid]
                    deps=[uid for uid in deps if uid in k._event_index and
                          ident in k._event_index[uid].roles.values()]
                    if deps and ident in k.entities:
                        link(book,pos,'reference',c.uid,port,ident)
                        book['references'].append(dict(uid=c.uid,role=port,entity=ident,parents=deps))
            if c.sign<0 and view.language:
                neg=[i for i,f in enumerate(forms) if view.language.has(f,'neg','negative')]
                if len(neg)==1:link(book,neg,'polarity',c.uid,-1)
        for u in book['units']:
            if not u['links'] and not u['syntax']:
                u['gap']='no recoverable witness' if book['claims'] else 'no admitted event'
            elif u['links'] and all(view.k._event_index[t[1]].interpretation
                                     for t in u['links'] if t[1] in view.k._event_index):
                u['gap']='interpretation dependent'
        k.account_seals[rid]=seal(book)

def query(view,text,decision):
    """Preserve question wording, including terms absent from the compiled joins."""
    book=prepare(view.language,text)
    forms=[norm(u['surface']) for u in book['units']]
    for i,word in enumerate(forms):
        if view.language and view.language.has(word,'interrogative') and decision.program:
            link(book,[i],'syntax','request')
    for j,terms in enumerate(decision.program):
        for n,raw in enumerate(terms):
            term=raw[1] if raw[0]=='not' else raw
            if term[0] in ('event','frame'):
                wanted=term[2].rsplit('::',1)[-1]
                hits=[i for i,f in enumerate(forms) if
                      view._lemma(f)==wanted or view.language and wanted in {
                          meaning for meaning,_ in
                          view.language.probable_operator_meanings(f)}]
                if len(hits)==1:link(book,hits,'predicate',j,n,term[2])
            for x in term[1:]:
                if not isinstance(x,str) or x not in view.k.entities:continue
                for alias in realizations(view.k,x):
                    matches=spans(forms,alias)
                    if not matches and ' ' not in alias:
                        matches=[[i] for i,form in enumerate(forms)
                                 if form.removesuffix("'s")==norm(alias)]
                    if term[0]!='ordinal' and view.language:
                        matches=[hit for hit in matches if not any(
                            view.language.has(forms[i],'ordinal') for i in hit)]
                    if len(matches)==1:link(book,matches[0],'constraint',j,n,x)
                # A canonical collection is an identity in its own right,
                # while its surface realization is distributed across the
                # member nominals and coordination marker.
                if x in view.k.collections and view.language:
                    for member,_ in view.k.collection_members(x):
                        for alias in realizations(view.k,member):
                            matches=spans(forms,alias)
                            if len(matches)==1:
                                link(book,matches[0],'member',j,n,member)
                    for i,form in enumerate(forms):
                        if view.language.has(form,'together'):
                            link(book,[i],'coordination',j,n,x)
                if (term[0] in ('role','participant','frame_role') and
                        len(term)>=4 and term[3]==x and view.language):
                    tags=(('person_ref','subject_ref','plural_ref')
                          if term[2]=='actor' else
                          ('object_ref','poss_ref') if term[2]=='item' else ())
                    for i,form in enumerate(forms):
                        if tags and view.language.has(form,*tags):
                            link(book,[i],'reference',j,n,x)
            if not view.language:continue
            # Native graph relations retain lexical material that ordinary
            # event/role approximation used to drop.  Link those cues to the
            # exact executable obligation so their presence or omission
            # changes candidate completion continuously.
            if term[0]=='path' and len(term)>=6:
                expected={'origin':'origin','destination':'target',
                          'waypoint':'location'}.get(term[4])
                for i,form in enumerate(forms):
                    # A waypoint preposition carries its own path qualifier;
                    # merely naming the generic waypoint stage must not claim
                    # that token.  Origin and destination roles are canonical
                    # without an additional qualifier edge.
                    if (expected and term[4]!='waypoint' and
                            view.language.lexicon.word(form).role()==expected):
                        link(book,[i],'path_stage',j,n,term[4])
            elif term[0]=='path_qualifier' and len(term)>=7:
                for hit in spans(forms,str(term[6])):
                    link(book,hit,'path_qualifier',j,n,term[6])
            elif term[0]=='ordinal' and len(term)>=3:
                wanted=term[2]
                for i,form in enumerate(forms):
                    word=view.language.lexicon.word(form)
                    value=(-1 if word.has('last','latest','end') else
                           view.language.lexicon.ordinal.get(form))
                    if word.has('ordinal') and value==wanted:
                        link(book,[i],'ordinal',j,n,wanted)
            elif term[0] in ('quantity','historical_quantity','quantity_window'):
                unit=next((str(x) for x in term[1:] if isinstance(x,str) and
                           not x.startswith('?') and x not in view.k.entities),None)
                if unit:
                    hits=[i for i,form in enumerate(forms)
                          if view._lemma(form).removesuffix('s')==
                             view._lemma(unit).removesuffix('s')]
                    if len(hits)==1:link(book,hits,'quantity_unit',j,n,unit)
                for i,form in enumerate(forms):
                    word=view.language.lexicon.word(form)
                    if (word.has('quantity','quantifier','earliest','latest','end') or
                            word.role() in ('location','before','after')):
                        link(book,[i],'quantity_scope',j,n,term[0])
            elif term[0] in ('state','historical_state','qualified','enclosed'):
                relation=str(term[1]).rsplit('::',1)[-1]
                hits=[i for i,form in enumerate(forms)
                      if view._lemma(form)==view._lemma(relation)]
                if len(hits)==1:link(book,hits,'state_relation',j,n,relation)
                if '::' not in str(term[1]):
                    for i,form in enumerate(forms):
                        if view.language.has(form,'discourse','identity_cue',
                                             'assertion','correction'):
                            link(book,[i],'actual_scope',j,n,relation)
            elif term[0] in ('content','content_frame'):
                for i,form in enumerate(forms):
                    if view.language.has(form,'goal_link'):
                        link(book,[i],'content_link',j,n,term[0])
            if (term[0] in ('role','participant','frame_role') and len(term)>=4
                    and term[2]=='relation'):
                for i,form in enumerate(forms):
                    if view.language.lexicon.word(form).role():
                        link(book,[i],'relation_marker',j,n,term[3])
    for u in book['units']:
        if not u['links'] and not u['syntax']:u['gap']='no explicit query witness'
    return report(book)
