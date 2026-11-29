"""Select evidence for a goal and follow dependencies in a supplied collection."""
from dataclasses import replace
from hashlib import sha256

from .model import Advice, Definition, Learning, Observation, Selection
from .programs import Program


def pursue(nucleus, goal, documents, budget):
    if type(budget) is not int or not 0 <= budget <= 256:
        raise ValueError("Evidence budget must be between 0 and 256 units")
    if len(documents)>128 or sum(len(t) for t in documents.values())>250_000:
        raise ValueError("Source collection exceeds the reading budget")
    # Decode in a separate journal. Pronouns in a manual belong to that
    # manual's author and reader. Selection never changes the live episode.
    library = type(nucleus)()
    keys = {}
    for source, text in documents.items():
        digest = sha256(text.encode("utf-8")).hexdigest()
        ids = library.read(text,source=source,speaker="author@"+source,addressee="reader")
        keys.update((entry_id,(source,digest,index)) for index,entry_id in enumerate(ids))
    live = nucleus._active()
    all_sources = (*live,*library.journal)
    lexicon = nucleus._lexicon(all_sources)
    slots = dict(goal.roles)
    native = {name for name,_,_ in nucleus._senses(goal.predicate,lexicon)}
    definitions = {}
    for entry in library.journal:
        for p in entry.pieces:
            if isinstance(p,Definition):
                definitions.setdefault(p.word,[]).append((p.target,entry.id))
    demand = {goal.predicate}
    selected = set()
    advice_kinds = {v.kind for entry in live for p in entry.pieces if isinstance(p,Observation)
                    for f in p.alternatives if f.scope=="asserted" for _,v in f.roles
                    if v.kind and v.label==slots.get("subject")}
    if goal.predicate=="advice":
        demand.update(advice_kinds)

    def concerns(frame, *, situated):
        if frame.scope not in {goal.scope,"negated" if goal.scope=="asserted" else goal.scope}:
            return False
        if goal.predicate in {"balance","share_each"}:
            item = frame.get("item")
            return frame.predicate in {"count","transfer","share"} and item and item.label == slots.get("item")
        if goal.project and not frame.get(goal.project):
            return False
        if not all(frame.get(role) and frame.get(role).label == value for role,value in goal.roles):
            return False
        paths = nucleus._senses(frame.predicate,lexicon)
        if any(name in native for name,_,_ in paths):
            return True
        # Only an observation already in the episode can pose an unsolicited
        # vocabulary question. An unrelated supplied passage cannot create one.
        return situated and bool(goal.roles) and any(gaps for _,_,gaps in paths)

    for situated, entries in ((True,live),(False,library.journal)):
        for entry in entries:
            if not situated and ((goal.predicate=="call" and any(isinstance(p,Program) and
                    any(f.name==slots.get("function") for f in p.functions) for p in entry.pieces))
                    or (goal.predicate=="advice" and any(isinstance(p,Advice) and p.kind in advice_kinds for p in entry.pieces))
                    or (goal.predicate=="meaning" and any(word==slots.get("word") for word,_ in entry.names))):
                selected.add(entry.id)
            for p in entry.pieces:
                if isinstance(p,Observation) and any(concerns(f,situated=situated) for f in p.alternatives):
                    demand.update(f.predicate for f in p.alternatives)
                    if not situated:
                        selected.add(entry.id)

    sought = set()
    def close_words():
        pending = sorted(demand-sought,reverse=True)
        while pending:
            word = pending.pop()
            if word in sought:
                continue
            sought.add(word)
            for target,entry_id in definitions.get(word,()):
                selected.add(entry_id)
                if target not in sought:
                    pending.append(target)
            # A known definition may lead to a missing second definition.
            pending.extend(t for t,_ in lexicon.get(word,()) if t not in sought)

    close_words()
    agenda = list(selected)
    while agenda:
        entry = library._entries[agenda.pop()-1]
        for dep in entry.depends:
            if dep not in selected:
                selected.add(dep)
                agenda.append(dep)
        for p in entry.pieces:
            if isinstance(p,Observation):
                demand.update(f.predicate for f in p.alternatives)
    close_words()
    active_ids = {e.id for e in live}
    needed = sorted(i for i in selected if nucleus._imports.get(keys[i]) not in active_ids)
    if len(needed)>budget:
        # Rival interpretations of one word are a single evidence decision.
        return Learning(nucleus.answer(goal),tuple(sorted(sought)),(),budget,True)
    admitted = []
    for i in needed:
        entry = library._entries[i-1]
        result = len(nucleus._entries)+1
        def local_id(original):
            return result if original==i else nucleus._imports[keys[original]]
        def local_mention(v):
            if v.identity and v.identity.startswith("witness:"):
                _,source_number,role = v.identity.split(":",2)
                return replace(v,identity=f"witness:{local_id(int(source_number))}:{role}")
            return v
        pieces = []
        for part in entry.pieces:
            if isinstance(part,Observation):
                part = Observation(tuple(replace(f,roles=tuple((role,local_mention(v)) for role,v in f.roles))
                                         for f in part.alternatives))
            elif isinstance(part,Selection):
                part = replace(part,observation=local_id(part.observation))
            pieces.append(part)
        # Import the original bindings. Resolving a pronoun again in the
        # recipient journal could attach it to a different selected sentence.
        nucleus._entries.append(replace(entry,id=result,pieces=tuple(pieces),depends=tuple(map(local_id,entry.depends)),
                                        names=tuple((name,local_id(target)) for name,target in entry.names)))
        nucleus._imports[keys[i]] = result
        admitted.append(result)
    return Learning(nucleus.answer(goal),tuple(sorted(sought)),tuple(admitted),budget-len(admitted),False)


def seek(nucleus, goal, retrieve, *, max_queries, budget):
    """Let an outstanding native role or lexical prerequisite drive the next lookup."""
    if type(max_queries) is not int or not 0<=max_queries<=64 or type(budget) is not int or not 0<=budget<=256:
        raise ValueError("Invalid retrieval budget")
    documents, requested, admitted = {}, [], []
    answer = nucleus.answer(goal)
    while answer.status in {"open","candidate"} and len(requested)<max_queries and budget:
        needs = (*answer.missing, goal.predicate)
        term = next((v for v in needs if v and v not in requested), None)
        if term is None:
            break
        requested.append(term)
        for source,text in retrieve(term).items():
            if source in documents and documents[source]!=text:
                raise ValueError("A source changed during retrieval")
            documents[source] = text
        run = pursue(nucleus,goal,documents,budget)
        admitted.extend(run.admitted)
        budget, answer = run.remaining, run.answer
        if run.exhausted:
            return Learning(answer,tuple(requested),tuple(admitted),budget,True)
    exhausted = answer.status in {"open","candidate"} and (not budget or len(requested)==max_queries)
    return Learning(answer,tuple(requested),tuple(admitted),budget,exhausted)
