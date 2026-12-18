"""Directed causal constraints on retained words. Only an explicit edge licenses a reason."""
from itertools import groupby
from language import FORMS
from prose import tag, irregular
from alignment import AUX, BE, DET, IRREG, JOIN, MODAL, NEG, PREP, key, qwords, named_actor
from warrants import Proof

# Left phrase is either the event to explain, its cause, or an intentional action.
_CONNECTORS = {
    'effect': ('because of','because','due to','owing to','as a result of','caused by','resulted from'),
    'cause': ('as a result','for this reason','therefore','consequently','thus','so','led to','resulted in',
              'caused','causes','causing'),
    'action': ('in order to','so that'),
}
_MARKERS = sorted(((phrase.split(),side) for side,phrases in _CONNECTORS.items()
                   for phrase in phrases), key=lambda item:-len(item[0]))
_INDIRECT = MODAL | NEG | {'can','must','perhaps','possibly','denies','claimed','no','or','reportedly','allegedly',
                           'apparently','supposed','alleged','rumored',"would've","could've"}
_PRONOUN = {'she','he','they','it','his','her','their','him','them','its'}
_SKIP = AUX|DET
_MOTION = {key(x) for x in FORMS['move']+FORMS['drive']}
_VOLUNTARY = _MOTION | {key(x) for x in ('leave','pause','stop','walk','run','return')}
_CONTROL = {'asked','ordered','told','expected','needed','agreed','requested','urged','instructed',
            'promised','hoped','forced','allowed','failed','managed','persuaded','pleaded','refused'}
_LOC = {'from','to','in','at','into','out','towards','away','across','through','back','home','there'}


def _intent(q):
    if not q:return
    if 'why' in q:return 'reason',q[q.index('why')+1:]
    if q[:3]==['for','what','reason']:return 'reason',q[3:]
    if q[:3]==['for','what','purpose']:return 'purpose',q[3:]
    if q[0] not in ('who','what','which'):return
    rest=q[1:]
    while rest and rest[0] in _SKIP:rest=rest[1:]
    for role,prefixes in (
        ('cause',('reason for','one reason for','cause of','caused','causes','led to','resulted in')),
        ('effect',('effect of','result of','consequence of','happened because of','resulted from')),
        ('purpose',('purpose of','purpose for'))):
        for phrase in prefixes:
            a=phrase.split()
            if rest[:len(a)]==a:return role,rest[len(a):]
    if rest[-2:]==['caused','by']:return 'cause',rest[:-2]
    if rest[-1:]==['cause']:return 'effect',rest[:-1]
    if rest[-2:] in (['lead','to'],['result','in']):return 'effect',rest[:-2]
    if rest[-2:]==['result','from']:return 'cause',rest[:-2]


def _safe(view,row,scope):
    if not row:return False
    e=view.decisions[row[0].site].event
    # The complement of 'so that ... could' describes a goal, not its occurrence.
    forms=[w.form for w in row]
    purpose=next((j+2 for j in range(len(row)) if forms[j:j+2]==['so','that']),len(row))
    return (e['positive'] and not e['guard'] and e['meta']['scope']==scope and
            not e['raw'].rstrip().endswith('?') and not e['raw'].lstrip().startswith("'")
            and all(t not in e['raw'] for t in ('"','“','”','‘'))
            and not any(x in _INDIRECT or x.endswith("n't") for j,x in enumerate(forms)
                        if not (j>=purpose and x in ('could','would','might','can'))))


