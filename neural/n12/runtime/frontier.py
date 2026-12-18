"""Occurrence-local readings on a single document cut. None of these are state writes."""
from collections import defaultdict
from itertools import groupby
from alignment import AUX, BE, DET, JOIN, MODAL, NEG, PREP, PRON, date, denied, plain, qwords
from prose import words


def surface(view, span):
    event=view.rows[span[0].site]
    start=event['meta']['start']
    return event['raw'][span[0].start-start:span[-1].end-start]


def quoted(view, span):
    e=view.rows[span[0].site]
    prefix=e['raw'][:span[0].start-e['meta']['start']]
    return (prefix.count('"')%2 or prefix.rfind('“')>prefix.rfind('”')
            or prefix.rfind('‘')>prefix.rfind('’') or prefix.lstrip().startswith("'"))


def address(span):
    return (span[0].site,span[0].start,span[-1].end)


def group_pointer(view,ws,question,frontier):
    """A collective argument must have a preceding, intact coordinated mention."""
    from warrants import Proof
    q=qwords(question)
    if len(q)<6 or q[0]!='who' or q[1] not in BE or 'and' not in q[3:]:return
    out=[]
    previous=[]
    for _,group in groupby(ws,key=lambda w:w.site):
        prior,previous=previous,list(group)
        row=previous
        s=[w.form for w in row]
        if len({w.clause for w in row})!=1:continue
        if not prior or row[0].site!=prior[0].site+1 or 'them' not in s:continue
        forms=[w.form for w in prior]
        if set(s+forms)&MODAL or denied(s+forms) or quoted(view,row) or quoted(view,prior):continue
        j=s.index('them')
        if j<3 or s[j-2:j]!=q[1:3] or s[:j-2]==['they']:continue
        for stop in range(6,len(q)+1):
            names=q[3:stop]
            if forms[:len(names)]!=names or 'and' not in names or q[stop:]!=s[j+1:]:continue
            if len(forms)<=len(names) or forms[len(names)] in JOIN:continue
            if not all(w.raw.istitle() or w.form=='and' for w in prior[:len(names)]):continue
            sites=(row[0].site,prior[0].site)
            frontier.retain(row[:j-2],'unresolved','actor',sites,assumption='group reference')
            out.append(Proof(row[0].i,row[j-3].i,'actor',sites,'group pointer','group reference',tuple(names)))
    return out


def names(view, prior, token):
    """Candidate mentions are prior, overt, local spans. Never look ahead."""
    for row in prior:
        if not row or row[-1].site>=token.site:continue
        forms=[x.form for x in row]
        if denied(forms) or set(forms)&MODAL or quoted(view,row):continue
        start=0
        while start<len(row):
            end=start
            while end<len(row):
                w=row[end]
                if (not w.raw.istitle() or w.form in DET|PREP|PRON|AUX|JOIN or date(w.form)
                    or (end>start and w.gap.strip())):break
                end+=1
            if start<end and end-start<=4 and not quoted(view,row[start:end]):
                if token.form in ('she','he') or (
                    end-start>1 and token.form in (row[start].form,row[end-1].form)):
                    yield row[start:end]
            start=max(end,start+1)


class Familiarity:
    """Index explicit long names in a single cut. No cross-document pronoun binding."""
    def __init__(self,view,charts):
        self.view=view
        self.index=defaultdict(list)
        for ws in charts.values():
            for _,group in groupby(ws,key=lambda w:w.clause):
                row=list(group)
                e=view.rows[row[0].site]
                if denied([w.form for w in row]) or any(w.form in MODAL for w in row):continue
                if any(c in e['raw'] for c in '“”"‘') or e['raw'].lstrip().startswith("'"):continue
                current=[]
                def store():
                    if 2<=len(current)<=4:
                        for word in {current[0].form,current[-1].form}:
                            self.index[e['source'],e['meta']['scope'],word].append(tuple(current))
                for w in row:
                    valid=w.raw.istitle() and w.form not in DET|PREP|PRON|AUX|JOIN and not date(w.form)
                    if not valid or w.gap.strip():
                        store()
                        current=[]
                    if valid:current.append(w)
                store()

    def earlier(self,token):
        e=self.view.rows[token.site]
        return [s for s in self.index.get((e['source'],e['meta']['scope'],token.form),())
                if s[0].site<token.site and self.view.rows[s[0].site]['at']<=e['at']]

    def participant(self,ws,site,start,end):
        """A surviving short subject may still lack a participant identity."""
        row=[w for w in ws if w.site==site]
        if not row or row[0].start!=start or row[0].end!=end or not row[0].raw.istitle():return
        if row[0].form in PRON|DET|AUX|PREP or quoted(self.view,row):return
        if denied([w.form for w in row]) or any(w.form in MODAL for w in row):return
        token=row[0]
        options=self.earlier(token)
        if not any(self.view.rows[s[0].site]['meta']['doc']!=self.view.rows[site]['meta']['doc']
                   for s in options):return
        return token,confirmed_mention(self.view,token,options)

def resolve_mention(view, prior, token, familiarity=None):
    options=(familiarity.earlier(token) if familiarity is not None and token.form not in PRON
             else list(names(view,prior[-3:],token)))
    return confirmed_mention(view,token,options)


def confirmed_mention(view,token,options):
    target=address([token])
    live={address(s):s for s in options}
    replies=[r for r in view.rows.values() if r['kind']=='clarification'
             and tuple(r['mention'])==target and tuple(r['antecedent']) in live
             and r['at']<=view.at and view.source in (None,r['source'])]
    selected={tuple(r['antecedent']) for r in replies}
    if len(selected)==1:
        return options,live[next(iter(selected))],tuple(r['id'] for r in replies)
    return options,(),()