def _edges(row,prior):
    s=[w.form for w in row]
    for j in range(len(row)):
        for marker,side in _MARKERS:
            if s[j:j+len(marker)]!=marker:continue
            if marker==['so'] and j and s[j-1] in ('did','do','does'):continue
            k=j+len(marker)
            left,right=row[:j],row[k:]
            if not right:return
            # An initial subordinating phrase has its own postposed effect.
            if j==0 and side in ('effect','action'):
                cut=next((i for i in range(1,len(right)) if ',' in right[i].gap),None)
                if not cut and right[0].form in ('this','that') and side=='effect':cut=1
                if not cut:return
                left,right=right[cut:],right[:cut]
                if len(right)==1 and right[0].form in ('this','that'):right=prior
            elif j==0:
                if marker[0] not in ('therefore','thus','consequently','as','so','for'):return
                left=prior
            elif s[:j] in (['this'],['this','was'],['this','is'],['that'],['that','was']):
                left=prior
            elif marker==['so'] and ',' not in row[j].gap:
                # Intensifier in "so large" is not causal.
                if right[0].form not in _PRONOUN and not right[0].raw.istitle():return
            if side=='effect' and left and left[-1].form in ('was','were','is','are'):
                left=left[:-1]
            if not left:return
            if side=='effect':
                # "X because A and because B" supplies two competing explanations.
                repeat=next((i for i in range(1,len(right)-1)
                             if right[i].form=='and' and right[i+1].form=='because'),None)
                if repeat:
                    start=repeat+2
                    if right[start].form=='of':start+=1
                    yield right[start:],left,'cause',marker
                    right=right[:repeat]
                yield right,left,'cause',marker
            elif side=='cause':yield left,right,'cause',marker
            else:yield right,left,'purpose',marker
            return


    # A completed action may license a separate infinitival goal. Require a
    # syntactically independent action and an infinitive with its own object.
    # A destination, object recipient or planned action alone has no such edge.
    for j in range(2,len(s)-2):
        if s[j]!='to' or not row[j+1].raw.islower():continue
        if tag(s[j+1])!=24 or s[j+1] in PREP|_LOC:continue
        has_object=j+3<len(s) and s[j+2] in DET|{'my','her','his','their','our','its'}
        if not has_object and not (s[j+1] in irregular.values() and tag(s[j+2])>=13):continue
        if set(s[:j]) & (BE|JOIN|_CONTROL):continue
        op=next((k for k in range(1,j) if tag(s[k])==19 or s[k] in irregular or s[k] in IRREG),None)
        if op is None or (op+1==j and key(s[op]) not in _VOLUNTARY):continue
        if s[j-1] in PREP or row[j].gap.strip():continue
        yield row[j+1:],row[:j],'purpose',['to']
        return


def _unique_actor(row):
    """A pronoun on a causal edge needs a unique adjacent antecedent."""
    refs=named_actor(row)
    if refs:return ' '.join(w.form for w in refs)

def _subject_clause(row):
    # A fronted time adjunct can precede the named subject.
    for i,w in enumerate(row[1:6],1):
        if ',' in w.gap and w.raw.istitle() and not any(
                x.form in _INDIRECT or x.raw.istitle() and x.i!=row[0].i for x in row[:i]):
            return row[i:]
    return row