def speaker_options(view,ws):
    """Only an explicit reply can connect a source speaker to a written name."""
    for i,w in enumerate(ws):
        for j in range(i,min(i+4,len(ws))):
            p=ws[j]
            if p.site!=w.site or (j>i and p.gap.strip()):break
            if not p.raw.istitle() or p.form in PRON|AUX|DET|{'i'}:break
            if quoted(view,[p]):break
            yield ws[i:j+1]


def clarify_speaker(m,name,at):
    from reading import live
    view=m.view(at)
    mentions=[]
    for events in live(view,'local').values():
        ws=words(events)
        mentions.extend((w,ws) for w in ws if w.form=='i' and not quoted(view,[w]))
    if len(mentions)!=1:raise ValueError('Which speaker and occurrence do you mean?')
    token,ws=mentions[0]
    matches=[s for s in speaker_options(view,ws) if surface(view,s).casefold()==name.casefold()]
    if len(matches)!=1:raise ValueError('Give one unambiguous name from the same report.')
    return m._add('clarification','speaker',mention=address([token]),
                  antecedent=address(matches[0]),at=at,raw=name)


def clarify(m,mention,name,at):
    """Bind one live mention to an earlier span in the same account."""
    from reading import live
    v=m.view(at)
    matches=[]
    charts={k:words(ev) for k,ev in live(v,'local').items()}
    index=Familiarity(v,charts)
    for ws in charts.values():
        prior=[]
        for _,group in groupby(ws,key=lambda w:w.clause):
            row=list(group)
            token=row[0]
            if token.form==mention.casefold() and not quoted(v,row):
                opts,_,_=resolve_mention(v,prior,token,index)
                choices=[s for s in opts if surface(v,s).casefold()==name.casefold()]
                if len(choices)==1:matches.append((token,choices[0]))
            prior.append(row)
    if len(matches)!=1:raise ValueError('Which occurrence and full name do you mean?')
    token,chosen=matches[0]
    return m._add('clarification','speaker',mention=address([token]),
                  antecedent=address(chosen),at=at,raw=name)


class Frontier:
    def __init__(self,view):
        self.view=view
        self.notes=[]
        self.references=[]
        self.confirmed={}
        self.opposed=set()
        self.signs=defaultdict(lambda:defaultdict(list))
        self.incomplete=False
        self.familiarity=None

    def retain(self,span,state,role,sites=(),**fields):
        if not span:return
        doc=self.view.rows[span[0].site]
        support=list(dict.fromkeys((span[0].site,*sites)))
        item=dict(text=surface(self.view,span),span=address(span),role=role,
                  state=state,source=doc['source'],doc=doc['meta']['doc'],
                  scope=doc['meta']['scope'],support=support,**fields)
        if item not in self.notes:self.notes.append(item)

    def refer(self,token,alternatives,port,role):
        grouped=defaultdict(list)
        for span in alternatives:grouped[surface(self.view,span)].append(span)
        # One pseudo-count per alternative and one for an unobserved referent.
        counts={label:len({self.view.rows[s[0].site]['raw'].strip().casefold() for s in mentions})+1
                for label,mentions in grouped.items()}
        total=sum(counts.values())+1
        for label,mentions in grouped.items():
            span=mentions[-1]
            info=dict(text=label,span=address(span),mention=address([token]),surface=token.raw,
                      support=[s[0].site for s in mentions]+[token.site],weight=counts[label]/total)
            self.references.append(info)
            self.retain(port if role!='actor' else span,'unresolved',role,info['support'],
                        assumption=label,mention=info['mention'],weight=info['weight'])

    def signed(self,op,actor,item,qualifiers,port,role,negative,want_negative,*,agent_open=False):
        if (not actor and not agent_open) or not item or not port:return
        e=self.view.rows[port[0].site]
        def keys(span):return plain([w.form for w in span])
        signature=(e['meta']['doc'],e['at'],op,keys(actor),keys(item),keys(qualifiers))
        self.signs[signature][negative].append((port,role))
        if negative!=want_negative:
            self.retain(port,'contradicted',role,operator=op,negative=negative)
        if len(self.signs[signature])==2:
            both=[p for group in self.signs[signature].values() for p,r in group]
            self.opposed.update(address(p) for p in both)
            self.notes=[x for x in self.notes if x['span'] not in self.opposed or x['state']!='contradicted']
            self.retain(port,'disputed',role,[p[0].site for p in both],operator=op)

    def describe(self):
        grouped=defaultdict(list)
        for r in self.references:grouped[r['mention']].append(r)
        groups=[dict(mention=k,choices=v,unknown=1-sum(x['weight'] for x in v)) for k,v in grouped.items()]
        state=next((s for s in ('disputed','scoped','contradicted') if any(
            x['state']==s for x in self.notes)),'unresolved')
        for n in self.notes:
            if n['span'] in self.opposed:n['state']='disputed'
        pending=[n for n in self.notes if n['state']=='unresolved' and 'weight' not in n]
        for n in pending:n['weight']=1/(len(pending)+1)
        return dict(state=state,hypotheses=self.notes,references=self.references,
                    reference_groups=groups,reference_unknown=groups[0]['unknown'] if len(groups)==1 else None,
                    incomplete=self.incomplete,unknown_weight=1/(len(pending)+1))