def causal_checks(view,words,question,scope='local',frontier=None):
    """Return every eligible proof, plus whether a causal witness is required."""
    query=qwords(question)
    request=_intent(query)
    if not request:return [],False
    role,asked=request
    if any(x in _INDIRECT or x.endswith("n't") for x in asked):return [],True

    def signature(forms,antecedent=None):
        # Weather predicates take nonreferential 'it'. Other pronouns require an anchor.
        keys=[]
        if forms[:1]==['it'] and next((key(x) for x in forms[1:] if x not in _SKIP),'') in (
                'rain','snow','hail','thunder','sleet','drizzl'):
            forms=forms[1:]
        if (antecedent and len(forms)>=4 and forms[0]=='it' and forms[1] in BE
            and forms[2] in ('his','her')):forms=forms[1:]
        for x in forms:
            if x in _SKIP:continue
            if x in _PRONOUN:
                if x not in ('he','she','his','her','him') or not antecedent:return ()
                if ' ' in antecedent:
                    expanded=signature(antecedent.split())
                    if not expanded:return ()
                    keys.extend(expanded)
                    continue
                x=antecedent
            refs=view.resolve(x,scope)
            if len(refs)>1:return ()
            keys.append('@'+refs[0] if refs else key(x))
        return tuple(keys)
    goal=signature(asked)
    if not goal:return [],True
    proofs=[]
    prior=[]
    for (site,_),group in groupby(words,key=lambda w:(w.site,w.clause)):
        row=list(group)
        if row[0].form in ('and','but','yet','whereas'):row=row[1:]
        if not row:continue
        # Never silently bridge a deleted record, a different document or a source.
        if prior:
            a,b=view.decisions[prior[0].site].event,view.decisions[site].event
            if (site-a['id'] not in (0,1) or a['source']!=b['source'] or
                a['meta']['doc']!=b['meta']['doc']):prior=[]
        if not _safe(view,row,scope):
            prior=[]
            continue
        for cause,event,kind,marker in _edges(row,prior):
            if not cause or not event:continue
            if role!='reason' and kind!=('cause' if role=='effect' else role):continue
            response,target=(event,cause) if role=='effect' else (cause,event)
            earlier,later=sorted((cause,event),key=lambda x:x[0].i)
            # Only use a third witness if the first endpoint demands it.
            # An adjacent assertion can bind a pronoun, never supply a missing edge.
            bridge=()
            antecedent=None
            wprev=_subject_clause(prior)
            if (earlier[0].form in ('he','she') and wprev and
                    wprev[0].site+1==earlier[0].site):
                antecedent=_unique_actor(wprev)
                if not antecedent:continue
                # No name-derived gender prior. Do not collapse rival participants.
                others={'she','her'} if earlier[0].form=='he' else {'he','his','him'}
                if any(w.form in others for w in earlier+later):continue
                if any(w.raw.istitle() for w in earlier[1:]) and any(w.form in _PRONOUN for w in later):continue
                bridge=(wprev[0].site,)
            before=signature([w.form for w in earlier],antecedent)
            after=signature([w.form for w in later],antecedent or _unique_actor(earlier))
            if not before or not after:continue
            actual=before if target is earlier else after
            if (bridge and target is earlier and [w.form for w in target[1:]] in
                    (['did','so'],['does','so'],['did','it'])):
                # An event pointer can borrow the previous occurrence, never a
                # convenient participant from a different, unmatched predicate.
                if any(w.form in JOIN|_CONTROL for w in wprev):continue
                prior_goal=signature([w.form for w in wprev])
                if len(prior_goal)!=len(goal):continue
                if not all(a==b or (a.endswith('ll') and a[:-1]==b and
                        any(w.form.endswith(('lled','lling')) and key(w.form)==a for w in wprev))
                           for a,b in zip(prior_goal,goal)):continue
                actual=goal
            # A partitive restricts the reported claimant set. Preserve the
            # restriction on a conditional reading instead of generalizing it.
            support=tuple(dict.fromkeys((response[0].site,target[0].site)+bridge))
            if (frontier is not None and role=='reason' and len(goal)>=2 and
                    len(actual)==len(goal)+1 and actual[0]==goal[0]):
                modifiers=[i for i,t in enumerate(actual) if tag(t)==21 and actual[:i]+actual[i+1:]==goal]
                if len(modifiers)==1:
                    frontier.retain(response,'unresolved',kind,support,assumption='modifier scope',
                                    restriction=[w.form for w in target],operator=marker)
                    proofs.append(Proof(response[0].i,response[-1].i,kind,support,
                                        'restricted explanation','modifier scope',actual))
                    continue
            if (frontier is not None and role=='reason' and len(goal)>=2 and
                len(actual)>len(goal) and actual[-len(goal):]==goal and
                actual[:-len(goal)] in (('most','of'),('some','of'),('many','of'),('all','of'))):
                frontier.retain(response,'unresolved',kind,support,assumption='restricted subject',
                                restriction=[w.form for w in target],operator=marker)
                proofs.append(Proof(response[0].i,response[-1].i,kind,support,
                                    'restricted explanation','restricted subject',actual))
                continue
            if (frontier is not None and actual[:len(goal)]!=goal and
                len(set(actual)&set(goal))>=2 and not bridge):
                frontier.retain(response,'unresolved',kind,support,assumption='event alignment',
                                target=[w.form for w in target],operator=marker)
            if actual[:len(goal)]!=goal:
                # A repeated state can be qualified by the action that
                # immediately preceded it. Verify both terms on the same actor.
                if not bridge or target is not earlier or len(actual)<2 or goal[:len(actual)]!=actual:continue
                tail=goal[len(actual):]
                if len(tail)<2 or tail[0]!='to':continue
                last=signature([w.form for w in wprev if tag(w.form)!=21 and w.form not in {'very','quite'}])
                subject=signature(antecedent.split())
                if last!=subject+tail[1:]+actual[len(subject):]:continue
            if len(actual)>len(goal):
                tail=actual[len(goal)]
                if tail in JOIN:continue
                if goal[-1] in _MOTION and tail not in _LOC:continue
                if len(goal)>=3 and tail not in PREP|_LOC and tag(tail)!=21:continue
            sites=tuple(dict.fromkeys((response[0].site,target[0].site)+bridge))
            relation='cause→effect' if kind=='cause' else 'action→purpose'
            proofs.append(Proof(response[0].i,response[-1].i,'effect' if role=='effect' else kind,
                                sites,' '.join(marker),relation,goal))
        prior=row
    return proofs,True
